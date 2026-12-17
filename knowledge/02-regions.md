# 2. Regions: loop scopes, liveness, callee cloning, per-fiber arenas

Reader: author of a region pass on High-MIR. You know dominators, natural loops and backward
liveness. This file describes `golower/region.fc` (zerogo@57ca508, 1,896 lines) and its runtime in
`fcodegen@51376a8:backend/x64/runtime.fc`, which stays. Verified = read in code at those commits.

## The problem

An allocation that escapes its function (returned, stored through a parameter) or that sits in a
loop cannot go on the stack frame, but often dies at a known point: the end of a loop iteration or
the return of a caller. A region is a bump arena with a save point (`enter`) and a rewind
(`exit`). It frees everything allocated since `enter` in O(1).

## Instructions (verified)

- `OpRegionEnter` → token = current bump cursor.
- `OpRegionAlloc(token, size)` → zeroed, 16-byte aligned pointer; `C` keeps the old alloc site id.
- `OpRegionExit(token)` → cursor = token.

Runtime on x64 (backend/x64/runtime.fc:94–240): main thread uses a 256 KiB BSS chunk
(`RegionInitBytes`, demand-paged); chunks are a linked list with `prev/next/end/prevCur`; an
overflowing allocation reuses the cached `next` chunk before calling `mmap`. Sizes above ~2 GiB
trap. On riscv64 the region is a fixed window at `RegionVaddr = 0x10000000`, word 0 = used bytes,
arena from +16, maximum `0x7FFF0000` (backend/riscv64/riscv64.fc:17). aarch64, rp2040, avr and wasm
have their own fixed arenas sized from `m.RegionInitBytes` (commit 375de4b message, claimed).

## Pass order inside `PromotePhysicalRegions` (verified, region.fc:446)

1. Per-function safety facts (region.fc:453):
   - `fnMayYield`: contains or transitively calls fiber/continuation ops or indirect calls. If no
     reachable function uses fibers, nothing may yield (region.fc:488). Fixed point up the call
     graph using resolved interface targets (region.fc:551).
   - `fnHasDeferRec`: has `defer`, `OpLongJmp` or `recover`.
   - `fnAddrTaken`: address taken ⇒ cannot change its signature in place.
   - `fnRecursive`, number of direct call sites.
   - `moduleHasSetJmp`: no reachable `recover` ⇒ `panic` never unwinds past an `OpRegionExit`.
2. Region constructors (region.fc:633), bottom-up in SCC order: non-recursive functions whose
   returned value comes from their own `OpAllocLinear` and that allocate nothing else that escapes.
   Examples named in comments: `func buffer(n int) []byte`, `bufio.NewReaderSize`, `bufio.NewReader`
   → `NewReaderSize` (multi-level). Cold `OpUnreachable` panic blocks do not disqualify. Interface
   calls inside a constructor must be non-allocating (resolved through summaries).
3. For each reachable user function (including fiber bodies and deferred functions):
   - Collect local `OpAlloca` slots; mark address-taken slots. A `FieldAddr`/`Copy` used only as
     the address of a `Load`/`ZeroInit` is not an escape (region.fc:800).
   - Per-block USE/DEF over slots; backward liveness fixed point (region.fc:933).
   - Dominators, natural loops from back edges (region.fc:958, :1279).
4. Loop regions (region.fc:1279–1530): body = backward BFS from latch to header; region blocks =
   body minus header, closed over dominated early-exit or trap hammocks (`if c { break }`,
   `if c { return b[0] }`, `if c { panic(...) }`). Requirements, all checked:
   - single entry block; every edge from outside lands on it;
   - no `OpSwitch` inside;
   - no critical exit edge (an exit edge whose source has another successor inside), because the
     `exit` is inserted at the end of the exit block (region.fc:1377);
   - noreturn trap blocks are allowed exits.
   Then: `OpRegionEnter` at the start of the entry block, `OpRegionExit` before the terminator of
   every exit block, eligible `OpAllocLinear` → `OpRegionAlloc`, eligible constructor call sites
   get the token as an extra argument.
5. Function-scoped region (region.fc:1535) for non-loop allocations with `EscapeFlags == 0` in a
   converged, non-yielding, non-defer function. Up to 64 direct sites and 64 call sites per function.
6. Cold panic blocks (region.fc:1657): constant size ≤ 4096 → `OpAlloca`, dynamic → block-local
   region. Only when `!moduleHasSetJmp`.
7. Finalize constructors (region.fc:1733): propagate demand down (NewReader → NewReaderSize). If
   every call site is safe and the address is not taken, rewrite in place with a new region
   parameter. Otherwise clone `callee$reg` (`cloneFuncForRegion`, region.fc:197) and redirect only
   the safe call sites.
8. Arena-backed `append` (region.fc:1842, "M8.7"): the runtime helper `__zgo_slice_append_mem` gets
   the same treatment: in-place region parameter if all callers are safe, else a `$reg` clone.
