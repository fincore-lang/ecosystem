# 1. Where objects live without a garbage collector

Reader: an author of the new Go front end or of a High-MIR placement pass. You know escape
analysis and Andersen-style points-to. This file tells you what the deleted ZeroGo path
(`golower/analyze.fc`, `fverify/verify/andersen.fc`, `fverify/verify/summary.fc`) did, what it
reached, and where it lied to itself.

Citation form: `repo@commit:path:line`. Commits: zerogo@57ca508, fverify@25b3795, fmir@a0dd786.
"Verified" = read in the code at that commit. "Claimed" = only a doc or commit message says it.

## The problem

Go allocates implicitly (`&T{}`, `new`, `make`, closures, boxing into interfaces, `append`,
string concatenation, `[]byte(s)`). ZeroGo has no collector. Every allocation needs a place whose
lifetime covers all uses, or the program is refused. The acceptance program was the unmodified Go
TCP echo server with vendored `errgroup` (see `ecosystem/projects/zerogo/docs/PRD.md` §1, K10/K11).

## Pipeline order (verified)

`AnalyzeFMIRStep` runs 8 steps over the Low-MIR `ir.Module`
(zerogo@57ca508:golower/analyze.fc:394):

0. `LowerBuiltInDialects`, `specializeConstArgFuncs` (spec.fc), `refineAndersenAndTiers` (:1810).
1. `checkAliasRaces` (:2631), `runLinearAndTypestate` (:2865).
2. `verifyProgressAndRec` (:3558, loop progress and unconditional recursion), syscall contracts (:3796).
3. `runGoVRange` (golower/vrange.fc, intervals and nullness).
4. `runCompositionalSummaries` (:27) = `verify.SolveSummaries` + cross-check against Andersen.
5. `promoteEscapingLocalAllocas` (:80), `elideReadOnlyConvCopies` (:122), `promoteSummaryStackAllocs` (:308).
6. `PromotePhysicalRegions` (golower/region.fc:446, see doc 02).
7. `FinalizeMemoryAudit` (:449) and `computeStaticSizingAndBudgets` (concurrency.fc:512).

After the shared optimizer, `FinalizeAndVerifyFinalIR` (:431) validates again and reruns the audit
on the final IR. The `--no-heap` gate counts only what remains in the final IR. This "gate on the
final IR, not on labels" rule came from Stage 0 (commit 1e63516) after the team found that tier
labels and emitted instructions disagreed.

## Points-to: two analyses side by side

### Whole-program Andersen (verified)

`verify.SolveAndersen` (fverify@25b3795:verify/andersen.fc:285) and the Go-aware variant
`runPerGlobalAndersen` (zerogo@57ca508:golower/analyze.fc:1260).

- Abstract objects are allocation sites, `ir.MaxAllocs = 1024` (fmir@a0dd786:ir/module.fc). A
  points-to set is a fixed bitset of 1024 bits (`PtsWords = MaxAllocs/64`, andersen.fc:12).
- Bit 0 is not a site. It means "memory outside the analysis": globals, memory of unknown
  callees, untracked allocations (andersen.fc:27). `GlobPts` is what that memory may point to.
- One field set per object (`FieldPts[a]`): field-insensitive, flow-insensitive,
  context-insensitive. Rules: copy-like ops union; `*p = v` adds `pts(v)` to `FieldPts(o)` for
  each `o` in `pts(p)`; `v = *p` the reverse; memcpy copies field sets; calls to unknown bodies
  escape all arguments; fiber/continuation start escapes (`AFEscapesFiber`).
- Parameters count as unknown-seeded when the function is exported, address-taken or has no
  direct caller (`seedUnknownMemory`, andersen.fc:218).
- Iteration cap: 64 passes in fverify (andersen.fc:318), 32 in the Go variant. Echo converged in
  30 (compiler-review-2026-12-14.md, table "Echo case study"). Not converged ⇒ every site is
  marked escaping and Tier 3 (andersen.fc:503). This fallback is sound.
- Overflow: sites beyond 1023 merge into site `MaxAllocs-1` (`HasAllocOverflow`). That one site
  then stands for many objects. See "What the limits hid".

### Compositional summaries (verified)

`verify.SolveSummaries` (fverify@25b3795:verify/summary.fc:1562). Built because Andersen's 1024
sites overflowed on echo.

- Call graph from direct calls plus caller-supplied indirect targets (`AddIndirectTarget`). ZeroGo
  supplied interface targets from the converged receiver points-to set plus every reachable boxed
  type of size ≤ 8 and global-address receivers (analyze.fc:27–60).
