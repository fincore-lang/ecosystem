> Историческа бележка за предаване на работа. За текущите планове вижте [индекса](../../README.md).

# ZeroGo Handoff Document

> **Last updated:** 2026-12-10 (v0.15.0)
> **Repository:** https://github.com/fincore-lang/zerogo (local: `/home/rossen/dev/zerogo`)
> **Host Compiler:** FinCore `v0.52.2` (`/home/rossen/dev/fincore-lang/finc/bin/finc`, repo: `fincore-lang/fincore`)
> **Target Go Version:** **Go 1.27.5** parity (installed globally via `mise`; runtime stdout for valid sound Go; stricter compile-time bug detection than official `go build` derived from general compiler principles — zero hardcoded type/method names; multi-device zero-GC/zero-LLVM target roadmap to take on TinyGo!)

---

## 1. Core Design Philosophy & User Rules

Always preserve these non-negotiable principles from the project owner:

1. **Fix FinCore First, Never Work Around It:** ZeroGo is written in FinCore to stress-test FinCore on a real compiler. If you encounter any FinCore compiler/stdlib bug or missing capability, fix FinCore (`/home/rossen/dev/fincore-lang/fincore`) first, test with `make lint && make bootstrap`, commit/tag/push FinCore, and then continue in ZeroGo.
2. **100% Standard Go Syntax (Zero Extra Syntax):** Never add custom keywords or annotations to Go. Target **Go 1.27.5** semantics and stdlib APIs.
3. **Standalone Single Executable:** `bin/zerogo` must be a single self-contained native binary (~1.75 MB currently, embedding 777 KB of Go 1.27.5 stdlib) that requires **zero installed Go, zero GCC/LLVM/as/ld, and zero external stdlib files on disk** (stdlib is embedded via `embedBytes("std.bin")` in `gostd/`).
4. **Zero Tracing GC — 5-Tier Static Memory Engine (Variant B):**
   - **Tier 0 (`Stack`):** non-escaping allocations & small constant `make([]T, N)` (0 heap, 0 RC).
   - **Tier 1 (`Scoped Bump Region`):** LIFO/temporary allocations reclaimed in O(1) (3 instructions on return; `rep stosq` zeroed).
   - **Tier 2 (`Inferred Linear, 0-RC`):** uniquely owned non-LIFO allocations on 16 KiB BiBOP slabs with **zero RC operations** and automatic `RtBibopFree` on `delete(m, k)`.
   - **Tier 2 (`BiBOP-RC Fallback`):** shared/aliased non-LIFO acyclic allocations — automatic fallback ONLY for logically valid shared Go code; emits actionable lint warning (`ZGO-W001`/`ZGO-W003`).
   - **Tier 3 (`Cycle ORC`):** escaping cyclic types detected statically via type-graph SCC (`ZGO-W004`).
   - **`--no-heap` Flag:** rejects all non-LIFO heap allocations (`ZGO-E004`) for FinCore-grade zero-heap determinism.
5. **Stricter Than `go build` From Deep Principles (Not Bug Parity & Zero Hardcoded Special Cases!):**
   - **Logically buggy Go** (even if `go build` compiles it) → **compile-time error** (`ZGO-E001..E009`) derived from general compiler principles (inferred 2-state linear typestate, Cooper-Harvey-Kennedy CFG natural-loop progress, call-graph SCC termination, path-sensitive value/nullness abstract interpretation, Andersen escape/ownership).
   - **Logically valid Go** that forces unnecessary heap/RC/cycle cost or contains dead/redundant operations → **compile with fallback + emit warning** (`ZGO-W001..W007`), also usable purely as a fast static Go linter (`zerogo lint ./...`) without emitting binaries.
   - **Stdlib bugs:** If compiling official Go 1.27.5 stdlib files reveals real static bugs (resource leaks, races, non-total/OOB issues) in Go's stdlib itself, fix them in our embedded `std/` (BSD-3-Clause permits modifications — see `THIRD_PARTY_LICENSES/GO_LICENSE`) and document every finding!

