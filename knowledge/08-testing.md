# 8. Testing knowledge: the $GOROOT/test corpus, errorcheck, fuzzing, differential runs

Reader: whoever sets up acceptance for the new ZeroGo and back ends. Scripts live in
zerogo@57ca508:scripts/. `check_goroot_tests.py` does not depend on the compiler's internal path and
stays in use (ROADMAP §"Корпусът $GOROOT/test"). The others are deleted with the old path or are
High-MIR tools (`check_high.py`, `fuzz_high.py`, `fuzz_memory.py`) that are worth keeping.

## Corpus harness (verified, scripts/check_goroot_tests.py)

Selection, per file (`parse_directive`, :27):
- The first line is the directive (`// run`, `// compile`, `// build`, `// errorcheck`, …).
  `skip` and files without a directive are skipped with a counted reason.
- `//go:build` in the first 20 lines: `cgo` (without `!cgo`) is skipped; a tag naming another OS or
  architecture without `linux`, `amd64` or a negation is skipped.
- `// run` with flags (`-gcflags`, …) is skipped (`run-with-flags`); `// errorcheck` with flags
  (optimizer diagnostics, `-lang`) is skipped.
- Files importing `"C"`, `"plugin"`, `"testing"`, `"runtime/cgo"`, `"runtime/pprof"`,
  `"runtime/trace"`, or `"go/…"` are skipped (:20).
- Trailing `.go` names after `// run` are sibling sources: the harness copies the test and those
  files into one package directory and builds the directory. Other trailing words are program
  arguments.
- Default modes `run,compile,build`; `errorcheck` on request; `--subdir fixedbugs`; `--jobs` up to 8;
  build timeout 15 s, run timeout 5 s.

Comparison (`run_test`, :186):
- Build failure is classified by text: compiler crash (signal), validation, lowering, codegen,
  parse, type check, other (`classify_build_failure`, :101).