- Iterative Tarjan, SCCs callee-first. Acyclic SCC: one pass. Cyclic SCC: up to 32 rounds, then
  "top" summary with reason `UnkNotConverged` (summary.fc:1577).
- Per-function local objects: global, static, unknown, one per parameter, one per field offset of
  a parameter (up to 16 offsets, summary.fc:740), one per local allocation, one fresh object per
  call site result. Bitsets are sized per function, so there is no global site ceiling.
- Summary per function: per parameter `Read/Write/EscGlobal/EscFiber/EscUnknown`, param→return
  mask, param→param store mask; per return slot origin `Fresh/ParamAlias/Interior/Static/Unknown`.
  Fixed at 16 parameters and 16 results (`MaxSumParams`, summary.fc:19). Excess arguments escape.
- Per-site result `SiteSummaryAt(m, instIdx)` with `SE_EscRet/EscParam/EscGlobal/EscFiber/
  EscUnknown/NonLIFO`. Keyed by instruction index, so it is independent of `MaxAllocs`.
- An indirect call with more than 32 targets, or a target outside the module, is unknown
  (summary.fc:1285).
- Syscalls: read-only pointer syscalls (write=1, sendto=44) set only Read; others Read|Write
  (summary.fc:1238). Note the numbers are Linux x86-64.

Cross-check on echo: 442 sites exact agreement, 16 where the summary is tighter, 0 reported where
it is looser (compiler-review, table). Claimed in the review; the code computes it in
`CrossCheckSummariesVsAndersen` (summary.fc:1612).

## Escape flags and the tier ladder (verified)

Flags on each site: `AFEscapesRet`, `AFEscapesParam`, `AFEscapesGlob`, `AFEscapesFiber`,
`AFNonLIFO`, `AFCyclic`, plus alias count. Final assignment in `refineAndersenAndTiers`
(analyze.fc:2427–2600):

| Tier | Rule (in this order) | What was emitted |
|---|---|---|
| static BSS | created at most once (package `init`, `sync.Once.Do`, once-only helper: `singleton.fc`), not in a loop, not map/slice, constant size ≤ 4096 | `OpAddrGlobal` of a new `__zgo_static` global (:2453) |
| Tier 0 stack | no escape flag, or a structured-joined spawn cell (doc 03) | `OpAlloca` if size ≤ 8 KiB (1 KiB in recursive functions) and function budget ≤ 16 KiB (:2514, :2543) |
| Tier 1 region | escapes by return or out-parameter, or is a map/slice, or is in a loop | `OpAllocLinear` until doc 02 rewrites it to `OpRegionAlloc` |
| Tier 2 linear | NonLIFO, unique (alias ≤ 1, no fiber/global escape), or moved through a channel | `OpAllocLinear` |
| Tier 2 RC | NonLIFO, shared | `OpAllocLinear` |
| Tier 3 cycle | NonLIFO and a cyclic type or `a ∈ FieldPts+(a)` | `OpAllocLinear` |

Trap, verified: Tiers 2 and 3 were labels. The only place that emitted `OpDealloc` or
`OpRelease` for Go code is `delete(m, k)` on a map whose values are Tier 2 objects (analyze.fc:2603).
Everything else in Tier 2/3 was a general heap allocation that was never freed. Reports that
counted "164 reference-counted" objects (compiler-review) describe labels, not behaviour. Do not
carry the five-tier vocabulary over. Carry over "place = the instruction that is emitted".

The review's search order for a place (compiler-review §"A universal placement decision") is the
better model: eliminate, scalar-replace, read-only constant, frame slot, caller-provided storage,
lexical region, transfer to a bounded owner, else refuse.

## Other promotions that worked (verified)

- Read-only `string([]byte)` / `[]byte(string)` copies are removed when the summary proves the
  converted value does not escape and goes only to a converged reader (`elideReadOnlyConvCopies`,
  analyze.fc:122, commit d7d8e91).
- Constant-argument specialization (`spec.fc`): a function called with a constant function
  pointer or a constant syscall number is cloned as `<name>$spec<id>` (unique names: commit 8aa33ec).
- Constant string concatenation folding through single-assignment locals made `hello.go` pass
  `--no-heap` (K9, IMPLEMENTATION.md §16). The first strict failure of hello was `"ZeroGo" + "!"`.
- Constant string boxes (`ConstStrBoxSpec`) become static `.rodata` globals (commit 38be158).
- Impossible comma-ok type assertions (no reachable concrete type satisfies `T`) fold `ok` to
  false and prune the arm (`narrowImpossibleTypeAsserts`, analyze.fc:1699).