9. Patch all recorded safe call sites with the token (region.fc:1886).

## Confinement proof for one allocation (verified, region.fc:1004)

Allocation `aid` is confined to region blocks `R` with entry `e` when all hold:
- every local slot that may point to `aid` is not address-taken; for a loop region it is not
  live-in at `e` and not live-in at any successor outside `R` (region.fc:1239). This is the
  "cross-iteration retained alias" check: a slot that carries the pointer into the next iteration
  would read rewound memory.
- no other allocation has `aid` in its field set, except a non-escaping local slot of the same
  function (blocks `var b bytes.Buffer` holding the buffer);
- no instruction returns `aid`, stores it through a parameter, heap pointer or caller field, or
  uses it outside `R`;
- it does not flow into an unknown/indirect call. For an interface call the union of all resolved
  implementations is checked through summaries (region.fc:1093).

Per-call-site context (region.fc:1118): for a constructor call, only values derived from that
call's result are tracked inside the caller. This separates "loop 1 confines the buffer" from
"loop 2 keeps it" in the same function. When Andersen overflowed (`HasAllocOverflow`), a site is
eligible only if `SiteSummaryAt` says `EscapeFlags == 0`.

## Limits (verified)

`MaxRegBlocks = 512` blocks per function, `MaxRegSlots = 128` local slots (region.fc:17). A
function over these limits gets no region. `cloneFuncForRegion` refuses functions with `OpSwitch`
(extra jump table arguments, region.fc:221). Defer-pending capacity and fiber facts limit which
functions qualify at all.

## Per-fiber arenas (verified)

Each fiber slot has `cont[8..9] = {regChunk, regCur}` that survive slot reuse
(std/internal/zfiber/zfiber.go:80, :478). The backend reads them at `[R15+64..79]`; R15 holds the
active continuation pointer and each stack saves its own R15 on suspension (runtime.fc:94). A fiber's
first `OpRegionAlloc` allocates its chunk on demand. `OpRegionEnter` precedes `OpSetJmp` in a
function with defers, so a `recover` unwinds to a frame whose token is still valid (comment at
region.fc:740). Effect on echo: `bufio.NewReader` in `handleConn`/`runClient` moved to regions,
final region ops 0 → 10, heap ops 204 → 196 (commit e2a0b7c, claimed).

Trap: a region that a fiber can yield inside is only safe because the arena is per fiber. A
shared arena plus `fnMayYield` would let another fiber allocate between `enter` and `exit` and
then lose its memory at the rewind. That is why `fnMayYield` blocked regions before M8.8.

## Traps that cost time

- Region valSpan change (commit d7d8e91) exposed a latent `cloneFuncForRegion` bug in
  `math/big`; reverted in e0f8400. The clone copies instructions and values into new ranges; any
  value id that is not remapped points into the original function. Test clones on large std
  packages, not only on examples.
- Block relocation: inserting `enter`/`exit` relocates the block's instruction range to the end
  of `m.Insts` (`relocateBlockWithInsert`, region.fc:79). Call site indices recorded before the
  relocation must be adjusted (region.fc:1487, :1508). In an SSA/structured High-MIR this whole
  class disappears; in a flat instruction array it is a constant source of bugs.
- Loop blocks must all be marked during lowering (`newBlock` fix, commit ca2e937), otherwise
  `InLoop` is false for blocks created inside nested statements and a per-call allocation was
  promoted to the stack.
- A growable region is not a bound. ReadString-style input makes the region grow per record
  (compiler-review, Experiment H). With the 2026-12-17 decision (no heap share), a region must have
  a proven peak or the program is refused.
- `mmap` of a fiber's first chunk is a late system call; it matters under a "no mappings after
  start" contract (review §"What to promise").

## Measured results (claimed)

- `region_reuse_stage0.go`: 600 KB of allocations in a 256 KB arena on wasm32 (CI step
  `sumRegion(500) = 374250`, .github/workflows/ci.yml:214).
- Echo: 111 sites labelled region vs 2 real region instructions at review time (compiler-review
  table). Labels and emitted instructions differ. After M8.8: 10 region ops.

## If doing it again on High-MIR

High-MIR property: a lexical region construct (`region { ... }` with `exit` on every edge out,
including panic and suspension edges) makes block relocation, critical edges and "exit before
terminator" unnecessary. The VISION already names the rule: regions with an exit action and a
multiplicity rule (`ecosystem/projects/fmir/VISION.md` §5.1). Functions taking a region parameter
(`buf(%r)`) are the general form of `callee$reg` clones; MEMORY.md keeps one length word for that
case. Liveness and confinement are generic; they need no Go knowledge.

Go front end: nothing. It must not decide regions. It emits plain allocations with source origin
so the refusal can name a Go line.

Open question for the rewrite: what is the peak of a loop region whose per-iteration size depends
on input? Answer the bound question first; otherwise loop regions only move the problem.
