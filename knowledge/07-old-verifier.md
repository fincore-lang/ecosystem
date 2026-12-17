# 7. The old verifier: fverify/verify, fsolve/crown, fsolve/chc

Reader: author of the High-MIR verifier (`fverify/highverify` and successors). This file says what
the deleted verifier proved, how, and which parts deserve to be carried over. Code:
fverify@25b3795 `verify/` (6,125 lines with tests), fsolve@29b4fd4 `crown/` (253 lines + test),
`chc/` (160 lines + test). `fsolve/sat`, `rup`, `bv`, `cdcl` stay.

Verdict in one line: the useful parts are the points-to analysis, the compositional summaries with
an explicit Unknown verdict, the bounded-loop fast path, the proof-step fingerprints, and the
"unknown is never a proof" discipline. The rest was named after research systems (CROWN, CHC,
RustHorn, TLA+, Alive2) but implemented as small local checks with narrow coverage.

## Components (verified)

| File | What it really does | Used by the Go path? | Carry over? |
|---|---|---|---|
| `andersen.fc` | whole-program inclusion points-to over ≤ 1,024 allocation sites, 64 passes; tier labels (doc 01) | yes, through the Go-aware copy in `golower/analyze.fc` | the algorithm yes, the fixed site table and tier labels no |
| `summary.fc` | bottom-up SCC summaries, per-function bitsets, verdict Exact/Conservative/Unknown with reason (doc 01) | yes | yes, with typed places and per-field facts |
| `vrange.fc` | per-function interval facts on integer values plus order relations; float intervals through `crown`; discharges `OpAssert` and bounds checks it can prove | yes, after Andersen | interval/relational idea yes; implementation no |
| `bounded_loop.fc` | proves termination and bounds-check removal for `i := lo; i < hi; i += step` with one monotonic store and no overflow (step 1 with `<`, or constant bound ≤ MaxI64 − step) in O(instructions) | yes (`fverify@37a8470`) | yes, as a fast path before the general analysis |
| `linear.fc` | linear resource lifecycle, prophecy borrow check, loop progress, call-graph termination, syscall argument contracts | yes | the progress/termination checks yes; syscall contracts become profile contracts |
| `prophecy.fc` | for `OpBorrowMut → Store → OpEndBorrow` pairs, models `(current, final = current + delta)` and checks postconditions | no (Go has no borrows) | no |
| `bmc_pass.fc` | bit-blasted SAT bounded model checking of undischarged `OpAssert` in functions with two parameters, using `fsolve/bv`, with an independent RUP check of UNSAT; counterexample on SAT | ZeroGo `verify` command with width 4 (zerogo@57ca508:main.fc:1906) | the RUP-checked SAT pipeline yes; 4-bit width is not evidence for 64-bit code |
| `temporal.fc`, `tla_bfs.fc` | checks `temporal.*` dialect ops; BFS over states of action functions run in the fMIR interpreter with 64-bit fingerprints, counterexample trace | no Go input produces these ops | no, unless a front end emits state machines |
| `gpu_gate.fc` | per-function: no syscall, no panic, terminates, low divergence, no heap, no trust boundary | wgsl target only | as a general effect query, yes |
| `gate.fc` | CI gate: verification coverage and trust boundaries must not regress against a baseline snapshot | unit tests only | yes, as a CI rule |
| `audit.fc` | JSON evidence `fmir-evidence-v1`, proof steps `(pass, rule, hash before, hash after, count)` | `zerogo audit --json` | the fingerprint chain yes |
| `fsolve/chc` | not a Horn clause solver: an interval lattice on value ids with `<`, `≤`, `=` relations and a transitive closure capped at 8 rounds; `ProveLT/LE/NE` | via vrange | no; use a real abstract domain or the SAT/BV stack |
| `fsolve/crown` | float intervals and affine bounds (`LoA·x + LoB ≤ f(x) ≤ HiA·x + HiB`), ReLU relaxations and branch and bound from neural network verification | via vrange for floats | no; Go programs need IEEE semantics, not ReLU bounds |

Where `RunAll` ran: only in unit tests (zerogo@57ca508:golower/golower_test.fc:82). The build path
ran `RunPostAndersenChecks` (verify/audit.fc:163: vrange → linear/termination → prophecy →
temporal → GPU gate) after the Go-aware Andersen, and `SolveSummaries` separately. The comment on
`AnalyzeFMIR` (analyze.fc:389) says it runs `RunAll`; the code does not.