- `compile`/`build` pass when the build succeeds.
- `run`: non-zero exit → crash (signal) or exit failure. If `<test>.out` exists, pass when stdout
  equals it or when stdout + stderr equals it ("Go's own runner compares both streams together;
  println writes to stderr"). Without `.out` and with `--compare-go`, compare both streams with
  `go run`.
- The build's "`N of M allocations use the heap`" line is recorded per test, so memory placement is
  measured on the corpus as a side effect.

Pareto report: normalised first diagnostic per failure (file:line prefix removed, quoted names →
`'X'`, numbers → `N`), top 25 reasons with one example each, counts by stage, JSON report. The
work was organised as "waves": fix the top reason, rerun, repeat (commit messages "Pareto wave 3 …
10", "fixedbugs wave 1 … 6l").

## Errorcheck (verified, check_errors, :138)

`zerogo lint --json --all-errors` on the test. Expected lines come from `// ERROR "re"` and
`// GC_ERROR` comments (commented-out lines with `////` ignored). A test passes when the compiler
reports an error on every expected line and on no other line. The message text is ZeroGo's own and
does not decide the result; the report counts how many lines also match Go's regular expression.
Reasons: "missing error lines", "extra error lines", "accepts a program that Go refuses".
Results: 100 → 118 of 489 after exact constants (commit f909660); 119 at ROADMAP time. Main gap:
assignability rules between types.

## Results and the remaining failures

| Measurement | Result | Source |
|---|---|---|
| top level + fixedbugs, harness rules at the time | 140/162 + 1041/1121 = 92.9 % | IMPLEMENTATION.md §15.1 (claimed) |
| same, with stderr compared too | 1164/1283 = 90.7 % (main 138/162, fixedbugs 1026/1121); 91.2 % bar | ROADMAP table (2026-12-17) |
| High-MIR path at deletion time | 458/1283 = 35.7 % | ROADMAP |
| corpus size, Go 1.27.5 | 3410 files: 1082 run, 672 errorcheck, 531 compile | ROADMAP |

Why the old path's last ~9 % failed (what is recorded; no full Pareto output was committed):
- `os/exec` `Output()` returns empty: 9 tests (OLD_PATH_DEFECTS.md lists them). Before a fix these
  tests "passed" by exiting 0 with no output: an empty-output false pass. Rule: a `run` test without
  `.out` must still be compared with `go run`, or it measures nothing.
- Frame over 2 GiB (`bug361.go`).
- No collector: `issue15277.go` reads MemStats and expects memory to fall after GC.
- Call stack introspection (`runtime.Callers`, `Stack`): `issue21879.go` and others.
- Fixed stacks: deep recursion (`peano.go`, `splitload_pointer_compare.go`).
- Address identity of zero-size objects (`zerosize.go`, Go makes no promise).
- Slow tests near the 5 s limit under load (`divmod.go`, 3.5 s).
- Unknown: the rest of the ~119 failures. Rerun `check_goroot_tests.py --json` with the old binary
  from history (zerogo@57ca508, `make build`) to get the full list.

## Differential fuzzing against Go (verified, scripts/fuzz_diff.py)

Seeded generator of valid Go programs (`GoProgGen`) built from 10 block generators: arithmetic with
division and shifts, control flow (if/switch/fallthrough/for), defer/panic/recover, closures and
multiple returns, slices and maps, structs and interfaces with assertions and type switches,
floats and strings, generics (`Box[T]`), goroutines with buffered channels and `select`, compound
assignment on map/slice/pointer. Each case: `go run`, then `zerogo build` and run; compare exit code
and combined output. `--seed`, `--case N --keep file` reproduce one case. 100/100 exact match
recorded (IMPLEMENTATION.md §15.4). It found the deferred named-result bug (commit 92ae1d2).

Tricks worth keeping (verified in the doc strings):
- `fuzz_memory.py`: programs with lists, trees of slices, appends, sub-slices, copies, strings,
  pointers to variables and fields, and `unsafe` (field address, slice data, address from a
  number). Variables keep some objects and drop others, so a place reused too early changes the
  output. It does not print `cap` after `append`, because Go does not promise it. Loops have bounds,
  so most programs need no heap.
- `fuzz_high.py`: integers of every width, float32/64, structs, arrays, goto, fallthrough, labels,
  multi-result calls, recursion, package variables changed only in `main` ("Go does not say when an
  expression with a call reads them"). About 40 % of programs panic (division, shift, index,
  `panic`); then ZeroGo's output must be a prefix of Go's with the same status, because Go also
  prints the goroutine trace. A refused program is a failure ("the code may be right and the check
  too weak"). Failures stay in `--keep`.
- `check_high.py`: builds `testdata/s0/*.go` for linux-amd64 and linux-riscv64 through High-MIR;
  the compiler runs each file in a machine model and refuses to write it if the chain report fails;
  the amd64 binary also runs natively. Has a table of programs that must be refused without a heap
  and of command-line combinations that must be refused with a given message.

## Other harnesses (verified unless marked)

- Examples parity (CI): 14 example programs built by ZeroGo and by Go 1.27.5, outputs diffed, on
  Linux and natively on Windows (ci.yml:59, :322).
- `check_std_examples.py`: 123 `Example*` functions from the pinned std, compared with their
  `// Output:` comments (doc 05). No Go toolchain needed.
- `check_stage5_corpus.py`: `unsafe.Sizeof/Alignof/Offsetof` and interior pointers vs Go; tooling
  matrix (`go.mod`, `vendor/`, `replace`, build tags, multi-file packages, exit codes); an
  8-program user corpus (5 core + 3 hold-out written after the fact, to detect overfitting); 5
  FinCore vs ZeroGo ownership parity pairs (`testdata/parity/*.go|.fc`).
- Negative tests by name: `testdata/*_negative.go` (region reuse, constructors, interfaces,
  panic/recover, static once, reachability, channel lifetime). Each one is a program the analysis
  must not optimise. Keep the habit: every promotion rule has a negative program.
- `check_shared_fiber.py`: two ZeroGo workers run on FinCore's `std/fiber` through the SysV C ABI,
  with ZeroGo's absolute addresses kept and the host placed above them (no loader).
- `sandbox_run.py`: runs a binary with `unshare --user --net`, `RLIMIT_CPU/AS/FSIZE/NOFILE`,
  `RLIMIT_CORE=0`, a scrubbed environment, a process-group timeout with SIGKILL, and a JSON report.
- `receipt.py`: build to a staging path, `zerogo verify --json`, optional `go run` comparison,
  publish atomically with `receipt.json` only if every gate passes; `verify` recomputes all
  SHA-256 hashes independently.
- Unit tests in FinCore (`golower_test.fc`, 2,391 lines): build Low-MIR by hand and check flags,
  tiers and promotions. Trap: `finc test` with more than 51 Test functions in one package fails to
  build the test main and exits 0 (memory note "finc test limit"). A green unit run proved nothing
  in such a package.

## Traps in testing that cost time

- Comparing only stdout: Go's `println` writes to stderr; `.out` files may hold both.
- Exit 0 with empty output counted as a pass (os/exec case above).
- Two measurement rules for one number: 92.9 % (stdout only) vs 91.2 % (both streams). Always
  state the rule with the percentage.
- Single timing runs reported as improvements (compiler-review §"Reproduction notes").
- `file` output as target acceptance (doc 06).
- Directory listing order changed which variables initialised first; sort inputs.

## If doing it again on High-MIR

Keep `check_goroot_tests.py` unchanged as the language bar, with named regressions (a test the old
path passed and the new one does not). Turn every corpus fix into a small High-MIR test of the
general mechanism (ROADMAP). Keep the differential fuzzers and their prefix rule for panics. Add per
target: the same corpus slice run in an independent VM or emulator, and refusal on any unsupported
instruction.
