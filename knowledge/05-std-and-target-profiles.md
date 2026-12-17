# 5. The untouched Go standard library and targets it does not know

Reader: whoever builds the std archive and target profiles for the new ZeroGo. The rule is set in
ROADMAP "Принцип 1" and "Принцип 2": std source from the official release, no file changed, no
package or function named in the compiler; a target the library does not know is described by a
profile. This file records the old mechanism (zerogo@57ca508) and where it broke the rule.

## Packaging (verified, scripts/pack_std.py, go_stdlib.json, gostd/std.fc)

1. `go_stdlib.json` pins Go 1.27.5 by URL and SHA-256 of `go1.27.5.src.tar.gz`. Upgrading Go means
   editing this file and rebuilding.
2. `pack_std.py` reads the tarball once. It skips `_test.go`, `cmd/`, `testdata/`, directories
   starting with `_` or `.`, and files in `exclude_files` (empty at 57ca508).
3. Packages in `replace_packages` (`runtime`, `unsafe`) are dropped, except files listed in
   `include_files`. Those are originals that must be present (`runtime/complex.go`,
   `runtime/float.go`, and generic files of other packages); the audit fails if one is missing.
4. Build constraints are evaluated per target profile (`//go:build` expression parser and the
   `_GOOS_GOARCH.go` file name rules, pack_std.py:74–152). Each file gets a bit mask of the
   profiles that keep it. One archive serves all targets.
5. Active tags per profile (pack_std.py:55): `GOOS`, `GOARCH`, `purego`, `math_big_pure_go`,
   `netgo`, `zerogo`, `unix` where applicable, `go1.1 … go1.27`, plus profile extras. The tag `gc`
   is not set, so files that need gc's assembly are not selected. (Commit 1155a92 set `gc` for a
   while; at 57ca508 it is not set. The doc string of pack_std.py states the final decision.)
6. `generic_packages` (`hash/crc32`, `internal/bytealg`, `math`): for these packages the GOARCH
   tags are removed before evaluation, so the arch-neutral fallback files (`*_generic.go`,
   `!amd64`-style constraints) are chosen instead of files that declare assembly functions
   (pack_std.py:331). This is a tag trick, not a source change.
7. Overlays from `std/` are added. An overlay that would replace an upstream file raises an error
   (pack_std.py:369).
8. Each file is LZ4-block compressed and written to `gostd/std.bin` (format `ZGZ4`: header, sorted
   package index, per file `{path, rawLen, compLen, profileMask, bytes}`), embedded in the zerogo
   binary with `embedBytes("std.bin")`. Result: a single executable that needs no Go installation
   (CI step "Verify standalone single-exe zerogo").

## Profiles (verified, pack_std.py:37)

| Bit | GOOS | GOARCH | unix | extra tags | Used by |
|---|---|---|---|---|---|
| 0 | linux | amd64 | yes | | linux-amd64, windows-amd64, wgsl |
| 1 | linux | arm64 | yes | | linux-arm64 |
| 2 | linux | riscv64 | yes | | linux-riscv64 |
| 3 | wasip1 | wasm | no | | wasm32 |
| 4 | none | amd64 | no | baremetal, rp2040 | rp2040 |
| 5 | none | amd64 | no | baremetal, avr | avr |

Traps, verified:
- windows-amd64 compiled the Linux std (`GOOS=linux`). `runtime.GOOS` was "linux" on Windows. The
  back end mapped Linux syscalls to kernel32 (doc 06). Any std path that differs by OS (paths,
  `os/exec`, file modes, sockets) behaved as on Linux or failed at the adapter.
- "ZeroGo's data model is 64-bit on every target, so targets without a Go port keep GOARCH=amd64"
  (pack_std.py comment). On rp2040 and avr `int` and pointers were 64-bit in the source while the
  back ends implement only 32-bit or 16-bit words (doc 06). The new model (proposals/MEMORY.md
  variant A) makes word width a target parameter, which removes this.
- `GOOS=none` is only a build tag. Upstream has `*_none.go` files; the overlay adds
  `internal/goos/zgoos_none.go` with all `Is*` constants 0.

## Runtime overlay (verified, std/)

| Path | Lines | Role |
|---|---|---|
| `runtime/runtime.go` | 1,557 | the Go 1.27 `runtime` API without GC: `GOOS`, `Version`, `NumCPU`, `Gosched`, `Goexit`, panics for runtime errors, the `sync`, `internal/sync`, `reflect`, `godebug`, `fips140` and `synctest` hooks that std reaches through `//go:linkname` |
| `internal/zfiber/*.go` | ~1,650 | scheduler, channels, select, epoll (`poll_linux.go`) or none (`poll_none.go`) |
| `internal/zsys/zsys.go` | 11 | one bodyless `Syscall6(num, a1..a6)` with Linux x86-64 numbers; each back end translates |
| `internal/zrun/zrun.go` | 152 | language helpers for the High-MIR path: string compare, runes, `growslice` capacity rule, hex |
| `internal/goos/zgoos_none.go` | 26 | `GOOS=none` |

