# 3. Goroutines, channels, select, defer/panic/recover, structured joins

Reader: author of the Go front end and of the High-MIR fiber runtime. Sources:
zerogo@57ca508 `golower/structured.fc`, `golower/concurrency.fc`, `golower/defer.fc`,
`golower/lower.fc`, `golower/go_rt.fc`, the Go runtime overlay `std/internal/zfiber/*.go`,
and fcodegen@51376a8 `backend/x64/runtime.fc`. The future plan is in
`ecosystem/projects/zerogo/docs/FIBERS.md` and the user's goal "cooperative fibers everywhere";
this file records what the old path did.

## Lowering model (verified)

- `go f(args)`: arguments are evaluated in the spawning goroutine (Go spec) and stored in a bound
  environment `{fn, args...}`; header 16 bytes, each field rounded to 8 (`bindGoCallArgs`,
  golower/defer.fc:166). Environments ≤ 128 bytes go to a stack slot and are copied into the
  fiber's private env slab slot at spawn (`zfiber.Spawn(fn, envBytes)`, zfiber.go:448). Larger
  ones are `OpAllocLinear` (heap). Only a fresh function literal has a private, immutable vector of
  cell pointers; other function values keep the heap path (lower.fc:2465 comment).
- The fiber body runs on a one-shot delimited continuation: `OpContStart/OpContYield/OpContResume`.
  The x64 runtime switches callee-saved registers; R15 holds the active continuation pointer
  (zfiber.go:12).
- Scheduler (`std/internal/zfiber/zfiber.go`, Go source compiled by ZeroGo itself): fixed slot
  table (`capFibers`, power of two, default 16,384), up to 16 OS worker threads created with
  `clone` (`threadSpawn`), 64 KiB worker stacks, `epoll` with edge-triggered persistent
  registration and sticky readiness (commit 1c9ba33), futex for idle workers, eventfd for wake-up.
  Slot states Free → Ready → Running → WaitFD / WaitChan → Free.
- `Spawn` never drops a task: if all slots are busy it waits for `slotFreeEpoch` (zfiber.go:448).
- Linux syscall numbers are hard-coded (`sysMmap = 9`, `sysFutex = 202`, …, zfiber.go:39). This is
  x86-64 numbering; see doc 06 for what that did on other targets.
- All stacks are allocated with one `mmap` at start: 512 slots × 64 KiB = 32 MiB of address space
  at review time (compiler-review §"What to promise"); later sized by the compiler (below).

## Channels and select (verified)

- `Chan` (chan.go:10): spinlock, element size, capacity, ring buffer `[]byte`, unbuffered
  hand-off fields (`unbufPtr`, `unbufDonePtr`), and two intrusive lists of waiting select cases.
  Element size 0 (`struct{}`) is supported. `MakeChan` allocates the descriptor and, for cap > 0,
  the ring: two allocations, one of them conditional.
- `close` wakes every select waiter on both lists (chan.go:79–121).
- `select` lowering (golower/lower.fc:3591): up to 32 cases. With `default`: try each case once
  in source order with `ChanTrySend`/`ChanTryRecv`, else `default`. Without `default`: loop —
  for each case in source order call `SelectTry(ch, ptr, send, caseSlot)`; if none fires,
  `SelectYield()` parks and the loop retries.
  Trap: Go requires a uniform pseudo-random choice among ready cases. The old path always picks
  the first ready case in source order. Programs that rely on fairness (two always-ready channels)
  starve the later case. No test caught it because outputs were deterministic. Commit 5a096e1
  claims "O(1) park/wake select"; it did not add random choice (no random call in chan.go or the
  select lowering).
- Channel send of pointer-holding values: the sent value flows into the channel's field set and
  into global escape plus `AFEscapesFiber` ("buffered channels can outlive the sender",
  analyze.fc:1609). Scalar sends do not escape.
