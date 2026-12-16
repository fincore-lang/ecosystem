> **Архив** · Първоначална оценка. Нивата за памет и процентите за съвместимост са проектни цели.

# ZeroGo — Architecture & Feasibility Study

> **Mission:** Compile **100% standard Go** (no new syntax, no language dialect) directly to native machine code with **no tracing Garbage Collector**, carrying over every compiler breakthrough and static safety guarantee from **FinCore v0.52.1** that is mathematically and practically achievable without changing Go's syntax.

---

## 1. FinCore → ZeroGo Transfer Matrix

Not every guarantee of a clean-slate language like FinCore transfers identically when syntax is fixed to standard Go. Below is an honest, mathematically grounded breakdown.

### A. Transfers 100% Directly (Zero Compromise)

| FinCore Technology | How It Applies to ZeroGo | Expected Impact on Go Binaries |
|---|---|---|
| **Direct native codegen** (`x64_asm`, `elf_link`, `pe_link`, `wasm_mir`, `avr_mir`, `thumb_mir`) | Identical zero-GCC / zero-LLVM / zero-`ld` pipeline emitting static ELF64, PE32+, Wasm32, and embedded targets directly in memory. | Tiny self-contained binaries (**~40–100 KiB** instead of Go's **~2–10 MiB** baseline), instant compile+link. |
| **DWARF v4 + demangled `DW_AT_name` + stdlib source materialization** | Full GDB / `Ctrl-x a` TUI source debugging for user `.go` code and stdlib from any CWD. | Native debugging out of the box without Delve hacks. |
| **Andersen Datalog Points-to + Interproc Mod/Ref** | Runs over Go's MIR call graph and interface dispatch sites. **Even more valuable in Go than in FinCore!** | Drives stack promotion, interface devirtualization, region inference, RC elision, thread-local vs atomic RC, LICM, and load forwarding. |
| **Flix Lattice Value-Range & Relational BCE** | Proves slice/array indices in-bounds across `if`, `for i := 0; i < len(s); i++`, `for i := range s`, `if len(b) >= 8 && off <= len(b)-8`. | Eliminates 60–90% of Go's runtime bounds checks. |
| **Cranelift ISLE x86-64 Rewriter + Alive2 Bit-Exact Verifier** | Backend-agnostic x86-64 MIR peepholes verified bit-for-bit against an abstract x86-64 semantics oracle. | Smaller, faster machine code with mathematical soundness checks. |
| **Layer-2 Bounded E-Graph (`std/egraph`)** | Phase-ordering-free algebraic/bitwise simplification on MIR expressions. | Eliminates phase-ordering misses cleanly. |
| **MIR Aggregate Copy-Elision, NRVO, `CallerOwnedParams`** | Go passes slices (24 B), strings (16 B), interfaces (16 B), and structs by value everywhere. | Eliminates massive redundant `rep movsb` / stack-frame zeroing overhead. |
| **Compile-Time `fmt` Specialization** | In official Go, a single `fmt.Printf("%d %s", x, s)` drags in `reflect` (+300 KiB–1 MiB). Constant format strings specialize at compile time into direct 2-arg `UintFast`/`IntFast`/`Lit` calls. | Cuts binary size by **10×–30×** on CLI/server tools while preserving 100% `fmt` semantics. |

### B. Transfers via Whole-Program Static Inference (No Syntax Needed!)

| FinCore Feature | Without Go Syntax → ZeroGo Mechanism | Guarantee Level |
|---|---|---|
| **Zero-GC Memory Safety (No UAF, No Double-Free)** | **4-Tier Static Memory Engine** (Stack → Region Inference → Perceus/Lobster Ownership RC → Static Acyclicity + Local ORC). | **100% memory-safe** for all safe Go (zero `unsafe.Pointer`). |
| **Capabilities / Effects (`with Net, FS, Clock`)** | Whole-program call-graph Datalog automatically infers the exact OS capability transitively used by every Go function & third-party module (`zerogo audit`). | **100% sound supply-chain audit** — detects if a JSON/CSV dependency secretly calls `net.Dial`, `os/exec`, or `unsafe`! |
| **Linear Resource Tracking (`linear type` / E3004)** | Interprocedural typestate analysis over `io.Closer` (`*os.File`, `net.Conn`, `http.Response.Body`, `sql.Rows`, `context.CancelFunc`). | **~85–90% static coverage** (warnings by default, errors under `--strict`). |
| **Static Data-Race Freedom** | Whole-program **Goroutine Escape Analysis** (Andersen points-to + `go` spawn edges) + **Lockset Analysis** (`sync.Mutex` / `chan` ownership transfer). | **~85–90% statically proven race-free**; remainder flagged in `--strict` or guarded by minimal targeted checks. |
| **Whole-Program Interface Devirtualization** | Andersen points-to tracks the concrete types ever stored into each `interface` slot/parameter. Monomorphic sites become direct static calls; small polymorphic sets become inline type switches (enabling inlining & escape proofs!). | Eliminates Go's #1 escape-analysis killer (`io.Reader`/`io.Writer` boxing!). |

### C. Fundamental Limits of Standard Go (What Cannot Be 100% Enforced Without New Syntax)

Being honest about theoretical boundaries (Rice's theorem + Go's spec) is essential:

1. **Unrestricted Reference Cycles (`a.next = b; b.next = a`):**
   - Standard Go permits arbitrary cyclic object graphs (`container/list`, doubly-linked ASTs, closures capturing themselves via variables).
   - Pure RC leaks cycles; pure lexical regions cannot free cycles that outlive their creating scope.
   - **Solution:** Prove acyclicity statically for ~95% of types via Datalog type-graph SCCs (`!Reachable(T, T)`), free request-scoped cycles in O(1) via Tier-1 regions, and use **deterministic local Bacon–Rajan trial deletion (Nim ORC style)** ONLY on escaping potentially-cyclic types. Zero stop-the-world tracing GC, zero global heap walks.
2. **Layer-2 Totality (Guaranteed Termination):**
   - Standard Go allows unbounded `for {}` servers and arbitrary recursion. We cannot reject them in standard Go mode.
   - **Solution:** Run FinCore's termination/boundedness analyzer as an **opt-in proof / optimization** (e.g., proving loops finite for compile-time evaluation, WCET, or `--strict-total` embedded builds).
3. **User-Written Dependent Refinements (`where self < n`) & Algebraic Effects (`perform`/`handle`):**
   - No syntax for user-authored refinement types or custom resumable algebraic effects.
   - **Compensation:** Branch conditions (`if i < len(s)`), `for i := range s`, and `cap(s)` automatically feed the Flix Lattice BCE; Go's `defer`/`panic`/`recover` maps cleanly onto zero-cost unwind tables / delimited frames.
4. **`unsafe.Pointer` & `uintptr` arithmetic:**
   - Standard Go permits `unsafe.Pointer`, which can violate type/memory safety just like C.
   - **Solution:** Support `unsafe.Pointer` faithfully (pin target objects against scalarization/moving, treat raw pointers conservatively in Andersen), and expose `zerogo audit --no-unsafe` to flag any module using `unsafe`.
5. **Runtime `reflect` & `plugin`:**
   - `reflect` requires runtime type descriptors (RTTI) and dynamic method invocation.
   - **Solution:** **Selective RTTI via Datalog Type-Flow Analysis** — only emit RTTI descriptors for types that can transitively reach `reflect.TypeOf`/`reflect.ValueOf`/`any` type assertions! Programs that don't use `reflect` pay **0 bytes** of RTTI bloat.

---

## 2. The 4-Tier Zero-GC Memory Engine

This is the heart of ZeroGo. Every allocation site `alloc_i` (`new(T)`, `&T{}`, `make([]T, ...)`, `make(map[K]V)`, closure env, interface boxing) is classified statically by whole-program Datalog + liveness analysis into the **cheapest sound tier**:

```
                     ┌─────────────────────────────────────────┐
  Allocation Site ──▶│ Tier 0: Stack / Caller-Frame Promotion  │ (~75–90% of allocs)
                     │ (Andersen Escape + Interface Devirt)    │ 0 heap, 0 RC, 0 free
                     └────────────────────┬────────────────────┘
                                          │ escapes callee
                                          ▼
                     ┌─────────────────────────────────────────┐
                     │ Tier 1: Lexical Region / Arena Inference│ (~5–15% of allocs)
                     │ (Tofte–Talpin + Hidden *Region Param)   │ O(1) bulk pop, cycles OK!
                     └────────────────────┬────────────────────┘
                                          │ escapes enclosing scope/loop
                                          ▼
                     ┌─────────────────────────────────────────┐
                     │ Tier 2: Perceus / Lobster Ownership RC  │ (~3–8% of allocs)
                     │  • Unique owner  → direct free (0 RC!)  │
                     │  • Borrowed arg  → 0 inc / 0 dec        │
                     │  • Local shared  → non-atomic inc/dec   │
                     │  • Goroutine sh. → atomic lock xadd     │
                     │  • FBIP reuse    → in-place mutate!     │
                     └────────────────────┬────────────────────┘
                                          │ type T in cyclic SCC AND escapes region
                                          ▼
                     ┌─────────────────────────────────────────┐
                     │ Tier 3: Deterministic Local Cycle Reclaim│ (<1% of allocs)
                     │ (Bacon–Rajan / Nim ORC trial deletion)  │ Zero STW, zero global scan
                     └─────────────────────────────────────────┘
```

### Why This Beats Official Go's Escape Analysis
Official `gc` runs a fast, intra-package heuristic escape analysis that immediately gives up ("escapes to heap") whenever a value:
- is passed to an `interface` method (`io.Reader.Read`, `fmt.Stringer.String`, `error`),
- is passed to a function value / closure,
- has a slice size not known to be a small constant (`make([]byte, n)`),
- is returned from a helper (`func NewParser() *Parser`).

ZeroGo's **whole-program Andersen Datalog + Region Inference** solves ALL four:
- Interface devirtualization sees the real callee(s) → `io.Reader` buffers stay on the stack!
- Returning `&Parser{}` from `NewParser()` gets a **caller-provided stack slot** (hidden out-ptr) or **caller's lexical region**!
- `make([]byte, n)` that does not outlive the function or loop uses a **scoped region / bump arena** (O(1) rewind on exit, zero malloc/free fragmentation)!

### Critical Go Detail: Interior Pointers (`&s.Field`, `&arr[i]`, Sub-Slices `s[a:b]`)
Go freely allows pointers to struct fields (`&node.Val`) and slices pointing into the middle of an array/slice backing buffer (`s[4:10]`).
- **For Tier 0 (Stack) & Tier 1 (Region):** Interior pointers are **completely free** — the backing memory lives as long as the stack frame or region!
- **For Tier 2 (RC Heap):**
  - **Slices (`[]T`):** Keep Go's exact 3-word header `(ptr, len, cap)` for Tier 0/1, or store the **allocation base pointer** in a 4th hidden word / tagged allocation header (using a BiBOP slab allocator where `base = ptr & ^(slabSize-1)` + object-size stride computes the RC header in **3 ALU instructions with ZERO extra pointer width**!!).
  - **WAIT — appreciate BiBOP (Big Bag of Pages) slab headers for interior pointers!**
    - Each size-class page (e.g. 16 KiB aligned) holds fixed-size objects of size `S` and stores a tiny metadata header at the page base (`page = ptr & ~0x3FFF`).
    - Given ANY interior pointer `p` (`&obj.field` or `slice[5:]`), the object's RC header is found in O(1) without fat pointers:
      `idx = (p - pageData) / S` (or reciprocal multiply) → `rc[idx]`!
    - **Result:** `*T` stays **8 bytes**, `[]T` stays **24 bytes**, `string` stays **16 bytes**, `interface` stays **16 bytes** — 100% ABI-compatible with Go's `unsafe.Sizeof` and `unsafe.Pointer`!!

---

## 3. Solving the Hardest Corners of "Full Go"

| Go Language Feature | ZeroGo Architecture |
|---|---|
| **Goroutines (`go f()`) + M:N scheduler** | Ordinary builds use the cooperative single-threaded `zfiber` runtime. The Linux amd64 integration test runs ZeroGo callbacks on FinCore's `std/fiber` scheduler across four OS threads. |
| **Channels (`chan T`) + `select`** | Directly inherits FinCore's typed lock-free / epoll-integrated `chan` + `select` runtime, with ownership transfer: sending a uniquely owned Tier-2 object over `chan` transfers ownership without atomic RC increment/decrement! |
| **Interfaces & Type Switches** | 16-byte `(itab/typeDesc, dataPtr)` fat pointer. Andersen devirtualizes monomorphic sites to direct calls; remaining dynamic sites use O(1) itab vtable dispatch. |
| **`defer`, `panic`, `recover`** | Static LIFO defer chain (open-coded defers for non-loop defers, matching Go 1.14+ zero-overhead defers!). `panic` unwinds via frame-pointer chain running defers and landing at `recover` (similar to FinCore's algebraic effect unwind!). |
| **Go Generics (`[T comparable]`, type sets)** | Monomorphization (like FinCore's `MonoItems`) for value/size-distinct instantiations + optional dictionary-sharing for pointer-shaped types (`*T`) to prevent code bloat! |
| **Maps (`map[K]V`)** | SwissTable (SIMD/SWAR flat open-addressing hash table) written in pure ZeroGo/runtime — faster than Go's bucket map, deterministic destruction of keys/values on `delete`/`clear`/drop! |
| **Strings & `[]byte` Conversions** | Compile-time immutability analysis: `string(b)` inside `m[string(b)]`, comparisons, or read-only callees is **zero-copy** (no allocation!). Escaping `string(b)` uses Tier-1 region or Tier-2 RC. |
| **Go Standard Library (`os`, `io`, `fmt`, `net`, `net/http`, `encoding/json`, `crypto/*`, `sync`, `reflect`)** | **The #1 largest engineering effort.** Strategy: **(1)** Compile official Go stdlib packages directly where they are pure Go (`sort`, `strings`, `bytes`, `math`, `bufio`, `encoding/json`, `net/http`, `crypto/*`, `regexp`, `flag`, `strconv`, `path`, `slices`, `maps`)! **(2)** Provide a clean, zero-GC **`runtime` + `syscall` + `internal/abi` + `reflect` shim layer** (just like TinyGo/Gollvm, except zero-GC and zero-LLVM!). **(3)** Specialize hot stdlib calls (`fmt.Sprintf`, `json.Marshal`) at compile time! |

---

## 4. Implementation Language Choice: FinCore vs Self-Hosted Go

We have two compelling options for writing `zerogo` itself:

### Option A: Write `zerogo` in **Go** (Self-Hosted Zero-GC Go Compiler!)
- **Bootstrap story:** Stage 0 builds with standard `go build`; Stage 1 compiles `zerogo` with `zerogo0`; Stage 2 == Stage 3 (`zerogo2 == zerogo3`) proves a **100% self-hosted, zero-GC Go compiler!**
- **Pros:**
  - Can immediately use Go's own `go/parser` + `go/ast` + `go/token` in Stage 0 (or write a clean, fast, zero-alloc Go lexer/parser/typechecker from scratch so it has zero GC pressure when self-hosted!).
  - Huge credibility & accessibility in the Go community ("a Go compiler written in Go that compiles itself with zero GC and zero LLVM").
  - Directly tests our own compiler on a massive, real, non-trivial Go codebase (compiler + Datalog + e-graph + assembler + ELF linker)!
- **Cons:**
  - Must port FinCore's battle-tested MIR (`mir`, `vrange`, `andersen`, `egraph_opt`) and direct x86-64/ELF64/PE32+/DWARF backend (~35k LoC of FinCore) into Go.

### Option B: Write `zerogo` in **FinCore** (Reuse FinCore's Backend & Analyses Directly!)
- **Pros:**
  - Instant reuse of FinCore's proven `mir/`, `andersen`, `vrange`, `egraph`, `x64_from_mir`, `x64_isle`, `elf_link`, `pe_link`, `wasm_mir`, `avr_mir`, `thumb_mir`, `dwarf`!
  - We ONLY have to build the **Go frontend** (lexer, parser, Go module loader, Go typechecker, Go-to-MIR lowerer) + **4-Tier Zero-GC Memory Engine** + **Go runtime/stdlib bridge**!
  - Time to first compiled native Go ELF64 binary drops from months to **days**!
  - Dogfoods FinCore on a flagship real-world compiler project.
- **Cons:**
  - Not self-hosted in Go (at least initially — though nothing stops a Go rewrite later once the algorithms are proven!).

> **Recommendation:** **Option B (FinCore-hosted prototype → clean architecture)** if the priority is **maximum velocity + reusing FinCore's entire MIR/Datalog/ISLE/ELF/DWARF stack immediately**; **Option A (self-hosted Go)** if the priority is **a standalone Go-only repository that bootstraps itself with `zerogo2 == zerogo3`**. (Decision left to user before writing code!)

---

## 5. Phased Implementation Roadmap

### Phase 0 — Core Go Subset → Native ELF64 (Week 1–2)
- Full Go 1.24 lexer & parser (zero extra syntax, spec-compliant grammar including generics, short decls, multiple returns, `defer`, `go`, `chan`, `select`, `switch`/`type switch`, struct tags).
- Go package loader (`go.mod` + multi-file packages + `init()` ordering).
- Go typechecker (untyped constants, method sets, embedded structs, interface satisfaction, generics constraints/inference).
- Lower core Go subset (scalars, structs, arrays, pointers, slices, strings, functions, methods, closures) → MIR → direct ELF64 + DWARF v4.
- **Milestone 0:** Compile a real Go CLI (`fib`, `quicksort`, `sha256`, `wc`) directly to a <25 KiB static ELF64 binary with zero GC and zero external tools, passing `gdb` TUI `Ctrl-x a`.

### Phase 1 — Whole-Program Andersen + Tier 0/1 Memory Engine (Week 3–4)
- Port/wire FinCore's Andersen Datalog points-to + interface devirtualization + Flix Lattice BCE + ISLE + E-Graph + MIR NRVO.
- Implement **Tier 0** (stack/caller-frame allocation) and **Tier 1** (Tofte–Talpin lexical region inference with hidden `*Region` params).
- Implement BiBOP slab allocator + **Tier 2** (Perceus/Lobster ownership + borrowed-pointer RC elision + thread-local vs atomic RC).
- **Milestone 1:** Compile real allocation-heavy Go programs (`json` parser, binary tree, `append`-heavy pipelines) with **0 GC, 0 leaks (verified via leak sanitizer counters), and 0 UAF**.

### Phase 2 — Full Go Semantics: Interfaces, Maps, `defer`/`panic`/`recover`, Generics, Tier 3 ORC (Week 5–6)
- Complete `interface{}` / `any` itabs + type assertions + type switches + selective RTTI.
- SwissTable `map[K]V` with deterministic key/value drop.
- Open-coded `defer` + `panic`/`recover` unwinding.
- Static type-graph acyclicity Datalog (`!Reachable(T, T)`) + **Tier 3** deterministic local Bacon–Rajan trial deletion for escaping cyclic types.
- **Milestone 2:** Pass a comprehensive Go spec conformance suite (including cyclic graphs, `panic`/`recover` inside `defer`, generic containers, interface hierarchies).

### Phase 3 — Concurrency: Goroutines, Channels, `select`, Data-Race Prover (Week 7–8)
- M:N scheduler (`epoll`/`io_uring` netpoller + demand-paged virtual goroutine stacks).
- Typed `chan T` + multi-way `select` + zero-RC ownership transfer across channels.
- Whole-program Goroutine Escape + Lockset analysis (`zerogo audit --races`).
- **Milestone 3:** Compile a standard Go `net.Listen` + `go handleConn(conn)` TCP echo server (`tcp-echo.go`) directly to a <60 KiB zero-GC native ELF64 binary handling 10,000 concurrent goroutines!

### Phase 4 — Go Stdlib Compatibility & Compile-Time Specialization (Week 9–12)
- `runtime` + `syscall` + `internal/*` shim so unmodified Go stdlib packages (`fmt`, `io`, `os`, `strings`, `bytes`, `strconv`, `sort`, `bufio`, `sync`, `time`, `net`, `encoding/json`, `crypto/*`, `net/http`) compile directly!
- Compile-time specialization of `fmt.Printf`/`Sprintf` (zero `reflect` for constant formats) and `encoding/json` struct marshalers (comptime field unrolling).
- Selective RTTI for `reflect.TypeOf`/`ValueOf`.
- **Milestone 4:** Compile a real unmodified Go `net/http` + `encoding/json` REST microservice with **zero GC, sub-millisecond p99 tail latency (zero GC pauses), and 5×–20× smaller binary** than `go build`!

### Phase 5 — FinCore Superpowers for Go Ecosystems (`zerogo audit` + Cross-Targets)
- `zerogo audit`: inferred capability graph per Go module (`Net`, `FS`, `Exec`, `Unsafe`, `Reflect`), allocation tier report (% Stack / % Region / % Unique / % RC / % Cycle), static data-race & resource-leak report.
- Cross-targets: Linux ELF64, Windows PE32+, Wasm32, embedded (RP2040/Thumb, AVR), and bare-metal UEFI x86-64 (`--target=uefi-amd64`) for standard Go code!

### Phase 6 — Killer App Showcase: `fincore-lang/zero-llm` (Port of `alesha-pro/llm.asm` to ZeroGo)
- **Goal:** Create a standalone repository **`fincore-lang/zero-llm`** porting [alesha-pro/llm.asm](https://github.com/alesha-pro/llm.asm) (dependency-free LLM inference & bootable bare-metal chat OS originally written in 100% x86-64 NASM assembly) into pure ZeroGo compiled with `--no-heap`, zero GC, and zero libc/OS runtime.
- **New `--target=uefi-amd64` Backend (in `fcodegen` + `zerogo`):**
  - Reuse `fcodegen`'s PE32+ emitter and Microsoft x64 ABI with `Subsystem = 10` (`EFI_IMAGE_SUBSYSTEM_EFI_APPLICATION`), `.reloc` base relocations, zero DLL imports, and `efi_main(ImageHandle, *EFI_SYSTEM_TABLE)` entry point.
  - Provide thin zero-allocation UEFI Boot Services / Simple Text I/O / Simple File System / GOP / MP Services bindings.
  - Automated boot verification under QEMU + OVMF in CI.
- **SIMD Kernels (`AVX2` / `FMA` / `F16C`) in `fcodegen/backend/x64`:**
  - Lower vector/SIMD matmul & `Q8_0` dequantization inner loops directly to x86-64 AVX2/FMA/F16C instructions so ZeroGo achieves bare-metal NASM-class token/s throughput.
- **Milestones:**
  1. **Linux Static Binary (`--no-heap`):** Tiny standalone ELF64 running Qwen3-0.6B (`Q8_0`) inference + BPE tokenizer + KV cache + interactive chat loop.
  2. **Bootable Bare-Metal UEFI `.efi` Image:** Boots directly on QEMU/OVMF and real x86-64 hardware with no Linux/Windows kernel, loads weights, and drops into a live LLM chat prompt.
  3. **Mini-GPT Trainer:** Port the forward/backward AdamW training loop and TUI.