---

## 2. Current Architecture & What Works Today (v0.11.0)

### Package Map
- `gopool/` — flat-arena string interner, file table, line/col lookup, diagnostics, pure-integer IEEE-754 decimal + **hex float (`0x1.8p+3`, `0x1p-1022`)** literal parser & `F64BitsToF32Bits` (`float.fc`).
- `golex/` — Go lexer with ASI, Unicode escapes (`\uXXXX`/`\UXXXXXXXX`, octal, UTF-8 runes), hex floats (`0x1p127`), and native `//go:build` + `*_GOOS`/`*_GOARCH` evaluator (`buildtags.fc`).
- `goast/` — Go recursive-descent + Pratt parser (`NKFile`, `NKImport`, `NKFuncDecl` & `NKTypeDecl` with generic type param lists `[T C]`, generic receiver methods, generic struct composite literals, inferred-length `[...]T{...}` array literals, **Go 1.26/1.27 `new(T | expr)`**, 64-expression `case` lists, `NKVarDecl`, `NKConstDecl`, `NKTypeStruct`, `NKTypeIface`, `NKSwitch` + type switches, `NKLabel`/`NKGoto`/`NKFallthrough`, labeled `break`/`continue`, generic instantiation, AST `CloneSubtree`).
- `gotype/` — multi-package Go typechecker (`CheckPackages`), Pass 1b cross-file package-level constant resolution (`compress/flate`), Pass 2b fixed-point struct/array/named layout resolver, **Go 1.26/1.27 `new(expr)`**, **Go 1.17+ `(*[N]T)(slice)` & `(*[N]T)[:]` / `len(*[N]T)`**, generic types/aliases/methods, method values & expressions, Go 1.23–1.27 range-over-func iterators, embedded-interface method promotion, qualified package type conversions, `const len("str")`/`len(arr)` folding, inferred-length `[...]T{...}` arrays, `panic(v)` interface flow recording, predeclared `error` & `comparable`, `min`/`max`/`copy` builtins, `unsafe.*` intrinsics, variadic `...T`, closure lifting & nested capture analysis, generic callback inference, `*[N]T` auto-deref, and 5-type-parameter Go Generics Monomorphizer.
- `golower/` — direct Go AST + `TypeEnv` → universal `fmir/ir.Module` lowering (`lower.fc`, `expr.fc`, `helpers.fc`, `state.fc`), whole-program AST reachability pruning (`reach.fc`), pure core-fMIR Go runtime helpers (`go_rt.fc`), post-`fverify` Andersen refinement / 5-tier promotion / per-call-site devirt / principle-based linear & typestate / progress / syscall contracts (`analyze.fc`), and relational VRange verifier (`vrange.fc`). **Both `gomir/` and `gocodegen/` have been completely deleted** — all 8 native targets (`linux-amd64`, `windows-amd64`, `linux-arm64`, `linux-riscv64`, `wasm32`, `rp2040`, `avr`, `wgsl`) compile directly via `fmir` + `fverify` + `fcodegen`!
- `gostd/` + `std/` + `scripts/pack_std.py` — embedded Go 1.27.5-compatible stdlib (`gostd/std.bin`, 776.9 KB, **139 files across 66 packages**, packed with `//go:build` filtering):
  - **44 Upstream Go 1.27.5 Packages:** `errors` (`errors.go` + `join.go`), `unicode/utf8`, `unicode/utf16`, `cmp`, `slices`, `maps`, `sort`, `bufio`, `math`, `math/bits`, `internal/byteorder`, `hash`, `hash/fnv`, `hash/adler32`, `hash/crc32`, `hash/crc64`, `container/heap`, `container/list`, `container/ring`, `path`, **`net/url`**, `encoding/base64`, `encoding/base32`, `encoding/hex`, `encoding/binary`, `encoding/csv`, `encoding/pem` (with `[ZGO-E001]` leak fix on line 308), `crypto/md5`, `crypto/sha1`, `crypto/sha256`, `crypto/sha512`, **`crypto/aes`**, **`crypto/cipher`**, `crypto/subtle`, `crypto/internal/constanttime`, `crypto/internal/fips140/{alias,sha256,sha512,subtle,aes,aes/gcm}`, `crypto/internal/fips140deps/byteorder`, **`compress/flate`**, **`compress/zlib`**, **`compress/gzip`**.
  - Plus **pure Linux-syscall `syscall` (files + sockets), `os`, `time`, `net` (TCP `Listen`/`Dial`/`Accept`), `net/netip`, `internal/godebug`**, and `fmt`, `unicode`, `iter`, `crypto`, `crypto/hmac`, `crypto/internal/boring`, `crypto/internal/fips140`, `crypto/internal/fips140only`, `internal/bytealg`, `strings`, `bytes`, `strconv`, `io`, `sync`, `sync/atomic`.