- Cold unrecovered panic: if no reachable function arms `recover` (`OpSetJmp`), `panic` is a
  process exit, so allocations on a block that ends in `panic` are stack or block region
  (region.fc:1657, analyze.fc:1264).

## What blocked zero heap on the echo server

Numbers from compiler-review-2026-12-14.md (zerogo 16f799f, claimed, single runs): 1,272
functions, 115,851 instructions, 341 final heap operations, 340 errors, 2 region operations,
1 joined spawn. Top sources by reported errors: `dns/dnsmessage` 56, `net/dnsclient_unix.go` 28,
`net/netip` 23, `time/zoneinfo_read.go` 20, `net/dial.go` 20.

Later (claimed, IMPLEMENTATION.md §16, commits 9c4f4ec, e2a0b7c): 0 DNS/tzdata code reachable,
`alloc_overflow=false`, ELF 679 KiB, heap ops 204 → 196 after per-fiber regions. Strict echo (K11)
never passed.

How the DNS paths were removed, verified: `golower/reach.fc` has an abstract domain with
`NumericPort`, `NumericIP`, `NumericHostPort`, `ZeroStruct` (reach.fc:14) and hard-coded
knowledge of `net.SplitHostPort`, `net.JoinHostPort`, `net.parsePort`, `(*TCPAddr).String`,
`netip.ParseAddr`, `time.IsZero`, `net.minNonzeroTime` and `internal/bytealg` (reach.fc:1649,
1737–1800). Commit a95e425 says these rules were removed; the code at 57ca508 still has them. This
is exactly what ROADMAP "Принцип 1" forbids. The general mechanism the review proposed instead:
propagate value properties (family, numeric host, port range) through typed operations and
library summaries (compiler-review, Experiment B).

Real blockers named by the review (still open): `bufio.Reader.ReadString` has no length bound
(Experiment H); `errgroup.Go` acquires a token after `Accept`, so 9 connections can be live with
`SetLimit(8)` (Experiment E); the default arm of `runServer` returns without `Wait` (Experiment F);
error values carry text from implementations (Experiment I).

## What the limits hid

- `MaxAllocs = 1024`: overflow merged late sites into one id, which got Tier 2 and skipped
  `--no-heap` checks (VISION.md §2 "Защо броят на нарушенията не е цел", claimed). Echo
  diagnostics were 164 with 512 slots and 266 with 2048 slots: the count measured the table,
  not the program.
- `FinalizeMemoryAudit` walks at most 2048 blocks per function and treats more as all reachable;
  the review says 512 and `OpSwitch` (older revision). Dead error arms were counted as live.
- Audit counter increments before `hasDiagAt`, and diagnostics are grouped by file: 341 ops vs
  340 errors (compiler-review).
- `MaxSpawnSites`, `MaxChanSites`, `MaxClosSites` = 256; `MaxIfaceSites` = 2048
  (golower/state.fc:14). Overflow behaviour per table: unknown, check each `Cnt < Max` site.
- Interface dispatchers switch over at most 32 implementing types (golower/helpers.fc:869).
  A 33rd type is not in the switch and goes to the fail block. Verified; no diagnostic seen.
- `finalizeLocalAllocas` used a 64-candidate mask and 6 passes (VISION.md §2, claimed).

Rule for the rewrite: every fixed table must report its own overflow as a refusal with the
table's name. A truncated mask is not an empty mask (review §"What a summary must say").

## Abandoned

- Five-tier labels with RC/ORC: never freed anything outside `delete` (above).
- `--heap=SIZE` budget: rejected by the owner on 2026-12-17 (proposals/MEMORY.md "Решено: общ
  дял heap няма"). Memory is either bounded by proof or refused.
- Count of violations as a goal (VISION.md §2).

## If doing it again on High-MIR

High-MIR property (general rules, no Go names):
- points-to over typed places with per-field facts (MEMORY.md already chose this);
- per-function summaries with explicit `Unknown` and reason, keyed by instruction, no global cap;
- the placement search order above, with the emitted instruction as the only truth;
- static placement for allocations executed a bounded number of times (MEMORY.md: ≤ 1 MiB);
- refusal with file, line and the missing bound.

Go front end: map Go constructs to plain allocations without guessing places; mark
`sync.Once`-like singletons only through general "executes at most once" facts, not by name.
Never recognise a std function by name (reach.fc is the counter-example).