- Ownership transfer (M8.1, analyze.fc:2303): if the sender never touches the allocation after the
  send (checked in functions of ≤ 512 blocks) and it does not escape elsewhere, the allocation is
  "channel-moved" → Tier 2 linear. As doc 01 says, Tier 2 was still a heap allocation.

## Structured-join proofs (verified, golower/structured.fc)

Goal: when a spawned goroutine G is joined before its spawning function F returns, the captures of
G may live in F's frame (Tier 0) instead of escaping globally.

Barrier types are inferred by shape, not by name (structured.fc:70):
1. `Wait`: zero-argument pointer-receiver method containing a loop that polls `recv.field`
   against 0.
2. `Dec`: zero-argument pointer-receiver method that decrements `recv.field`, directly, via a
   sibling with a negative constant, or via a field's `Dec`.
3. Wrappers: a struct whose `Wait` calls a field's `Wait` (errgroup.Group → WaitGroup).

`computeJoinedSpawns` (structured.fc:470) gives each spawn site a kind:
- kind 1, direct join: G calls or defers `Dec(b)`, and on every return path of F after the spawn
  there is a call to `Wait(b')` where `pts(b)` and `pts(b')` overlap. "Every return path" is a BFS
  from the spawn point that fails on reaching `OpReturn` without passing a join block
  (`funcAllPathsPostCallOnPts`, structured.fc:376). A non-deferred `wg.Done()` counts only if
  nothing after it in G can touch parent memory (`funcCallIsTerminalBeforeRet`, structured.fc:291).
- kind 2, interprocedural join: F is itself a method on the barrier (`(*Group).Go`) and every
  reachable call site of F is followed in its caller by `Wait` on the same barrier. F returns before
  the join, so allocations owned by F get `AFEscapesRet` and become region candidates, never F's
  stack (analyze.fc:1924).
- Channel join (structured.fc:590): G's last action is a send on `ch`, the spawn is not in a loop
  (one receive cannot join N spawns), and F receives from `ch` on every return path.
- kind 0: captures join `GlobPts`, so they escape; warning `ZGO-W005` names a bypassing return
  line when one path joins and another does not.

Echo had 1 joined spawn at review time, 2 after the Go 1.27.5 `WaitGroup` barrier was recognised
(commit 139f646, claimed).

Traps in this proof, found by reading the code:
- "Overlapping points-to sets" is a may-alias test. A join on a different WaitGroup that may alias
  counts as a join. A sound proof needs must-alias (same object) or a single-object points-to set.
- The counter is not counted. `wg.Add(1)` once and two spawns that each `Done` passes the proof,
  and so does a spawn whose `Done` runs on only some paths of G. The proof checks that `Dec` is
  called, not that it is called exactly once per spawn on every path of G.
- `cancel()` does not join; a received result does not join other descendants
  (compiler-review, Experiment F). A token release in errgroup is not the end of the goroutine's
  last access to its stack (Experiment E).

## Stack sizing and budgets (verified, golower/concurrency.fc)

- `inferConcurrencyLimits` (concurrency.fc:356): constant channel capacities from
  `make(chan T, N)` and through wrappers whose parameter flows into the capacity (3 rounds; e.g.
  `SetLimit(10000)`); constant spawn counts from `go` in constant-bound loops. Result:
  `ConfiguredMaxFibers = max(16384, nextPow2(N + margin))`.
- `computeStaticSizingAndBudgets` (concurrency.fc:512): per-function frame bytes (`OpAlloca`)
  and region bytes, then a relaxed Bellman-Ford over the call graph, at most 32 rounds, values
  capped at 16 MiB (concurrency.fc:569). Recursive functions are excluded from the sum and set
  `HasUnboundedRecursion`.
- Fiber stack = max over spawned entry functions + 16 KiB margin, 4 KiB aligned, minimum 16 KiB,
  minimum 64 KiB if the entry reaches recursion or an indirect call, maximum 1 MiB
  (concurrency.fc:627). Env stride = max closure env, ≥ 64 bytes, 64-byte aligned. The compiler
  patches private constant slots read by `zfiber.configuredStackSize()` etc. (`SetConstSlot`
  refuses shared slots, commit 375de4b, after a patch corrupted a shared constant: commit 7ccd6bf).