- `fmir` + `fsolve` + `fverify` + `fcodegen` — universal language-agnostic IR, solver, formal verifier, optimizer, and 8-target native backends (`linux-amd64`, `windows-amd64`, `linux-arm64`, `linux-riscv64`, `wasm32`, `rp2040`, `avr`, `wgsl`).
- `main.fc` + `gomod.fc` (uses FinCore `std/path` & `std/bytes` directly!): CLI (`zerogo build`, `zerogo lint [./...]`, `zerogo audit`, `zerogo version`) + `go.mod` parser + `vendor/` / `$GOMODCACHE` / local-module resolver + recursive `./...` walker.

### Verified Metrics (All 16 Unit Tests PASS + All 13 Real Go Examples EXACT MATCH vs Go 1.27.5)
- `make build && make test`: 16/16 PASS (`golex` ×2, `goast`, `gotype` ×2, `gomir` ×9, `gostd`, `gocodegen`).
- Compiler binary size: **~1.75 MB** (includes 777 KB of 139 embedded Go 1.27.5 stdlib files across 66 packages, 100% standalone `env -i`).
- Output sizes vs `go build -ldflags="-s -w"` (Go 1.27.5):
  - `hello.go`: **1,420 B** (1,078.9× smaller), `examples/shapes/`: **9,338 B** (165.4× smaller, `--no-heap` PASS, 0 lint warnings)
  - `examples/file_cli_and_verify.go`: **100 KB** vs 1.86 MB (**18.5× smaller**, 100% EXACT MATCH)
  - `examples/net_crypto_and_gzip.go` (TCP + `net/url` + FIPS-140 AES-256-GCM/CTR + `compress/gzip` + `zlib` + `flate`): **949 KB** vs 2.75 MB (**2.9× smaller**, 100% EXACT MATCH)

---

## 3. Known Gaps & High-Priority Next Steps

