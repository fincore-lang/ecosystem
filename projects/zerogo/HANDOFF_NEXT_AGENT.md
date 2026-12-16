> Историческа бележка за предаване на работа. За текущите планове вижте [индекса](../../README.md).

# ZeroGo & FinCore Ecosystem — Handoff for Next Agent

> **Status Date:** 2026-12-10
> **Current Milestone Achieved:** Both `zerogo/gocodegen/` AND `zerogo/gomir/` are **100% DELETED**. ZeroGo (`v0.15.0`) lowers **directly** from `goast.Tree` + `gotype.TypeEnv` → universal `fmir/ir.Module` via `zerogo/golower/`, verifies via `fmir` + `fverify` + `golower/analyze.fc` + `golower/vrange.fc`, and compiles across all 8 targets via `fcodegen` — with **14/14 unmodified Go 1.27.5 examples bit-for-bit EXACT MATCH**, **18/18 unit tests PASS**, **-46.5 MiB BSS saved**, **ZERO Go-specific opcodes in `fmir`**, and **ZERO Go runtime code in `fcodegen`**.

---

## 1. Strict Architectural Guardrail (User-Mandated — DO NOT VIOLATE)

1. **`fmir` and `fcodegen` MUST remain 100% universal and language-agnostic.**
   - **NEVER** add Go-specific opcodes to `fmir/ir/dialect.fc` or `fmir/ir/inst.fc`.
   - **NEVER** add Go-specific runtime routines (Go formatting, Go hash maps, Go slices, Go UTF-8, Go panic/recover, Go interfaces) to `fcodegen`.
   - Universal low-level primitives ARE welcome in `fmir`/`fcodegen` when any systems language needs them (e.g., `OpMemCopy`, `OpFuncAddr`, `OpClosureEnv`, `OpSetJmp`, `OpLongJmp`, `OpSyscall Aux=1` for process `argc/argv/envp`, `OpContStart/Yield/Resume Aux=1` for caller-provided-stack one-shot delimited continuations, `Module.InitFunc`).
   - All Go-specific runtime helpers (`__zgo_*`) MUST live inside `zerogo` synthesized as ordinary `ir.Func` functions using pure core `fmir` (in `zerogo/golower/go_rt.fc`).
2. **Finish Item #1 completely BEFORE starting Item #2.**

---

## 2. Repository State (All Pushed & Green)

