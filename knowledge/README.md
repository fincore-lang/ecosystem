# Knowledge from the deleted FinCore code of the old ZeroGo path

These documents keep what about 37,000 deleted lines of FinCore (`*.fc`) learned. The new Go
compiler and back ends are written on High-MIR. Read the document for your task before you design
it. Each document gives the mechanism, the traps, the measured results and a split between
High-MIR rules and Go front-end work. Citations have the form `repo@commit:path:line`. Get the old
text with `git -C <repo> show <commit>:<path>`.

Commits read: zerogo@57ca508, fverify@25b3795, fsolve@29b4fd4, fmir@a0dd786, fcodegen@51376a8,
ecosystem@a325a7c. "Verified" in a document means the author read it in the code at that commit.
"Claimed" means only a document or a commit message says it.

## Documents

[01-memory-placement.md](01-memory-placement.md) describes where Go objects lived without a
collector. It covers the Andersen points-to analysis, the compositional summaries, the escape flags
and the placement tiers. It records the echo server numbers and the fixed tables that distorted
them. Tiers 2 and 3 were labels: those objects stayed on a heap that nothing freed.

[02-regions.md](02-regions.md) describes loop-scoped and function-scoped regions. It covers the
confinement proof with slot liveness, callee cloning with a region parameter, arena-backed
`append` and per-fiber arenas. It ends with what a lexical region construct in High-MIR makes
unnecessary.

[03-concurrency-defer-panic.md](03-concurrency-defer-panic.md) describes goroutines on
continuations, the M:N scheduler, channels and `select`. It covers the structured-join proofs and
their unsound points, stack sizing, and the `defer`/`panic`/`recover` lowering with its fixed
capacity.

[04-go-semantics-checklist.md](04-go-semantics-checklist.md) is a table of hard Go rules. Each row
gives the old decision and the trap: interfaces, closures, maps, strings, append growth, generics,
initialization and evaluation order, `unsafe`, reflection and the runtime API.

[05-std-and-target-profiles.md](05-std-and-target-profiles.md) describes how the unchanged Go
1.27.5 standard library was packed per target profile. It covers the build-tag tricks, the runtime
overlay, `//go:linkname`, assembly forwarding and the byte-for-byte audit. It lists the places
where the compiler still named std functions.

[06-targets.md](06-targets.md) gives one section per target: linux-amd64, windows-amd64 (PE32+),
linux-arm64, linux-riscv64, wasm32, rp2040, avr and wgsl. It covers file format, entry, system
calls, ABI and the evidence that CI really had. Only the two x86-64 targets ran real Go programs.

[07-old-verifier.md](07-old-verifier.md) reviews each component of `fverify/verify`, `fsolve/chc`
and `fsolve/crown`. It says what each one really proved and whether it is worth carrying over.

[08-testing.md](08-testing.md) describes the `$GOROOT/test` harness: selection, comparison,
errorcheck and the Pareto waves. It covers the remaining failures, the differential fuzzers with
their tricks, and the traps in measurement.

## Question → where the answer is

| Question | Document, section |
|---|---|
| Which analysis decided stack vs heap, and in what order did the passes run? | 01, "Pipeline order" |
| How many allocation sites could the analysis track, and what happened beyond that? | 01, "What the limits hid" |
| Why did the echo server never pass `--no-heap`? | 01, "What blocked zero heap" |
| Was reference counting ever emitted for Go objects? | 01, tier table and the trap below it |
| What did a function summary contain? | 01, "Compositional summaries" |
| When is an allocation in a loop safe to put in a per-iteration region? | 02, "Confinement proof" |
| How were constructors like `bufio.NewReader` given a caller's region? | 02, pass order steps 2 and 7 |
| Why are regions per fiber? | 02, "Per-fiber arenas" |
| What counted as a "joined" goroutine, and where is that proof unsound? | 03, "Structured-join proofs" |
| How were fiber stack sizes chosen? | 03, "Stack sizing and budgets" |
| Is `select` random? | 03, "Channels and select" (no: source order) |
| How many defers can a function register? | 03, "defer, panic, recover" |
| How did `append` grow, and why does it matter? | 04, `append` row |
| In what order are package variables initialized? | 04, "Package initialization" row |
| How were interface method calls dispatched? | 04, first rows; 01, limits |
| How was std packed without changing a file? | 05, "Packaging" |
| What did Windows use as GOOS? | 05, "Profiles"; 06, windows-amd64 |
| How were `.s` files handled? | 05, "Assembly files" |
| Which std functions did the compiler name, against the rule? | 05, last section; 01, echo |
| Which Linux syscalls did the Windows adapter map? | 06, windows-amd64 |
| Did arm64, riscv64, wasm, rp2040, avr ever run a Go program in CI? | 06, per target (no) |
| How was firmware memory (flash, RAM, interrupt stacks) accounted? | 06, "Bare-metal memory accounting" |
| Which verifier parts are worth keeping? | 07, component table |
| What does "a full table is never a proof" mean in practice? | 07, "Lessons" |
| How does the corpus harness select and compare tests? | 08, "Corpus harness" |
| Why did the last ~9 % of the corpus fail? | 08, "Results and the remaining failures" |
| How do the fuzzers handle panics and `cap`? | 08, "Differential fuzzing" |

## Other deleted code without its own document

`fmir@a0dd786:host/` is the `fmir-store` command. It stores High-MIR text in SQLite: `put`,
`text`, `ids`, `copy` and `swap`. The schema has immutable `objects`, `links` with a back index,
`snapshots`, `bindings`, `heads` and `derived`. Triggers refuse every update of objects, links and
snapshots (`host/sqlite/sqlite.fc:55–65`). A new file starts at version 0. When two processes create
the schema at the same time, one of them fails and reads the version again. `host/check_kill.sh`
kills a publishing process with SIGKILL in a loop. After each kill it checks that the store holds
one complete version and that restart and export keep all identities. Use the same crash test for
the High-MIR store in `ecosystem/proposals/STORE.md`.

The `zerogo` commands of the old path were `lint`/`check`, `verify`, `studio` (a local web UI on
`--port`) and `audit` (`--json`, `--html`, `--trace-reach`). Their flags were `--no-heap`,
`--no-heap=local`, `--strict`, `--strict=all`, `--all-errors`, `--json` and `--target`
(`zerogo@57ca508:main.fc:1816–2003`). The diagnostic codes `ZGO-E001..E010`, `ZGO-W001..W015` and
`ZGO-U001..U009` are described in `ecosystem/projects/zerogo/docs/PRD.md` §6.1 and
`golower/lint.fc`.

## Documents that already exist and are not repeated here

`ecosystem/ROADMAP.md` gives the order of work and the corpus table. `proposals/MEMORY.md` records
the typed memory model and the decision that there is no heap share.
`projects/zerogo/docs/compiler-review-2026-12-14.md` has the echo experiments A–I.
`projects/zerogo/docs/OLD_PATH_DEFECTS.md` lists known defects. `projects/zerogo/VISION.md` keeps the
old memory vision. `projects/zerogo/docs/FIBERS.md` and `ESP32.md` hold the plans.
`projects/fmir/VISION.md` describes High-MIR and the region multiplicity rule.