The `runtime` hooks show which std packages call into the runtime: `sync_runtime_Semacquire*`,
`notifyList*`, `reflect_resolve*Off`, `reflect_typedmemmove`, `godebug_*`, `fips140_*`,
`randn`, `write`. A new runtime must provide this set (list: `grep -n '^func ' runtime.go` at
57ca508). `Stack`, `Callers`, `CallersFrames` returned empty results; `ReadMemStats` filled
nothing at 57ca508 (commit 1155a92 claims full MemStats fields; the function body at 57ca508 is
empty, runtime.go:114).

## `//go:linkname` (verified, golower/linkname.fc:42)

std declares bodyless functions and binds them with pull (`//go:linkname local remote`) or push
(`//go:linkname name` in the implementing package) directives. `resolveLinknames` scans loaded
files for both forms and matches every bodyless function to a body by explicit target or by
canonical `pkg.name`, before reachability pruning. Unresolved bodyless functions are found later as
missing bodies. This is general; keep it.

## Assembly files (verified, asmshim.fc)

ZeroGo compiles Go source only. For a package with bodyless functions implemented in `.s`:
- A `.s` function whose first instruction is `JMP otherpkg·Func(SB)` becomes a generated
  `//go:linkname Name otherpkg.Func` line. Symbol spelling: `·` (U+00B7) → `.`, `∕` (U+2215) → `/`
  (asmshim.fc:16). This covers `golang.org/x/sys/unix` style trampolines.
- Any other assembly function stays without a body. The plan was a Go assembly front end; no
  hand-written bodies are allowed (user rule "no package workarounds").
In std itself, assembly is avoided by the missing `gc` tag, `purego`, and `generic_packages`.

## Audit of std (verified, scripts/audit_std.py)

Rebuilds the expected archive from the tarball and declared inputs and compares it byte for byte
with `std.bin` (profile 0 only). Fails on an undeclared overlay, on a missing required original,
and on any difference. Prints `N original, M compatibility, K ZeroGo runtime, packed, omitted` and
names every replaced or added file. `--strict` also fails if any substitution or omission remains;
at review time it stayed negative because `runtime` is replaced (VISION.md §3). Commit 1e63516
claims 1,619 original files with only `runtime/runtime.go` as compatibility overlay; commit 9ed0258
claims 347 packages.

## Where the old path broke "no package names in the compiler" (verified)

- `golower/reach.fc` knows `net.SplitHostPort`, `net.JoinHostPort`, `net.parsePort`,
  `(*net.TCPAddr).String`, `netip.ParseAddr`, `time.IsZero`, `net.minNonzeroTime`,
  `internal/bytealg.IndexByteString` (reach.fc:1649, :1737–1800). This removed DNS and tzdata
  from echo.
- `golower/helpers.fc:853` looks up `runtime.panicNilDeref` by name.
- `golower/lint.fc` recognises `noCopy/Mutex/RWMutex/WaitGroup/Cond/Once/Pool` by name.
- `elideReadOnlyConvCopies` and the "fast error printing" path in expr.fc:1249 check for a
  `fmt.Formatter` method.
- zfiber, zsys, zrun are recognised as runtime packages by path (`emitZfiberCall("SelectTry")`).
  That one is legitimate: they are ZeroGo's own runtime, not std.

## std examples run verbatim (verified, scripts/check_std_examples.py)

For 123 `Example*` functions of 30 packages (bufio, bytes, context, encoding/*, fmt, math/big, net,
regexp, strconv, strings, sync, time, …) the script extracts the function from the pinned
tarball's `example_test.go`, wraps it in `main`, compiles, runs, and compares with the
`// Output:` comment. No Go toolchain is needed for this check. Keep this harness: it tests std
behaviour with std's own expected output.

## Programs outside std (verified, gomod.fc)

`go.mod` parsing, `vendor/`, `$GOMODCACHE`, `replace`, `./...` walking, per-file imports (two files
of one package importing different packages named `json`, commit 464df44). Tested by
`check_stage5_corpus.py` "tooling matrix".

## If doing it again on High-MIR

High-MIR / profile property: the target profile lists primitives with contracts and bounds
(`fcodegen/profile/profile.fc` already does this for console, process args, files). The bound of
each input primitive is the source of memory bounds (MEMORY.md rule 4). A missing primitive is a
refusal that names the call chain.

Go front end and std pipeline: keep pack_std's per-profile masks, the `generic_packages` trick and
the audit. Replace `GOOS=linux` for Windows with a real `GOOS=windows` profile (std has full
Windows code; it needs `syscall` DLL calls, which the PE back end can import). Replace
`GOARCH=amd64` on microcontrollers with a word width from the target description. Delete every
std name from the compiler; reach.fc's numeric-address knowledge must become general value
properties over typed operations.