## How the pieces connect (verified)

1. Go lowering produces Low-MIR with allocation sites, `OpAssert` for checks the front end could
   not discharge, and `OpSyscall` with constant numbers where `spec.fc` could expose them.
2. Andersen (Go-aware) → flags and tiers → summaries → promotions (doc 01, 02).
3. Post checks: vrange discharges asserts and removes bounds checks (`VRangeBCE`), reports proven
   errors (`ZGO-E002` statically out-of-bounds index, invalid slice bounds:
   golower/vrange.fc:823, :884), linear/termination emits `ZGO-E006` loop without progress and
   `ZGO-E007` unconditional mutual recursion (analyze.fc:3558).
4. Every pass records `RecordProofStep(pass, rule, fingerprint before, after, count)`. The chain of
   module fingerprints lets a reader check that the IR that was verified is the IR that was emitted
   (`--verify-before-publish`, receipts, IMPLEMENTATION.md §14.3, §14.7).

## Lessons (verified unless marked)

- "A full table or an unknown call target is never a proof" (fverify commit f7c74c3, 2026-12-16):
  indirect-call arguments and body-less callees escape; non-convergence keeps no proof; linear,
  borrow, prophecy and value-range limits register an Unknown fact with a reason; a lost call edge
  gives the top summary; the BFS checker reports Unknown at its state bound. Before this commit
  several limits silently produced "proved". This discipline is the most valuable thing to keep.
- `ir.Module.RecordUnknown(func, inst, pass, reason)` and the `Unk*` reasons made every gap
  visible in the JSON report. Keep a reason enum per pass.
- Summary vs whole-program cross-check (`CrossCheckSummariesVsAndersen`) caught imprecision and
  bugs while the two analyses coexisted. When writing a new analysis, run it next to the old one on
  the same programs and diff the verdicts per site.
- Translation validation scope must be stated exactly. x64 `tv.fc` separates schema proof, encoding
  check and behaviour check and counts uncovered opcodes (doc 06). The headline "1,318/1,318" was a
  4-bit schema result (PRD §M4).
- Names promise more than the code: "CHC", "γ-CROWN", "RustHorn", "TLA+", "HoTT Id[IR] proof
  paths" (commit 3dc7da6). A future reader must judge each by its code, not its name. In the new
  verifier name a check by what it proves.
- `RunVRange` (verify/vrange.fc:111) is one forward pass per function over SSA values in block
  order. Variables that live in stack slots (all Go locals in Low-MIR) are not tracked, so loops
  need no widening and give no facts. Add and sub use `la+lb`, `ha+hb` without modelling Go's
  wrap-around; the lattice bounds are ±2^60. Unknown whether a value near the 64-bit limits could
  produce a wrong interval; look there before reusing any of it. `golower/vrange.fc` is a separate
  path-sensitive version for Go (nullness, dead code) on the same `chc` lattice.
- `chc.Close` caps at 8 rounds. Relations beyond 8 composition steps are missing, which is sound for
  proving (fewer facts) but makes results depend on relation order.

## Measured results (claimed)

- Echo (compiler-review-2026-12-14.md): Andersen 30 iterations, converged; 1,254 summary components,
  4,364 sites, converged; cross-check 442 exact, 16 tighter.
- Bounded-loop fast path: no numbers recorded beyond "DONE (fverify@37a8470)" in IMPLEMENTATION.md
  §14.4.
- fverify's last commit before deletion raised `MaxObjects` to 8,192 for the relations analysis of
  the new path ("one object for each function of a large program"); this belongs to the High-MIR
  verifier, not to the deleted `verify/`.

## If doing it again on High-MIR

High-MIR property (general verifier rules): points-to over typed places; summaries with verdicts;
interval and relational facts with widening; bounded-loop fast path; termination and progress;
effect queries (GPU gate is one); SAT/BV with RUP-checked UNSAT for small obligations at the real
width; fingerprints of the IR before and after each pass; Unknown with a reason everywhere a limit
is hit.

Go front end: none of this. The front end emits asserts for Go's checks (bounds, nil, division,
conversion) and leaves their removal to the verifier.

Drop: prophecy, temporal/TLA BFS, crown, the 5-tier labels, `chc` as written.
