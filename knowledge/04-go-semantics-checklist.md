# 4. Go semantics that were hard: checklist with decisions

Reader: author of the new Go front end on High-MIR. Each row: what Go requires, what the old
path (zerogo@57ca508) did, and the trap. Sources are `gotype/`, `golower/`, `std/` and commit
messages. "Fix commit" means the commit whose message names the fix; the message is the evidence
unless a code line is cited. Go version: 1.27.5 everywhere.

Most entries came from the `$GOROOT/test` corpus "waves" (doc 08). Each fixed case is worth one
small High-MIR test of the general mechanism (ROADMAP §"Корпусът").

## Front-end scale limits (verified, gotype/types.fc:12)

`MaxTypes = 65,536`, `MaxSyms = 1,048,576`, `MaxPkgs = 2,048`; scope depth 1,024 (was 64 and
silently dropped the universe scope on pop, commit 1155a92); instance table 16,384 (commit
842580a); generic call depth 48 levels tested; constant string table: full table is an error
(commit e19e091, before it gave a wrong constant silently). Rule learned: every table overflow
must be an error with the table's name. Three separate silent-overflow bugs were found this way.

## Checklist

| Area | Go rule | Old decision | Trap / evidence |
|---|---|---|---|
| Interface value | dynamic type + value | `{typeID, payload}` 16 bytes; payload > 8 bytes is boxed (allocation) | Boxing was a large share of heap sites. A compact type ID is not an `*abi.Type`; `reflect.fc` converts at the runtime ABI boundary ("Adapt ZeroGo's {type ID, payload}", golower/reflect.fc:1) |
| Method call through interface | dynamic dispatch | one `__zgo_iface_disp` per (interface, method): `OpSwitch` on type ID over implementing reachable types (golower/helpers.fc:851) | closed world; at most 32 implementing types (`var impls [32]u32`, helpers.fc:869). Embedded-interface fields dispatch through the embedded value (`FindEmbeddedIfaceForMethod`). Promoted methods via BFS over embedding (commit 2d0278b) |
| Method sets | `T` vs `*T` receivers | `LookupMethod(type, name)`; `new(T)` records `T` but asserts test `*T` | pointer-receiver methods must be searched on `*T` for boxed `T` addresses (analyze.fc:1681) |
| Method values / expressions | `x.M`, `I.M`, `T.M` | closure wrappers; `I.M(recv, args)` (commit 59aea39); generic method values (3759e97) | `go x.M()` needs a method-value closure (commit 2d4adad) |
| Nil interface checks | `x.M` on nil interface panics at evaluation | defer registration checks tag == 0 | used `tag < 4096` once; wrong (commit a7565ef) |
| Type assertion failure | `*runtime.TypeAssertionError` with exact text | overlay implements it, incl. "different scopes" text (IMPLEMENTATION.md §15.1) | message text is observable in `.out` files |
| Closures | capture by reference | `gotype/captures.fc`: after all bodies are checked, a variable never written after the literal (nor in a sibling closure) is copied; otherwise a shared cell. A single pointer capture is carried directly (commit f5079c2) | decide after checking all bodies: a later write anywhere makes the binding shared |
| Loop variables | per-iteration (Go ≥ 1.22) | per-iteration binding in range/for (corpus waves) | unknown detail; look at `lower.fc` range lowering |
| Range-over-func | iterator functions with `yield` | supported incl. `return`/`defer`/`goto` inside the body (commits 64874cd, c969e67) | `return` inside the loop body must unwind through the iterator |
| Maps | hash map, random iteration | two runtime families in pure Low-MIR: int keys and string keys, values as one i64 word (larger values boxed); open addressing, initial cap 32, grow ×2 when `(count+1)*2 > cap` (go_rt.fc:1673, :1897); FNV-1a for strings (go_rt.fc:902), SplitMix64 for ints, random start slot for range (lower.fc:3197) | keys > 8 bytes, interface keys, NaN, `-0.0`, struct keys with padding and blank fields need canonical bytes (commits d8ba1c9, 64874cd, 19edc37). Unhashable interface key must panic (64874cd). Random start avoids O(n²) iterate-and-delete |
| `delete` during range, `clear` | defined | supported (`__zgo_map_clear`) | |
| Strings | immutable bytes, `range` decodes UTF-8 | fat pointer `{ptr, len}`; `__zgo_utf8_next` | invalid UTF-8 yields U+FFFD width 1 (commit e79dbde). `[]byte("")` is non-nil empty (b13331a). `string(bigConst)` (b13331a) |
| String concatenation | new string | runtime helper; constant folding through single-assignment locals (M6.6) | a sum of n constant strings must be linear, not quadratic (commit e19e091) |
| `append` growth | capacity follows `growslice` and is observable via `cap` | old: `newcap = max(4, 2*cap)` (go_rt.fc:1252) | not Go's rule (no size classes, no 256-element threshold). Go ≥ 1.25 also gives small slices a stack buffer. The new runtime `internal/zrun.Room` mirrors growslice (std/internal/zrun/zrun.go:53). Fuzzers must not print `cap` after append (fuzz_memory.py doc string) |
| Multi-argument `append` | all arguments evaluated first, one grow | evaluate into a stack buffer, grow once (expr.fc:3262); outlined `__zgo_slice_append_n` (commit dde06d8) | zero-size elements: overflow check on length (2d4adad) |
| Slices of arrays / `*[N]T` | nil `*[N]T` panics on index/slice, `len` is constant | nil checks emitted, `len(*nilArrPtr)` constant per spec (commits a045a5c, 2d4adad) | |
| Bounds and nil panics | `runtime.Error` with exact messages | `panicIndexOutOfRangeIdx(idx, len)` etc. in the overlay (std/runtime/runtime.go:156–185); nil check outlined into `__zgo_check_nil` (commit 7e21119) | outlining saved one block per dereference; inline checks exploded block counts past region and audit limits |
| Integer division | panic on /0; `MinInt / -1` = MinInt | recoverable panic; special case (commit 2296e62) | |
| Shifts | negative count panics; signed >> sign-extends; shift count of any integer type | (commits 1ceaa84, 736bd9f, 3c1fe52) | result type of shift by untyped constant (b13331a) |
| Constants | arbitrary precision | integers 512 bits (`gotype/bigint.fc:13`), untyped floats 256 bits (commit f909660); exact representability checks on conversion | min/max, float/string comparisons, `real`/`imag`, `Sizeof` of later types, joined strings > 4096 bytes had silent wrong values before f909660. Shift of a large floating literal (41986ac) |
| Floating point | IEEE; float32 rounding at each op | float32 subnormal round-to-nearest-even (2d0278b), `float64(float32(c))` (IMPLEMENTATION §15.1, `bug470`), decimal parsing of subnormals (`bug321`) | printing uses unchanged `internal/strconv` only; a private printer (`zprint`) was removed (3dd8d08) because it diverged |
| Complex numbers | complex64/128 | lowered to pairs (golower/complex.fc); untyped complex to float conversion (736bd9f) | |
| Generics | type parameters, inference | each instance is checked and lowered separately (monomorphization, gotype/varies.fc:1); reverse inference (1ceaa84); generic methods (Go 1.27, 0ff016e) | `unsafe.Sizeof` of a type-parameter-dependent value is not constant (842580a). `%T` needs `abi.Type.Str` filled (0ff016e) |
| Package initialization | dependency order, then file name order, each variable once | `gotype/init.fc` dependency order; files sorted by name (commit b175236) | before b175236: a file with no declarations split the package and 13 initializers in echo ran twice; directory listings were unsorted. Multi-var `a, b = f()` at package level needs dependency ordering (260f939) |
| Evaluation order | operands left to right; assignment: index and pointer operands first, then assign | parallel assignment fixed in wave 5 (20fd1fb); multi-assign check order (19edc37) | `len`/`cap` with side effects must evaluate (1d975d4); `<-c` inside `len` is side-effecting (5d49ebf) |
| Named results and defer | defer runs after `return expr` assigns results | lower.fc:2605, :2651 | found by the differential fuzzer (92ae1d2) |
| `unsafe` | Pointer rules, `Add`, `Slice`, `String`, `SliceData`, `StringData`, `Offsetof` | supported; dot-import of `unsafe` (5586f8d); bounds on `unsafe.Slice/String` (3c1fe52) | std needs it (`reflect`, `strings.Builder`); MEMORY.md decision: separate High-MIR ops with an `Unsafe` effect, outside the memory guarantees |
| Reflection | full `reflect` | static `abi.Type` tables emitted as `.rodata` (`initABIStatic`), sorted `typelinks`, `Type.Method`, `Value.Method`, `PointerTo`, `MakeFunc` with up to 4 forwarded args, `reflect.call` stub (commits 0292a30, 7190cbb, 2d4adad) | `FuncForPC` via `__zgo_functab` (issue58300). `runtime.Callers`, `Stack`, `CallersFrames` return empty (runtime.go:50–71); tests that read call stacks fail (issue21879) |
| `runtime` API | GC, MemStats, Gosched, Goexit, LockOSThread | overlay: `GC()` no-op, `ReadMemStats` empty, `SetFinalizer` ignored (runtime.go:31–48, :114) | `issue15277.go` expects memory to drop after GC: a known permanent failure without a collector |
| `os/exec` | fork/exec, pipes | runs; `vfork` child got its own memory after a frame-overwrite bug (41986ac) | `Output()` returns empty (OLD_PATH_DEFECTS.md): 9 corpus tests |
| Large locals | any size | `> 4 MiB` locals moved to heap (bug361 note); frame > 2 GiB fails on x86-64 | `[1<<30]byte{}` makes two copies in the frame |
| Deep recursion | goroutine stacks grow | fixed stacks (8 MB main, 16 KiB–1 MiB fibers) | `peano.go`, `splitload_pointer_compare.go` crash (ROADMAP); growable stacks or a recursion bound refusal is a design choice for the rewrite |
| Zero-size objects | addresses may or may not be equal | `zerobase` (d8ba1c9) | `zerosize.go` expects one address; Go does not promise it (ROADMAP) |
| `select` fairness | uniform random among ready cases | source order | see doc 03 |
| `copylocks`, vet-like checks | not compiler errors | lint warnings only (`isNoCopyStruct`, lint.fc) | keep out of the compiler |
| errorcheck (rejecting bad programs) | gc's messages | own messages; a test passes if errors are reported on exactly the `// ERROR` lines (doc 08) | 119 of 489 pass; main gap is assignability rules between types (ROADMAP) |

## Unsupported construct policy (verified)

`SupportedLoweringPair` in golower/state.fc with diagnostics `ZGO-U001..U009`: an AST node kind ×
type kind pair that lowering does not handle is an error, never silent code
(IMPLEMENTATION.md §15.3, test `TestFailClosedLoweringMatrix`). Keep this rule: an unknown
combination is a refusal with the pair named.

## If doing it again on High-MIR

High-MIR property: integer semantics (wrapping, signed division overflow, shift range), float
rounding per width, UTF-8 decoding helper, panics as an effect with a typed value, map as a
library on top of typed memory (not two hard-coded families), interface values as a generic
`{type descriptor, word}` pair with an open dispatch table (no 32-type switch), static data for
type descriptors.

Go front end: everything in the table that is a Go rule: evaluation order, init order, closure
capture analysis, constant arithmetic, method sets, generics instantiation, runtime error
messages. The front end calls `internal/zrun` style helpers written in Go where the rule is
observable (growslice, string compare), so the unchanged std sees Go's behaviour.