| Repo | Version / Commit | State | Notes |
|------|------------------|-------|-------|
| `/home/rossen/dev/fincore-lang/fmir` | `v0.3.0` | Clean & pushed | Added universal `OpMemCopy`, `OpFuncAddr`, `OpClosureEnv`, `OpSetJmp`, `OpLongJmp`, `Module.InitFunc`, raised capacities (`MaxFuncs=4096, MaxBlocks=32768, MaxInsts=262144, MaxVals=262144, MaxArgs=262144`), explicit arena-overflow diagnostics in `ir/validate.fc`. 0 Go-specific opcodes. |
| `/home/rossen/dev/fincore-lang/fcodegen` | `v0.7.0` | Clean & pushed | Fixed critical multi-return copy-prop bug in `opt/opt.fc` (`OpReturn Aux>=2`), DCE `UseCnt` tracking, e-graph same-function dominance check, direct O(1) `LowerCtx.ValOff[ir.MaxVals]` in `backend/x64/lower.fc`, full SSE2 `f32` + NaN-safe float comparisons, universal `emitNarrow`, `_start` `argc/argv/envp` capture, closure `R10` ABI, `OpSetJmp`/`OpLongJmp`, caller-provided-stack `LblContExt*`, aggregate/multi-return >32B via `BssRetBuf`. |
| `/home/rossen/dev/fincore-lang/zerogo` | `v0.15.0` | Clean & pushed | **`zerogo/gocodegen/` AND `zerogo/gomir/` DELETED.** Direct `goast+gotype -> golower -> fmir -> fverify -> fcodegen` pipeline across all 8 targets (`linux-amd64` default, `windows-amd64`, `linux-arm64`, `linux-riscv64`, `wasm32`, `rp2040`, `avr`, `wgsl`). Pure core-fMIR Go runtime in `golower/go_rt.fc`. **14/14 examples EXACT MATCH vs Go 1.27.5**, **18/18 unit tests PASS**, **-46.5 MiB BSS saved** (`332.9 MiB -> 286.4 MiB`). |
| `/home/rossen/dev/fincore-lang/finc` | `main` (`904ebfc`) | Clean & pushed | Contains `DESIGN_V2.md` (the FinCore v2.0 language & syntax redesign plan for Item #2). |
| `/home/rossen/dev/fincore-lang/fsolve` | `main` (`c52419c`) | Clean & pushed | No pending changes. |
| `/home/rossen/dev/fincore-lang/fverify` | `v0.3.0` | Clean & pushed | Bumped `fmir` to `v0.3.0`; upgraded universal `verify/andersen.fc` with `OpCast`/`OpFatMake`/`OpFatMeta`/`OpExtractField`/`OpMemCopy` propagation, multi-return `OpReturn Aux>=2`, and transitive `FieldPts` escape/cycle closure (4/4 tests PASS). |

---

## 3. Verified Parity & Test Baseline

All 14 Go examples in `/home/rossen/dev/fincore-lang/zerogo/examples/` compile with default `./bin/zerogo build -o <out> <src>` (no special flags) through pure universal `fmir` + `fverify` + `fcodegen/opt` + RUP Translation Validation + `fcodegen/backend/x64` (`LinkELF64WithSymbols`) and match `go run` (Go 1.27.5) **bit-for-bit (14/14 EXACT MATCH)**:

1. `examples/hello.go`
2. `examples/fib.go`
3. `examples/quicksort.go`
4. `examples/linear_drop.go`
5. `examples/bibop_cache.go`
6. `examples/stdlib_demo.go`
7. `examples/upstream_stdlib.go`
8. `examples/closures_and_encoding.go`
9. `examples/file_cli_and_verify.go`
10. `examples/iterators_and_crypto.go`
11. `examples/methods_panic_and_csv.go`
12. `examples/net_crypto_and_gzip.go` (including `gzip: compressed=95`, `zlib: compressed=83`, `aes-gcm`, `aes-ctr`, `url`, `tcp`)
13. `examples/shapes/`
14. `examples/echo_server/`

Unit tests: `make build test` passes **18/18** (`golex` 2, `goast` 1, `gotype` 2, `golower` 12, `gostd` 1).

---

## 4. Remaining Work (In Exact Priority Order)

### Task 1 (COMPLETED in `v0.15.0`!): Eliminate `zerogo/gomir/` Completely — DONE ✅

Currently ZeroGo's pipeline is:
```
goast + gotype  --->  gomir.Program (zerogo/gomir/)  --->  fmir/ir.Module (via gomir/fmir_bridge.fc)  --->  fverify + fcodegen
```

The goal is to eliminate the duplicate intermediate IR (`gomir.Program`, `gomir/andersen.fc`, `gomir/opt.fc`, `gomir/regalloc.fc`, `gomir/vrange.fc`, etc.) so ZeroGo lowers **directly** from `goast.Tree` + `gotype.TypeEnv` to `fmir/ir.Module`:
```
goast + gotype  --->  fmir/ir.Module (new zerogo/golower/)  --->  fverify + fcodegen
```

#### Concrete Steps for Task 1:
1. **Audit what `zerogo/main.fc` still reads from `gomir`:**
   - Check `loadAndCheck` and `runAudit` in `zerogo/main.fc`! Currently `gomir/andersen.fc`, `gomir/linear.fc`, `gomir/verify.fc`, `gomir/vrange.fc` produce audit metrics (`PathLeakCount`, `DoubleCloseCount`, `AliasRaceCount`, `VRangeBCE`, `HangCount`, `InfRecurseCount`, `DivZeroCount`, `NilDerefCount`, `LinearResTypes`, `TypestatePairs`, `SyscallContracts`, and `--no-heap` diagnostics) plus whole-program dead-function pruning (`FuncReachable`).
   - Decide what moves to **`fverify`** (universal, language-agnostic verification on `fmir/ir.Module`: points-to/escape tiers, value-range BCE, div-zero, nil-deref, infinite-recursion/hangs, linear resource leaks/double-close) vs what stays as Go-specific AST/type audit in `zerogo/gotype` or `zerogo/golower`.
   - Remember: `fverify/verify` ALREADY runs `verify.RunAll(&gFMIR, &gFAnd, &gFVR)` on `fmir/ir.Module` — inspect `/home/rossen/dev/fincore-lang/fverify/verify/` to see which checks are already there and which universal checks (e.g., dead-function reachability pruning, linear drop insertion, alias race, hang/inf-rec, div-zero, nil-deref) should be ported/wired onto `fmir`!
2. **Create `zerogo/golower/` (direct `goast` + `gotype` -> `fmir/ir.Module`):**
   - Move `gomir/fmir_go_rt.fc` -> `golower/go_rt.fc` (pure core-fMIR Go runtime helpers, unchanged!).
   - Rewrite `gomir/lower.fc` + `gomir/fmir_bridge.fc` into direct AST->fMIR lowering in `golower/` (no `gomir.Program` struct, no 2x BSS arenas!).
   - Move/port Go-specific lowering tests from `gomir/mir_test.fc` & `gomir/fmir_bridge_test.fc` into `golower/`.
   - **Important:** Check `zerogo/main.fc` BSS size — removing `gMir gomir.Program` will shrink `zerogo` compiler memory usage dramatically (~50+ MiB BSS saved!).
3. **Delete `zerogo/gomir/` (`git rm -rf gomir`):**
   - Remove all `github.com/fincore-lang/zerogo/gomir` imports from `main.fc` and `Makefile`.
   - Update `Makefile` `test:` target (`./golower` instead of `./gomir`).
   - Update `README.md` and `HANDOFF.md` to reflect the unified architecture (no `gocodegen/`, no `gomir/`).
4. **Full Verification Gate for Task 1:**
   - `make build test` passes 100%.
   - **14/14 Go 1.27.5 example parity** (exact `diff` vs `go run`) passes!
   - Standalone test with `env -i` (no `GOROOT` / `GOPATH` / `PATH` needed — verifies embedded `gostd/std.bin`).
   - Cross-target smoke tests (`windows-amd64` PE32+, `wasm32`, `rp2040`, `avr`, `linux-arm64`, `linux-riscv64`, `wgsl`).
   - Check GitHub Actions CI green on all touched repos (`fmir`, `fverify`, `fcodegen`, `zerogo`).
   - Tag a new `zerogo` release if desired (e.g. `v0.15.0`) and verify binary release workflow.

---

### Task 2 (ONLY AFTER Task 1 is 100% Complete & Pushed): Implement FinCore v2.0

Read `/home/rossen/dev/fincore-lang/fincore/DESIGN_V2.md` in full (already written, committed at `8ecf230`, and pushed).
It specifies the FinCore v2.0 language & syntax redesign designed to showcase the full power of universal `fmir` + `fverify` + `fcodegen` with cleaner ergonomics than Go and stronger static guarantees.

---

## 5. Crucial Technical Notes & Known Gotchas

1. **Contiguous Block Emission in `fmir/ir/module.fc`:**
   - `m.Emit(bid, ins)` requires all instructions of a block to be emitted contiguously without interleaving another function's blocks/instructions.
   - Always keep helper functions (`Ensure*` in `fmir_go_rt.fc`, interface dispatchers, type assertions, map iterators, unboxers) **declare-only** (`AddFunc`) during function lowering and emit all synthesized bodies in a dedicated final pass (`EmitAllBodies` / `emitBridgeHelpers`).
2. **Embedded Standard Library (`scripts/pack_std.py`):**
   - Whenever you edit any file under `zerogo/std/`, you MUST run `python3 scripts/pack_std.py` (or `make build`) to repack `zerogo/gostd/std.bin` before rebuilding `bin/zerogo`.
3. **Never leave `replace => ../...` in committed `finc.mod`:**
   - During local multi-repo dev you may temporarily add `replace github.com/fincore-lang/fmir => ../fmir` in `fcodegen/finc.mod` or `zerogo/finc.mod`, but ALWAYS tag & push dependencies first, remove `replace`, bump `require`, and run `../fincore/bin/finc get` (updating `finc.lock`) before pushing so GitHub CI stays green!
4. **Always use `timeout 5s` when executing newly compiled test binaries** to catch infinite loops cleanly.
5. **Known Minor Targets Note:**
   - `wasm32`, `rp2040`, `avr`, `linux-arm64`, `linux-riscv64` in `fcodegen/backend/` currently handle core `fmir` arithmetic/control-flow/calls cleanly (`fib.go` builds to valid binaries on all of them), while full Go stdlib runtime parity (strings/maps/slices/closures/syscalls/fibers) has been verified 14/14 on `backend/x64`. If the user asks for full WASI/ARM64/RISC-V Go stdlib parity later, extend those `fcodegen` backends generically for `OpFatMake`/`OpMemCopy`/`OpCallIndirect`/`OpSyscall`.

---

## 6. Quick Verification Script (Copy-Paste)

```bash
cd /home/rossen/dev/fincore-lang/zerogo
make build test

PASS=0; FAIL=0
for ex in hello.go fib.go quicksort.go linear_drop.go bibop_cache.go stdlib_demo.go \
          upstream_stdlib.go closures_and_encoding.go file_cli_and_verify.go \
          iterators_and_crypto.go methods_panic_and_csv.go net_crypto_and_gzip.go; do
  ./bin/zerogo build -o /tmp/test_zg examples/$ex
  timeout 5s /tmp/test_zg > /tmp/zg.out 2>&1 || echo "EXIT=$?" >> /tmp/zg.out
  (cd examples && go run $ex > /tmp/go.out 2>&1) || echo "GO_EXIT=$?" >> /tmp/go.out
  if diff -u /tmp/go.out /tmp/zg.out; then PASS=$((PASS+1)); else echo "DIFF: $ex"; FAIL=$((FAIL+1)); fi
done
for dir in shapes echo_server; do
  ./bin/zerogo build -o /tmp/test_zg examples/$dir
  timeout 5s /tmp/test_zg > /tmp/zg.out 2>&1 || echo "EXIT=$?" >> /tmp/zg.out
  (cd examples/$dir && go run . > /tmp/go.out 2>&1) || echo "GO_EXIT=$?" >> /tmp/go.out
  if diff -u /tmp/go.out /tmp/zg.out; then PASS=$((PASS+1)); else echo "DIFF: $dir"; FAIL=$((FAIL+1)); fi
done
echo "PARITY: $PASS / $((PASS+FAIL))"

# Standalone test (zero env / zero external Go installation)
env -i /home/rossen/dev/fincore-lang/zerogo/bin/zerogo build -o /tmp/zg_standalone /home/rossen/dev/fincore-lang/zerogo/examples/hello.go
timeout 5s /tmp/zg_standalone
```