- Trap: the frame size used is the IR's `OpAlloca` sum, not the backend's real frame (spills,
  outgoing arguments, runtime helpers). The 16 KiB margin hid that. Indirect calls were ignored in
  the sum and covered by the 64 KiB floor. None of this is a proof. A new back end must report its
  real frame size per function (fcodegen `frame` package does) and the bound must use it.
- `bug361.go` (`[1<<30]byte` local) fails: two copies in the frame exceed the x86-64 2 GiB
  displacement (OLD_PATH_DEFECTS.md). Locals over 4 MiB were moved to the heap as a corpus fix
  (IMPLEMENTATION.md §15.1, claimed).

## defer, panic, recover (verified)

- Static defers (count known, not in a loop) are expanded at exits. Dynamic defers use a
  per-function pending buffer of `cap × 16` bytes on the stack; `cap` = static count if no defer is
  in a loop, else `max(32, 4 × static count)` (lower.fc:1478, defer.fc:9). Registration beyond
  `cap` hits `OpUnreachable` (`checkDeferCapacity`, defer.fc:14). Trap: a Go loop that defers
  more than 32 times crashes. Go allows unbounded defers.
- A deferred call saves the function value and arguments at registration and enqueues a
  zero-argument closure on the same LIFO used by panic and return (defer.fc:118).
- `defer x.M()` on a nil interface panics at registration, as the spec says (defer.fc:242). The
  nil test is "type tag == 0", not "tag < 4096" (commit a7565ef).
- Panic frame, 96 bytes on the stack: `prev`, `deferBuf`, `deferCntPtr`, 64-byte jump buffer
  (go_rt.fc:1466). Functions with dynamic defers arm it with `OpSetJmp` in a pre-entry block
  (lower.fc:1598). `panic` walks the chain with `OpLongJmp`, runs deferred closures, and `recover`
  is allowed only in a deferred call during panicking (`recoverAllow` state).
- Per-fiber panic state `{panicHead, panicActive, panicVal0, panicVal1, recoverAllow}` lives in
  `cont[10..14]` (zfiber.go:81; moved there in commit 5b405ab for M:N).
- Named results modified by a deferred function: fixed after the differential fuzzer found it
  (commit 92ae1d2). Panic inside a deferred call during panicking: commit 736bd9f.
- `runtime.Goexit` runs deferred calls and ends the fiber (`zgoGoexitUnwind`, runtime.go:35).
- Known gap (ROADMAP, for the High-MIR path, recorded here as the semantic trap): runtime errors
  (nil dereference, division, index) must start the deferred calls so `recover` catches them. 39
  corpus tests depend on it. In the old path, runtime errors call `runtime.panic*` functions in
  the overlay, which call `panic`.

## Data races and alias races

`checkAliasRaces` (analyze.fc:2631) warns on user globals written from goroutines; runtime
globals are excluded to avoid false `ZGO-W003`. There was no happens-before analysis.

## If doing it again on High-MIR

High-MIR property: a fiber operation set (spawn with an environment of known size, park/wake,
poll on a descriptor) as target-profile primitives; continuation switching in each back end;
structured scopes (`scope { spawn ...; } join`) as a construct whose exit waits for all children
on every edge, including panic. With such a construct the join proof is by construction and the
"overlap" and "counter" traps vanish. Stack bound = back-end frame sizes over the call graph;
recursion or indirect calls without a bound are a refusal, not a 64 KiB guess.

Go front end: lower `go`, channels, `select` (with a random start index), `defer` (unbounded, in
a region or with a bound proven per function) and `panic` to those primitives. Do not recognise
WaitGroup or errgroup. If a program's join is only provable with a counter, the analysis must
model the counter in general (a counting barrier is a High-MIR fact about a field), and the
compiler suggests structured code when it cannot.