### D. Real Go TCP Echo Server with `golang.org/x/sync/errgroup` — **COMPLETED IN v0.12.0!**
- [examples/echo_server/main.go](https://github.com/fincore-lang/zerogo/blob/16f799fbe0cb00cbada38002704f7b0e47c49db7/examples/echo_server/main.go) with unmodified vendored `golang.org/x/sync/errgroup v0.25.0` compiles cleanly to a **167.9 KB** zero-GC native ELF64 binary (vs **2.31 MB** Go 1.27.5 — **13.7× smaller**) and passes **20/20** consecutive bit-for-bit runs!
- Built on FinCore's algebraic effect / one-shot delimited continuation model (`gocodegen/rt_eff.fc` + `std/internal/zfiber/`), with per-fiber isolated Tier-1 bump regions + `defer`/`panic` stacks, non-blocking `epoll` TCP (`std/net`), channels (`chan T`, `<-chan`, `chan<-`, `make`, `close`, `len`, `cap`, `select`, `for range ch`), `std/context`, cooperative `std/sync`, and MIR-level dependent-type syscall contracts (`[ZGO-E010]`).

### A. Next Milestones (`v0.13.0` → `v1.0.0`) — Taking on TinyGo & Full Multi-Core / Relational BCE!
Always consult `/home/rossen/dev/fincore-lang/finc/` (`compiler/codegen/`, `compiler/mir/vrange.fc`, `std/fiber/`, `std/datalog/`, `std/arena/`) to reuse FinCore's proven designs and stdlib directly, and fix FinCore itself first if any compiler/stdlib issue is found.
1. **`v0.13.0` — Multi-Device Backends (`--target=wasm32`, `--target=rp2040` ARM Thumb-16, `--target=avr`) — Taking on TinyGo!**
   - Mirror FinCore's proven `compiler/codegen/{wasm_mir.fc, thumb_mir.fc, avr_mir.fc}` directly on top of `gomir/` to compile **unmodified standard Go** into tiny zero-GC, zero-LLVM WebAssembly (`.wasm`), RP2040/Cortex-M0+ (`.uf2`/`.elf`), and AVR Arduino (`.hex`) binaries with `--no-heap` static SRAM proofs!
2. **`v0.14.0` — Relational Dependent-Type Value-Range MIR Pass (`vrange.fc` port) & `encoding/json` + `net/http`:**
   - Port FinCore's Flix-style Lattice Datalog Value-Range & Relational BCE (`finc/compiler/mir/vrange.fc`) under standard Go syntax — propagating `0 <= n <= len(buf)` from MIR syscall dependent contracts all the way into user Go `buf[:n]` slicing, plus zero-GC `encoding/json` and `net/http` client/server over our `epoll` fiber runtime!
3. **`v1.0.0` — M:N Multi-Core Worker Pool (`SYS_clone` + `futex` + FS-base TLS), Tier-3 Local ORC, & Full Benchmarks:**
   - Extend `zfiber` from cooperative 1:N to M:N multi-core OS worker threads (mirroring FinCore `std/fiber/fiber.fc`), add Tier-3 local ORC cycle collector, lazy stdlib source materialization under `-g` for GDB TUI, and publish full Go 1.27.5 & TinyGo benchmarks.

### E. Backend Speed & Codegen Polish
- Extend `mir_x64.fc` register allocation beyond locals to **temporary MIR values** (`R10`, `R11`, `R8`, `R9` live-interval linear scan) + small function inlining (`Area()`, `Points()`, `isASCIIWhitespace()`) to beat `go build` on `examples/shapes` as well (currently 12.3 ms vs 7.2 ms on 50k iterations; already faster on `fib`, `quicksort`, `bibop_cache`, and `linear_drop`).
- Complete automatic `OpDrop`/`OpRCInc`/`OpRCDec` emission on local variable overwrites and scope exits (currently live on `OpMapDel` + `OpAlloc`).
- Watch out for `MirGenCtx.valOff[1024]` if a single huge Go stdlib function exceeds 1,024 MIR values — bump or make dynamic/larger (`4096`) when ingesting larger upstream files like `encoding/json`.

---

## 4. Quick Commands for Next Agent

```bash
cd /home/rossen/dev/zerogo
make build              # packs gostd/std.bin + builds standalone bin/zerogo
make test               # runs all 16 FinCore unit tests across 6 packages
./bin/zerogo build --no-heap -v -o /tmp/shapes examples/shapes
./bin/zerogo lint examples/bibop_cache.go
./bin/zerogo audit examples/net_crypto_and_gzip.go
gh run list --repo fincore-lang/zerogo --limit 5
```

Related FinCore repo: `/home/rossen/dev/fincore-lang/finc` (`make lint && make bootstrap` to validate any FinCore compiler fix).
