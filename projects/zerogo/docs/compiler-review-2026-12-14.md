> **Анализ** · Измервания за конкретни ревизии от 14 декември.

# Faster ZeroGo and finc, smaller native programs, and an honest heap contract

Engineering review • 14 December 2026 • Linux amd64

**Start with the code that never needs to exist.**
The strongest lead in the Go echo executable is a single 250,729-byte
initialization function. It occupies 23.1% of the debug twin’s text.
Even perfect instruction selection for the connection loop would leave it intact.

The most promising shared compile-time experiment is to count how often finc
walks the complete declaration table while streaming one function at a time.
ZeroGo has a different first experiment. Measure how much work each import
forces before reachability removes most of the candidate functions.

The strict heap failure needs two kinds of work.
Some branches can be proved impossible for these arguments.
Other branches really do require storage whose lifetime or size is unknown.
The compiler should distinguish those cases before choosing a placement.

## Reading guide

- [Scope and history](#scope-and-history) explains which versions changed.
- [Measurements](#measurements) gives a reproducible baseline.
- [Compiler latency](#compiler-latency) separates front-end and shared work.
- [Native size](#native-size) ranks changes by their effect on actual bytes.
- [Execution speed](#execution-speed) sets the conditions for accepting them.
- [The strict heap contract](#the-strict-heap-contract) defines the guarantee.
- [Echo case study](#echo-case-study) works through the program and its libraries.
- [Variants](#variants) adapts the Koru article to both languages.
- [Delivery sequence](#delivery-sequence) gives experiments and exit criteria.
- [Commit ledger](#commit-ledger) indexes the history by repository.

## Scope and history

The review covers the 120 hours ending 14 December at 09:40:59 in Sofia.
The lower bound was 9 December at 09:40:59, UTC+02:00.
I used committer timestamps and commits reachable from each updated main tip.
The interval includes parts of six calendar dates.
Every one of the 21 configured checkouts fast-forwarded or was already current.
This is a review of those checkouts. It does not claim organization-wide coverage
of remote branches, unpublished changes or repositories outside the workspace.

The organization contributes 176 commits across eight active repositories.
The earlier rosenk/zerogo history contributes 19 more records.
I count the histories separately because the organization imported existing work.
Counting commits measures activity and says little about shipped capability.

| Repository | Tip | Commits | Why it matters |
|---|---|---:|---|
| fincore-lang/zerogo | fea0764 | 46 | Go semantics, reachability, allocation policy |
| fincore-lang/fincore | 7e87985 | 44 | Self-hosting compiler and language |
| fincore-lang/fcodegen | 2d8a455 | 38 | Shared optimizer, native code and linkers |
| fincore-lang/fmir | cc710ce | 24 | Representation, validation and evidence |
| fincore-lang/fverify | aa16e30 | 16 | Alias, lifetime and summary analysis |
| fincore-lang/fsolve | 7311208 | 6 | Solver and independent proof checking |
| fincore-lang/tcp-echo | df44a33 | 1 | FinCore network application |
| fincore-lang/vulkan | 59f58f2 | 1 | Batched analysis experiments |
| rosenk/zerogo | 4095809 | 19 | Historical Go implementation |

Audio, avr, edit, flash, kafka, pg, pi, protobuf, rp2040, streams,
tetris and window had no commits in this interval.
Several tips dated 9 December precede the cutoff by a few hours.
Those projects remain useful for regression tests, particularly on small targets.

### December 9 • The workload changed faster than the optimizer

The earlier ZeroGo history moves from a small native compiler through multiple
packages, generics, closures, Go networking, concurrency and device targets.
The useful consequence is a succession of increasingly demanding workloads.
A compiler tuned on Fibonacci will miss the cost of importing net.
A compiler tuned on a local slice will miss a value retained by a blocked fiber.

FinCore added alias analysis, loop optimizations and small-leaf inlining.
Commit 92935b2 immediately supplies an important negative example.
Inlining interferes with hot replacement when a patched callee has disappeared.
Make patchability an explicit code-generation input and a cache dependency.

The separate tcp-echo application moved to connection-specific logging.
Its prebuilt logger is a useful lifetime example.
The remote address is reused across messages for one connection.
Check that moving formatting work earlier preserves the lifetime of those bytes.

Vulkan added batching and analysis benchmarks.
Measure transfer, dispatch, synchronization and device initialization together.
A faster kernel cannot justify a slower clean command-line invocation.
Keep CPU analysis deterministic and available without a graphics driver.

### December 10 • Shared machinery became a real dependency

fMIR acquired a kernel, evaluation, verification and multiple backends.
Commit 0992a6c separates responsibilities into smaller repositories.
That split creates a practical place to share facts between the languages.
It also creates a version matrix that every performance report must pin.

ZeroGo 9389c53 removed the dedicated Go machine backend.
The contemporary handoff records fourteen output matches.
That is valuable historical evidence for the transition.
The current compiler has different standard library inputs and lowering.
Use the old list as a regression suite and regenerate the measurements.

The multi-result propagation fix in f073496 deserves a permanent test.
A result tuple can hide uses outside the obvious scalar operands.
Every consumer of instruction operands needs the same exhaustive traversal.
That includes dead-code elimination, hashing, escape analysis and liveness.

### December 11 and 12 • Captures and constructors

The organization’s ZeroGo history continues beyond the old handoff.
Commit 48f5af4 already removed the intermediate gomir implementation.
Do not schedule another rewrite to eliminate it.
The active path is [golower](https://github.com/fincore-lang/zerogo/tree/16f799fbe0cb00cbada38002704f7b0e47c49db7/golower) into shared fMIR.

On December 11 and 12, the focus shifted to global placement, immutable captures,
all-path joins and leaf constructors. The next day brought the larger transition
from assigning a label to an allocation
to emitting storage with a real owner and a real end of lifetime.
Stage 0 introduced a final representation check.
Stages 1 through 3 added regions, summaries and caller-owned constructors.
The source has separate machinery for singleton placement and structured joins.
Future work should explain why a particular site failed those mechanisms.

### December 13 and 14 • FinCore crossed the self-hosting boundary

The sequence d051ffd, 3720b29, 5f07198, 1a5d8e2 and fa33e61
takes x64 from an optional path through bootstrap to removal of legacy code.
This makes a compiler build a demanding client of the same backend as Go.
A change to generated code can affect the speed of the next compiler stage.

Lexical regions, typed region allocation and ambient effects changed the source
language and the way the compilers allocate their own working memory.
The ZeroGo driver now owns compiler state in a region.
Individual backend state can have a narrower lifetime.
Measure touched pages before concluding that a large type consumes that much RSS.

The scheduler and ABI work changes the cost of an escaping closure.
A goroutine can outlive a call and move between workers.
Thread-local storage alone cannot represent its full lifetime.
Copies into private slots help only when the copied references remain valid.

### December 14 • Marginal work now matters

fMIR cc710ce indexes constants and interned types.
fVerify aa16e30 compacts active pointer instructions during iteration.
fCodegen 2d8a455 adds shorter encodings, reuse of stack slots,
constant folding, per-function rewrites and read-only data deduplication.
FinCore 7e87985 consumes the updated stack.
ZeroGo fea0764 narrows interface targets from reachable boxing sites
and tracks small sets of field and return values.

These improvements interact.
Removing one call edge can avoid lowering a method, solving its pointer facts,
emitting its machine code and retaining an entire family of helpers.
A smaller program can also change the order in which analysis limits are hit.
Keep a record of precision losses so the reason for an improvement is visible.

The last ZeroGo commit advertises large speed and size gains.
I did not rebuild its parent under controlled conditions.
Those percentages are claims in the history and are not baseline measurements.

## Measurements

### Build provenance

I rebuilt finc through the rolling assembly seed and the next two stages.
I used that finc to build ZeroGo after repacking its standard library.
The existing binaries in the workspace predated the pull.
All numbers below use the rebuilt tools.
The build was separate from the timed application commands.

| Input | Value |
|---|---|
| Machine | Intel Core i7-1355U, Linux amd64 |
| finc | 0.64.0 |
| ZeroGo | 0.25.0 |
| Reference Go | 1.27.5 linux/amd64 |
| fMIR | 0.3.8 |
| fSolve | 0.2.3 |
| fVerify | 0.3.11 |
| fCodegen | 0.7.28 |
| Go module | example.com/echo_server |
| Vendored dependency | golang.org/x/sync v0.25.0 |

Both compiler manifests request the same four shared versions.
The Go archive packer reported 1,622 files across 370 packages.
It reported three overlay files and 1,049 files filtered by build tags.
The version banner still reports 68 packages.
Generate the display count from the packer manifest or explain the subset.

The echo input is [main.go](https://github.com/fincore-lang/zerogo/blob/16f799fbe0cb00cbada38002704f7b0e47c49db7/examples/echo_server/main.go).
Its SHA-256 is `22c697f8376f6b15984ef133a5b09eb3632e0e13d962c5520392bb82ae537502`.
The ordinary ZeroGo output had the same digest in all three trials.
That digest is `50c99ab29a9e27c325ad5e67e6b8749c8964d46e0387f42089b7dd60d17822f3`.
It establishes repeatability for this path, host and set of inputs.

### What three builds tell us

I ran fresh compiler processes in sequence with the filesystem cache uncontrolled.
GNU time supplied elapsed seconds and maximum resident memory in KiB.
Output went to the same scratch names on each trial.
Each row reports individual elapsed samples and the largest observed RSS.
The times are descriptive. Three trials cannot establish a release threshold.

| Command workload | Seconds | Peak KiB | File bytes |
|---|---|---:|---:|
| ZeroGo hello | 0.64, 0.64, 0.63 | 96,644 | 10,607 |
| ZeroGo Go echo | 2.11, 2.11, 2.13 | 131,972 | 1,103,216 |
| finc calc | 0.04, 0.03, 0.03 | 12,480 | 39,296 |
| finc tcp-echo | 0.08, 0.08, 0.08 | 14,592 | 76,264 |

ZeroGo echo used verbose output. Hello used ordinary build.
FinCore calc used examples/calc.fc in the fincore repository.
FinCore tcp-echo built the package root of the separate repository.
That program listens on port 8080 and echoes bytes with logging.
The Go example launches clients, frames lines, sorts results and cancels a server.
The table cannot establish a language speed ratio.

The standard Go vendor build produced 3,504,228 bytes.
With linker flags `-s -w` it produced 2,306,311 bytes.
ZeroGo’s ordinary echo is about 47.8% of that stripped reference.
The two toolchains supply different runtimes and diagnostic capabilities.
File size alone cannot establish equal service quality.

### Runtime check

One ordinary ZeroGo execution and one standard Go execution exited successfully.
I compared their entire standard output under a ten-second timeout.
Both reported four completed clients and successful shutdown.
The ordered results were alpha, beta, gamma and delta with the expected prefixes.
The comparison covers one successful interleaving.
It measures neither throughput nor the probability of shutdown races.

### Compiler distribution

The rebuilt finc executable occupies 10,106,128 bytes.
The rebuilt ZeroGo executable occupies 11,576,912 bytes.
The compressed Go source archive alone occupies 7,703,231 bytes.
That is approximately two thirds of the ZeroGo file by simple division.
Confirm the exact linked blob range before attributing every byte.

A smaller compiler download and smaller applications are separate goals.
Compressing embedded source can increase cold import latency.
Splitting the archive can break the standalone deployment contract.
Keep a self-contained distribution as the control for all packaging experiments.

### Reproduction notes

Use the repository tips above and their locked dependencies.
Build finc with the repository’s finc target, then run finc get in ZeroGo.
Run the standard library packer and build the ZeroGo package with that finc.
Confirm both version banners and the archive digest before timing.
Use a fresh output directory so failed builds cannot leave misleading artifacts.

From ZeroGo, the key invocations are the following.

- `zerogo audit examples/echo_server` records the aggregate analysis.
- `zerogo build --no-heap --all-errors --no-color -o OUT examples/echo_server` tests rejection.
- `zerogo build -v -o OUT examples/echo_server` measures ordinary compilation.
- `zerogo build -g -o DEBUG examples/echo_server` supplies attribution.
- `zerogo build --no-heap -o OUT examples/hello.go` isolates string construction.
- `zerogo build --no-heap -o OUT examples/fib.go` supplies a positive control.

Run the reference build from the directory containing the example’s go.mod.
Select vendor mode so dependency resolution is explicit.
Use readelf program headers for mapped sizes and section headers for debug data.
Use nm with symbol sizes on the debug twin, followed by targeted disassembly.
Record failures and timeouts as outcomes, including the process exit code.

## Compiler latency

### Measure the amount of work first

Instrument the boundaries where a decision can remove downstream work.
A timer on the optimizer alone hides time spent constructing dead bodies.
A timer on parsing alone hides repeated import lookup and decompression.
Record exclusive and inclusive time separately for nested phases.

For every invocation, record the following counters alongside wall time.

| Boundary | Counts that explain cost |
|---|---|
| Input discovery | Directories opened, files visited, bytes read |
| Archive | Index probes, scanned entries, bytes decoded, files reused |
| Syntax | Tokens, nodes, error recovery steps, retained source bytes |
| Types | Symbols, lookups, generic instances, method candidates |
| Reachability | Initially rooted functions, additions, requeues, widenings |
| Lowering | Live bodies, blocks, instructions, values, arguments |
| Alias analysis | Active edges, changed words, iterations, unknown calls |
| Summaries | Components, largest component, revisits, scratch peak |
| Placement | Sites considered, refusal reasons, clones, bytes reserved |
| Optimization | Visits and changes per pass, fingerprints, cleared slots |
| Emission | Machine instructions, spill traffic, fixups, helper bytes |
| Linking | Padding, executable bytes, data, symbols, debug bytes |

Capture one record per process and optional detail per package or function.
Keep the ordinary command free of per-instruction formatting.
A counter that takes a lock on every visit will distort the result.
Measure the instrumented build against a disabled control.
Provide an overhead estimate before trusting small differences.

### ZeroGo experiment 1 • Resolve an import once

[PackageFiles](https://github.com/fincore-lang/zerogo/blob/16f799fbe0cb00cbada38002704f7b0e47c49db7/gostd/std.fc) starts at the archive header.
It advances across each encoded path, length pair and compressed payload.
HasPackage calls the same routine with space for one answer.
The loop still walks the remaining entries after that answer.
[The driver](https://github.com/fincore-lang/zerogo/blob/16f799fbe0cb00cbada38002704f7b0e47c49db7/main.fc) then asks for the files of the selected package.
Some lookups also try a vendored path.

For P requested packages and F archived files, repeated scans cost O(PF)
path visits even though only selected files need decompression.
That expression describes work, not the share of the observed 2.11 seconds.
Count path comparisons before estimating the possible speedup.

Build a sorted package directory when packing the archive.
Each directory record names the first file record and the number of files.
Keep offsets relative to the beginning of a versioned archive.
Validate spans, compression lengths and arithmetic before returning views.
Preserve the existing file order inside each package.

One lookup can return both existence and the list of files.
A binary search is a good first implementation with a small footprint.
Compare it with an index constructed once on demand in compiler memory.
The latter preserves the existing distribution format.
A perfect hash is worth considering only if lookup remains measurable.

Test a missing package, a nested package and two paths with a common prefix.
Test a package larger than the caller’s temporary file list.
Report capacity exhaustion explicitly instead of dropping trailing files.
Compare selected file digests, diagnostics and the final application digest.

### ZeroGo experiment 2 • Reuse checked library facts

Hello imports fmt and still took about 640 ms on this host.
Use an import-free program, a fmt program and the echo package as a ladder.
Measure the added cost at each step under a fresh process.
Do not infer the cost of fmt simply by subtracting unrelated applications.

Start with immutable checked package interfaces for the embedded library.
Include exported constants at full precision, methods, named type identity,
generic constraints, initialization effects and a digest of selected sources.
Retain body references for instantiation, inlining and escape summaries.
An exported signature by itself cannot justify dropping a package initializer.

Give every imported type a stable package identity and declaration identity.
Translate those identities into local dense IDs on loading a cache entry.
Never persist an address into a compiler region.
Avoid serializing entire fixed-capacity arrays with unused tails.

For an unmodified embedded archive, precompute the index once during packaging.
Keep large typed bodies in independently decodable groups.
Fetch a group when reachability, generic expansion or verification demands it.
Preserve the ability to diagnose invalid user code in unreachable functions.
The optimization boundary for trusted cached inputs differs from new source.

Cache keys need the compiler semantics version, archive hash, overlays,
target layout, selected build tags, dependency interfaces and intrinsic rules.
The measured archive SHA-256 was
`2efc539c578d329586c9848eade57bc939bb1c8ed72dd76660a5ad89dcda834d`.
A change to the runtime overlay must invalidate any dependent escape facts.

Separate a package’s public interface digest from its implementation digest.
A private edit can leave callers well typed while changing allocation behavior.
Invalidate imported summaries and inlined bodies when their dependencies change.
A stale no-escape summary is a correctness defect even if the build succeeds.

### ZeroGo experiment 3 • Make reachability explain itself

[reach.fc](https://github.com/fincore-lang/zerogo/blob/16f799fbe0cb00cbada38002704f7b0e47c49db7/golower/reach.fc) already collects boxed types and readers
of field and return sets. It can requeue affected symbols.
Record one reason for the first discovery of each live body.
Also retain alternate live predecessors when calculating possible savings.

For the echo build, request a path to goLookupIPCNAMEOrder, readHosts,
LoadLocationFromTZData, the UDP socket constructors and each panic formatter.
The presence of these names suggests where to investigate.
It does not prove that the methods are unreachable.

Distinguish a direct call, interface candidate, function address, initializer,
reflection root, external callback and conservative fallback.
For a fallback, identify the operation that erased the last precise fact.
A report that says only “reachable through net” cannot guide a patch.

The small constant domain in reach.fc stores up to four alternatives.
Test the boundary with four and five possible strings.
A fifth distinct value must widen the fact or use a richer abstraction.
Keeping the first four would silently lose a legitimate execution.

If exact strings become numerous, retain properties with finite height.
An address may be a numeric endpoint even when the port varies.
A nonnegative count may be known even when its exact value changes.
Use lightweight facts only where they remove a consequential call edge.

### finc experiment 1 • Keep streaming costs local

The x64 path in fincore/compiler/cmd/build/build.fc lowers a function,
calls ValidateModule, calls OptimizeModule and emits with StreamCompileFunc.
It then calls EndStreamFunc and reuses body storage.
Lazy helpers and the entry wrapper follow a similar path.

In fmir/ir/validate.fc the validator walks the function table.
It skips declarations with no blocks after reading their records.
In fmir/ir/module.fc the fingerprint also visits function records.
In fcodegen/opt/opt.fc local allocation elimination iterates functions.
The optimizer fingerprints the module on entry and after several changes.

If D declarations persist across B emitted bodies,
one complete declaration scan per body costs B times D record visits.
For 3,000 declarations and 3,000 bodies that means nine million visits
for just one such scan. This is a scaling example, not a measured profile.
The current streaming design already avoids retaining every previous body.

Validate stable declarations, type signatures and target layout once.
Issue a versioned declaration table handle after that check.
Validate each active body against that immutable handle.
Check every call signature, branch, region stack and use within the body.
Run a final reconciliation for unresolved fixups, wrappers and lazy helpers.

Newly discovered declarations must extend or invalidate the handle.
A guessed declaration count is insufficient for this purpose.
Keep the complete validator as a comparison mode during the transition.
Feed both paths malformed references to inactive and newly added functions.
Require agreement on rejection and equivalent location information.

### finc experiment 2 • Stop clearing untouched constant slots

BeginStreamFunc clears all 65,536 constant hash slots when the previous
body populated the constant table. It then resets the constant count.
For many tiny functions, the number of used slots may be very small.
Measure occupied slots and stores performed per emitted function.

Compare three reset strategies.

1. Append each newly occupied bucket to a list and clear only those buckets.
2. Associate an epoch with each bucket and invalidate by incrementing the epoch.
3. Use a short linear table for tiny bodies and switch at a measured threshold.

The list costs a write on insertion and handles sparse use efficiently.
Epochs add a stamp check to every lookup and require safe wraparound.
A tiny table trades hashing overhead for comparisons.
A dense body may favor a bulk reset, so include a dense control workload.

Stress colliding keys, duplicate constants, epoch wrap and empty functions.
Reuse the same arena across alternating huge and tiny bodies.
Check emitted bytes and constant identities after every transition.

### Shared experiment • Preserve evidence without rehashing everything

The current Fingerprint mixes counts, constants, function attributes,
block metadata and selected instruction fields.
A call can reference a range of arguments through an index.
Changing elements behind that index can leave the index unchanged.
The current digest alone is an unsafe key for a persistent compiled artifact.

Define a canonical representation for each reusable body.
Cover operand lists, switch tables, referenced types, constant bytes,
effect contracts, allocation descriptors, target layout and ABI choices.
Distinguish semantic content from remappable source locations.
Use a collision-resistant digest and verify the referenced records on load.

Compute an immutable declaration digest once.
Hash each active body and its actual dependencies separately.
Record a new digest only for a body changed by a pass.
Aggregate body digests in stable symbol order for a module identity.
Version the new evidence format. Preserve old readers during migration.

A linked sequence of fingerprints can detect inconsistencies in records.
It cannot by itself prove a rewrite preserves program behavior.
Keep the witness, the rule preconditions and the checker version together.
Reject a proof cache hit if the semantics of any rule changed.

### Shared experiment • Spend analysis on changed facts

fVerify’s summary engine already works over strongly connected components.
It tracks per-instruction facts independently of the older allocation IDs.
The most recent revision compacts active pointer instructions.
Measure the remaining visits that see no changed input.

Process acyclic components once after their callees stabilize.
For recursive components, queue callers when a consumed fact changes.
A change to a return alias need not wake a caller that discards the result,
unless associated effects or control outcomes also changed.
Track such dependencies explicitly before skipping the caller.

Use sparse sets while only a few allocation identities flow into a value.
Switch to dense words when unions become cheaper that way.
Count conversions and avoid switching back and forth in a hot component.
Keep the solver’s order deterministic for reproducible refusal explanations.

Prototype a fast path for components with no pointer-carrying operations.
A scalar-looking integer produced by a pointer conversion needs special care.
Unknown foreign effects and hidden return buffers also defeat that shortcut.
A conservative summary must survive every resource limit.

### A cache policy that can survive real edits

Start with read-only package inputs and a local persistent cache.
Compare each cache hit against a clean rebuild in a sampled validation job.
Store artifacts atomically and ignore interrupted or inconsistent entries.
Treat a missing entry as a normal build path.
A corrupted entry should produce a controlled miss or an explicit error.

Test a comment-only edit, a private function edit and a public signature edit.
Then change an effect, a generic body, a target option and a linked runtime.
Measure invalidated packages, recompiled bodies and stale-result mismatches.
A fast no-op build is useful only if the one-line semantic edit is correct.

Delay multi-threaded compilation until these serial costs are understood.
Independent bodies can eventually use separate scratch arenas.
Merge machine fragments, literals, diagnostics and proof records deterministically.
Cap total resident memory as well as worker count.
One large analysis component may consume more memory than many small packages.

## Native size

### Start with the executable layout

The ordinary echo executable has 1,103,216 file bytes.
The first executable load starts at file offset 4,096.
Its file extent is 1,099,120 bytes.
The writable load reserves 3,909,776 bytes with zero file payload.
Do not add that reservation to download size.
Do include touched writable pages in memory measurements.

The debug twin occupies 1,295,624 bytes.
Its two load extents match those of the ordinary build.
Its text section contains 1,083,569 bytes.
The 192,408-byte file difference is already absent in normal builds.
Recommending another strip step misses the main opportunity.

### What the symbols reveal

These are selected sizes from the debug twin, in hexadecimal where indicated.
Names are the emitted names, which can repeat across generated functions.

| Symbol | Hex bytes | First question |
|---|---:|---|
| _zg_init | 3d369 | Which initializers can become static data? |
| goLookupIPCNAMEOrder | 2cd8 | Why is resolver dispatch retained? |
| LoadLocationFromTZData | 28dd | Which call first requires zone parsing? |
| dnsReadConfig | 2847 | Can a numeric endpoint bypass this path? |
| loadTzinfoFromZip | 2782 | Does an error formatter pull in local time? |
| parseIPv6 | 2620 | Which address properties survive formatting? |
| exchange | 2077 | Is the name uniquely attributable to DNS? |
| connect | 1e2f | How much is common connection setup? |
| readHosts | 1d22 | Which lookup mode needs the hosts file? |
| NetlinkRIB | 1b70 | Is interface enumeration observable here? |

A symbol’s length is an upper bound on the savings from deleting that body.
Removing a root may free transitive dependencies or leave all of them shared.
Use a simulated removal to recompute the retained set before ranking a change.
Qualify names by package and specialization in the size report.

### First implementation candidate • Static initializers

The symbol after _zg_init starts exactly 250,729 bytes later.
Disassembling that interval shows 39,549 mov instructions,
9,088 adds, 3,079 movabs instructions, 1,516 rep-prefixed operations
and 140 calls under the local disassembler’s mnemonic conventions.
Those are static instruction counts. They do not measure executed cycles.

[lowerInitFunc](https://github.com/fincore-lang/zerogo/blob/16f799fbe0cb00cbada38002704f7b0e47c49db7/golower/lower.fc) emits boxed string descriptors,
global variable initializers in package order and explicit init calls.
The function also fills descriptors discovered while lowering initializers.
Attribute each emitted range to a package, declaration and source expression.
The large symbol does not tell us how much any one category contributes.

Classify initializer fragments by required behavior.

1. All-zero values can use zero-filled storage if no earlier write is observed.
2. Constant scalars can use target-endian initialized bytes.
3. Immutable arrays can reference aligned read-only data.
4. Mutable arrays need separate writable instances even with identical contents.
5. Constant pointer graphs need validated fixups and correct object identity.
6. Effectful expressions remain executable in source-defined order.

The linker needs a portable representation for data plus relocations.
Keep the source language’s initialization policy in its front end.
Let the backend choose loadable segments and relocation encoding.
A writable image can increase file bytes even as it reduces instructions.
Compare executable bytes, data bytes, relocation bytes and startup faults.

For zero-heavy arrays, compare a sparse list of patches with a dense template.
Include the patch loop and decoder in the size calculation.
For repeated structures, compare one bulk copy with direct stores.
A startup loop may save space and add latency on small machines.
Measure first useful response as well as steady-state throughput.

Never precompute a call that might panic, touch the environment,
observe time, register a callback or expose an intermediate address.
An initializer that can fail before main is part of program behavior.
A later unused value gives no permission to suppress those effects.

An illustrative budget helps rank the experiment.
Removing half the existing initialization code would free about 125 KB gross.
A 70 KB replacement image would leave roughly 55 KB net before alignment.
These figures are arithmetic scenarios and carry no performance promise.
Reject a transformation that transfers the same cost into a larger data image.

### Second candidate • Remove families of unused helpers

Model helpers, trampolines, tables, dictionaries and literals as dependencies.
Reachability should start at the actual entry, initialization and exported roots.
Keep every address exposed to an unknown callback or reflective operation.
Allow a closed interface call to retain a smaller target set with evidence.

The backend already emits selected runtime pieces on demand.
Measure the granularity of the demand decision.
If integer printing retains floating formatting, identify the exact dependency.
If a single continuation retains thread creation, distinguish the required ABI.
Remove a helper only after its last relocation and metadata use disappear.

For small applications, the ELF header gap is a visible fixed cost.
Hello’s executable payload begins at offset 4,096 in a 10,607-byte file.
Investigate mapping headers and code in the same read-execute load.
Preserve offset and address congruence, alignment and page permissions.
Validate on supported kernels and loaders before adopting a compact layout.
Do not weaken writable versus executable separation to save a page.

### Third candidate • Budget specialization globally

A single caller-owned region clone can remove an allocator and its helpers.
Twenty equivalent clones can overwhelm that saving.
Fingerprint the demanded behavior of a specialization and share it.
Relevant dimensions include result ownership, layout, effects and target facts.
The source call-site identity alone is rarely a good specialization key.

For each candidate, estimate bytes removed from the caller,
the new body cost, possible helper removal and expected dynamic call count.
Re-evaluate marginal benefit after accepting another candidate.
The first allocator removal often saves little until the last use disappears.

Share generic bodies when operation semantics and representation agree.
Keep distinct comparison, hashing, pointer maps and observable type identity.
A dictionary lookup in a hot loop can cost more than the duplicated code.
Keep specialized hot instances when direct operations have measured value.

Identical machine code may still have observably distinct function addresses.
Restrict identical-code folding to cases where identity is unobservable,
or keep separate address-bearing entries that reach one common body.
Account for debugger names, stack traces and patch points.

## Execution speed

### Protect the generated program at three scales

A small file that faults in fewer pages may start faster.
A compact loop that spills a live pointer on every iteration may run slower.
A network handler that holds a shared lock longer may lose tail latency.
Measure these effects separately so one cannot hide another.

| Scale | Main observation | Additional control |
|---|---|---|
| Startup | Launch to first correct response | Minor faults and initialization time |
| CPU loop | Cycles per useful item | Instructions, branches and spills |
| Network | Goodput and p50/p95/p99 latency | Errors, concurrency and scheduler waits |
| Memory | Resident high-water mark | Reserved bytes, live slots and stack peak |
| Compiler | Clean and edited build latency | Peak RSS and work performed |

Start with a fixed release build and a pinned candidate.
Build both with the same seed and flags.
For self-hosting, also compare compilers built by each candidate.
This separates the speed of generated compiler code from compiler algorithms.

Use paired runs in randomized order on the same core class.
The observed processor has heterogeneous cores.
Record affinity, load, frequency policy and thermal throttling.
Run a baseline against itself to estimate measurement noise.
Choose sample sizes from the observed variance and required precision.

The following are proposed engineering gates.
They are intentionally stricter than a single favorable median.

- Require exact functional results before timing a candidate.
- Reject any reproducible slowdown in a protected workload.
- Use an upper confidence bound for latency and a lower bound for throughput.
- As a starting sensitivity target, resolve 1% for CPU loops and 2% for p99.
- If an interval still admits meaningful harm, collect more data or defer.
- Treat uncertain results as uncertain. Never present them as zero regression.

Publish individual workloads alongside any aggregate.
A faster bootstrap cannot compensate for a slower application.
A faster median cannot compensate for a new cancellation deadlock.
An artifact with changed logging or disabled checks needs separate labeling.

### Improve hot code where evidence says to

Inspect generated code for redundant loads around short calls.
Keep short-lived values in registers inside straight-line regions first.
Extend allocation across blocks only with consistent live-in and live-out sets.
Use call-clobber masks and account for hidden result and closure registers.
Validate narrow integer extensions, flags and floating-point results.

Prefer reducing spills inside measured loops over blanket instruction packing.
A shorter encoding may introduce a dependency or alter branch alignment.
Inspect frontend stalls and branch misses where the host permits counters.
Keep a code-size view that attributes padding to its intended speed benefit.

Move exceptional blocks out of hot fallthrough paths when profiling supports it.
Keep unwind, source mapping and panic recovery correct after movement.
A cold block remains reachable for memory analysis.
Profile frequency is never proof that an allocation cannot occur.

Use profile feedback only with stable source and function identities.
Reserve an independent workload for evaluating specialization.
A profile containing the four sample strings must not teach the compiler
that a public TCP endpoint receives only those four strings.

## The strict heap contract

### Current behavior at the reviewed revision

[loadAndCheck](https://github.com/fincore-lang/zerogo/blob/16f799fbe0cb00cbada38002704f7b0e47c49db7/main.fc) builds fMIR and validates the module.
It runs analysis with strict rejection disabled during placement.
The shared optimizer then gets a chance to eliminate allocations.
[FinalizeAndVerifyFinalIR](https://github.com/fincore-lang/zerogo/blob/16f799fbe0cb00cbada38002704f7b0e47c49db7/golower/analyze.fc) validates again,
runs post-Andersen checks and recomputes the reachable memory audit.

The audit follows direct calls and function addresses from the selected roots.
It includes the module initializer when starting from the entry.
It separately counts OpRegionAlloc and OpAllocLinear.
An ordinary build can retain the latter.
Strict mode reports ZGO-E004 for reachable residual operations.

The current block walker has a conservative fallback.
A switch or more than 512 blocks can cause all blocks to be considered.
This matters when an otherwise dead error arm allocates.
Instrument how many of the 341 operations were included by that fallback.
The count is unknown until the tool reports the reason per block.

The gate also considers incomplete analysis.
Allocation overflow with no converged summary is grounds for rejection.
Failure of both points-to convergence and summary convergence is another.
A converged summary can support a decision beyond the older allocation table.
It does not eliminate each residual allocation by itself.

### What to promise

Preserve the existing flag’s useful meaning.
No reachable operation may require a general-purpose application heap.
Allow storage with an established owner, valid lifetime and release discipline
under the documented region policy.
State whether the runtime can acquire backing memory from the operating system.

Publish three independent properties with the build.

| Property | Evidence required |
|---|---|
| No general heap | Complete effect closure with no general allocator |
| Bounded storage | Peak bound for all live owners and their backing stores |
| No mappings after startup | No reachable late mapping or growth path |

A program can satisfy the first property and fail either of the others.
A fixed free-list allocator serving arbitrary independent lifetimes can still
be a heap even when its backing store is a static byte array.
Calling it a region would weaken the guarantee.

The current zfiber source declares 512 slots and 65,536 bytes per stack.
The corresponding slab request is 32 MiB of virtual address space.
Up to 16 worker stacks at 65,536 bytes imply another 1 MiB request.
The scheduler uses mapping calls for these resources on Linux.
Reserve, commit, touch and peak live occupancy require separate accounting.

### A universal placement decision

Represent each storage request with a stable origin and a requested extent.
Record its alignment, initialization, identity and mutability constraints.
Identify all aliases, possible observers and exceptional exits.
Model whether a suspended continuation can still observe the value.
Find the smallest owner whose lifetime covers every legitimate use.

Try these alternatives in order of increasing lifetime complexity.

1. Eliminate a dead request after preserving observable argument evaluation.
2. Replace individual fields with scalar values if identity is unobservable.
3. Materialize immutable, identity-safe constants in read-only storage.
4. Use a frame slot with a proven stack budget and no escaping aliases.
5. Construct a result directly in storage supplied by the caller.
6. Use a lexical region with a release on every relevant exit.
7. Transfer ownership into a bounded task, channel or request slot.
8. Keep the general heap in ordinary mode when no legal alternative exists.
9. Reject strict compilation with the unresolved obligation and a witness.

The ranking is a search order, not an unconditional cost model.
A large frame object can be less attractive than a caller-owned buffer.
A shared slot may preserve size and harm throughput through contention.
Compare legal placements with target-specific costs after proving safety.

### What a summary must say

For each argument, distinguish reading, writing and retaining the pointee.
Record flows into each result, receiver field, global or callback.
Distinguish a borrow until return from a borrow until completion of a task.
Represent flows through aggregates, interfaces, copies and indirect returns.
Describe storage created by the callee and the owner needed for each result.

For each operation record normal, error, panic and suspension exits.
A release that post-dominates the ordinary return can still miss a panic.
A function that returns an error can publish a partially constructed object.
A task can cancel descendants without waiting for them.

fverify/verify/summary.fc already carries parameter effects and result masks.
The current fast representation has eight parameter and eight result slots.
The file also specifies budgets for edges, indirect hints and scratch words.
Track excess fields with a conservative overflow representation.
A truncated mask must never be treated as an empty one.

Use the existing per-instruction SiteSummaryAt mechanism for precise queries.
Retain allocation-site provenance across cloning and instruction relocation.
Guard each optimization with the facts it actually consumed.
If a fact becomes unknown, invalidate dependent transformations or reject.
An unrelated precise function should not automatically lose its own proof.

### Close the gap between IR and executing code

A final instruction scan is necessary for the current flag.
It cannot see an allocator hidden inside a foreign call or a later helper.
Require effect declarations for backend-introduced runtime fragments.
Include indirect dispatch tables, initializer calls and external entry points.
Reject unknown allocation effects under strict certification.

Reconcile the selected helper graph with final relocations.
Check that a supposedly eliminated allocator has no remaining call path.
A linked but unreachable symbol and a reachable indirect call are different.
Use a runtime allocation counter in tests as an independent cross-check.
A zero count on one run never proves an all-path property.

For each promoted object, preserve proof of alignment, non-overlap,
initialization, lifetime and maximum simultaneously live instances.
For each region, identify entry, reset, destruction and backing source.
For each bounded slot, show the event that authorizes reuse.
Attach the evidence to the exact emitted target and runtime revision.

## Echo case study

### Reproduce the failure before proposing a workaround

The ordinary audit exited zero in 1.94 seconds with 119,300 KiB peak RSS.
The strict build exited one in 1.93 seconds with 119,040 KiB peak RSS.
These are single observations from the freshly rebuilt compiler.
The archived VISION and README numbers describe other revisions or workloads.

| Observation | Value |
|---|---:|
| Input files | 470 |
| Functions reported | 1,272 |
| Functions pruned | 3,636 |
| Blocks | 9,026 |
| Instructions | 115,851 |
| Andersen iterations | 30 |
| Andersen converged | true |
| Allocation overflow | true |
| Summary components | 1,254 |
| Summary sites | 4,364 |
| Summary converged | true |
| Cross-check exact / tighter | 442 / 16 |
| Directly resolved / polymorphic sites | 7 / 90 |
| Joined spawns | 1 |
| Final region operations | 2 |
| Final heap operations | 341 |
| Errors before display grouping | 340 |
| Warnings before display grouping | 5 |
| Displayed error groups / warning groups | 62 / 2 |

The reported placement tiers were 173 stack, 111 region, one linear,
164 reference-counted and eight cyclic.
These counts and the final instructions describe different populations.
A region label is insufficient evidence of an actual region allocation.
The displayed final gate is the right starting point for investigating failure.

FinalizeMemoryAudit increments the operation count before checking hasDiagAt.
Source locations can be shared by multiple instructions.
Later formatting groups repeated diagnostics by file.
These layers explain why the counts need not agree.
The exact pair sharing a location was not identified in this review.

### Where the error volume comes from

The following totals use the first diagnostic and its repeat count per file.
They measure reporting volume, independent of dynamic call frequency.
They do not assign a unique allocation to every line.

| Source group | Reported errors | Likely investigation |
|---|---:|---|
| dns/dnsmessage/message.go | 56 | Path from resolution to wire codec |
| net/dnsclient_unix.go | 28 | Numeric host versus name service |
| net/netip/netip.go | 23 | Address representation and initialization |
| time/zoneinfo_read.go | 20 | Local time and error rendering |
| net/dial.go | 20 | Network and address-family alternatives |
| net/lookup.go | 13 | Service names and protocol selection |
| net/nss.go | 11 | Resolver configuration |
| net/net.go | 10 | Generic errors and address paths |
| net/hosts.go | 9 | Host database lookup |
| context/context.go | 7 | Cancellation state and publication |
| examples/echo_server/main.go | 7 | Captures and task lifetimes |

The first two groups account for 84 of 340 errors, about a quarter.
One sound exclusion of a resolver path could matter more than dozens
of local tweaks to allocation placement in the DNS message encoder.
Multiple independent roots may keep the same encoder alive.
Prove the paths before assigning any savings.

### Experiment A • Start with hello

Strict hello failed at examples/hello.go line 7, column 32.
The diagnostic points to adding an exclamation mark to the local name.
The local starts with the literal ZeroGo and has no subsequent mutation.
Strict Fibonacci succeeded as a separate positive control.

Test constant propagation through a single-assignment local into concatenation.
A pure pair of known immutable byte sequences can become one literal.
Keep exact byte lengths, embedded zeros and invalid UTF-8 bytes intact.
Include empty strings and operands with observable evaluation.
Do not skip evaluation merely because the resulting bytes are known.

Then follow the result through variadic interface boxing and printing.
Determine whether the remaining heap instruction builds the payload,
a string descriptor, a variadic argument array or a shared helper result.
The diagnostic location alone cannot distinguish these possibilities.
Require the report to identify the specific producer before changing it.

A useful second case uses a runtime name with a proven upper bound.
Compare direct formatting into caller storage with constructing a new string.
A writer can retain data under some interfaces.
Require the correct borrow contract for the chosen operation.

### Experiment B • Follow a numeric endpoint across the library

The listener receives the literal network tcp and address 127.0.0.1:0.
The chosen ephemeral port becomes known only at execution time.
The client receives the result of ln.Addr().String().
Treating the whole result as a compile-time literal would be wrong.

Carry facts for address family, numeric host, numeric service,
valid port range, presence of a zone and possible host-name lookup.
Associate them with a particular value and its reaching definitions.
A constructor can return an unknown port and a known family simultaneously.

Derive these facts from typed operations and checked library summaries.
For example, a decimal formatter over a known valid port produces digits.
A successful parse of those digits can establish numeric service selection.
A resolved listener method can expose an address of a known concrete kind.
Prove every step through interface boxing, return values and string assembly.

Keep the resolver when a custom listener can return a hostname.
Keep service lookup when the port can be a symbolic service.
Keep IPv6 handling when the address family is unknown.
Preserve malformed input errors even on a specialized path.
Test with a local address supplied through an interface implemented by a user type.

The universal mechanism is propagation of properties through operations.
The meaning of TCP address syntax belongs to a versioned library contract.
Neither the shared backend nor the solver should recognize the example’s path.
A second application using a different numeric endpoint should benefit unchanged.

### Experiment C • Prove the SetLimit panic arm impossible at this call

The diagnostic at errgroup.go line 148 points to formatted panic text.
The guard tests whether the existing semaphore contains active tokens.
The example constructs a fresh group and calls SetLimit before submitting work.
The returned Group initially supplies a cancel function and a zero semaphore.

Track freshness, zero-valued fields and publication through WithContext.
Show that no intervening alias can mutate the group before this call.
Given a nil channel, its length is zero.
Given the literal eight, the negative-limit branch is also impossible.
The remaining operation constructs a semaphore of capacity eight.

A separate caller can legally reach the guard with active work.
Specialize the call under its facts or retain the general branch elsewhere.
A prior conditional submission must prevent the same conclusion.
A reachable panic with recovery must retain its value and ordering.

This generalizes to a freshly constructed object tested before publication.
It works for buffers, state machines and channels with zero initial occupancy.
The analysis must invalidate freshness after a potentially mutating callback.

### Experiment D • Separate the channel descriptor from its payload

The first strict diagnostic points into [MakeChan](https://github.com/fincore-lang/zerogo/blob/16f799fbe0cb00cbada38002704f7b0e47c49db7/std/internal/zfiber/chan.go).
The constructor creates a descriptor and conditionally creates backing bytes.
An unbuffered channel can need identity and synchronization without a ring.
A buffered channel of zero-sized tokens still needs count and capacity.
Removing its byte payload does not remove its blocking behavior.

The result channel has capacity four and carries strings.
The server error channel has capacity one and carries an interface.
The group semaphore has capacity eight and carries empty tokens.
Each needs a different payload plan under the same channel contract.

Compute backing size with checked multiplication and target alignment.
Construct the descriptor and eligible storage in a stable owner.
Keep its address valid across every wait, select registration and wakeup.
Waiters can retain references beyond a close notification.
Identify the final deregistration before allowing address reuse.

A buffered send copies the representation of a string.
It does not necessarily copy the bytes addressed by the string.
A client stack can disappear before main drains the channel.
Move the bytes to a longer-lived result owner or copy them into that owner.
Keep descriptor lifetime and referent lifetime separate in the summary.

### Experiment E • Prove how much work can overlap

The server accepts a connection before calling Group.Go.
The vendored implementation acquires a semaphore token inside Go.
With eight handlers active, another connection may already have been accepted.
The submitting goroutine can block while retaining that ninth connection.

A budget for eight live handler payloads is therefore incomplete.
Account separately for the pending accepted connection and its captured state.
The listener, clients, watcher, server and scheduler also consume resources.
Kernel backlog entries are outside the application storage count.

Token release and actual goroutine retirement are separate events.
Inspect the defer sequence before equating a free token with a reusable stack.
A goroutine can still execute epilogue code after releasing capacity.
For slot reuse, require the event that ends all accesses to that slot.

An alternative design obtains a permit before accepting a connection.
It changes admission, backlog behavior and shutdown scheduling.
Treat that as an explicit application or runtime policy choice.
The compiler cannot silently reorder these potentially blocking events.

### Experiment F • Handle the early return correctly

The server starts a watcher outside the errgroup.
That watcher waits for cancellation and closes the listener.
On a canceled accept failure, runServer calls g.Wait.
On another accept failure, the default arm returns the error directly.
The latter path can leave group work and the watcher outstanding.

A stack-owned group in runServer would need a proof covering both exits.
The current source offers no unconditional wait on the second path.
Moving work into an enclosing owner is possible if that owner outlives it.
Otherwise the rejected placement is appropriate.

Calling cancel requests completion.
It does not establish that the waiting task has run its cleanup.
Receiving srvErr establishes delivery of the result from runServer.
It does not independently join the watcher or all descendants.

Closing the listener unblocks an accepting operation.
It need not unblock a connection already waiting in ReadString.
The context check occurs before the read.
A silent peer can therefore challenge shutdown liveness.
Exercise that case under a timeout independently of the memory proof.

An explicit structured variant could close active connections on cancellation,
join the watcher and await every admitted handler on every return.
That changes observable cancellation behavior.
Document it as a new service contract if the application adopts it.
Do not insert extra waits in arbitrary Go code to make escape analysis succeed.

### Experiment G • Bound the result count without bounding every string

The client loop iterates four inputs.
Each normal client path sends one result before deferred Done.
Main waits, closes the result channel and only then drains it.
The existing capacity permits four sends without an early consumer.

Infer an upper bound of four entries for the collected lines slice.
Retain the distinction between nil, zero length and nonzero capacity
where a program can observe them.
Before reserving a fixed backing array, prove that capacity and alias changes
cannot alter an observable append, comparison or later slice operation.

The four string lengths are a separate question.
An error result includes text supplied by an error implementation.
The server reads bytes from a socket open to other local processes.
A constant number of results does not bound the number of bytes per result.

Sorting permutes descriptors and keeps the underlying bytes live.
Resetting client scratch after send is unsafe when those bytes remain borrowed.
A result owner in main can live through printing and then release all storage.
That avoids requiring independent reference counts for each successful result.

### Experiment H • Respect the semantics of ReadString

The server reads until a newline or an error.
A client may send a line longer than the reader’s internal buffer.
That buffer size does not define the protocol’s maximum record length.
A strict compiler cannot invent a 4 KiB limit or silently truncate the line.

The source processes nonempty data even when the read also returns an error.
It strips trailing carriage returns and newlines, then adds a prefix and newline.
It writes a reply before treating EOF as a successful close.
Tests must include a final unterminated record and an error with partial data.

A growable region can support a variable-length record under a no-general-heap
policy when every fragment dies at a proven reset point.
It does not supply a fixed upper bound on storage.
The x64 runtime’s first fiber region allocation can map a private chunk.
That behavior matters under a no-late-mapping policy.

Streaming fragments immediately changes the time at which the peer sees bytes.
A trailing run of carriage returns needs special handling across fragments.
A read failure or blocked write can change observable progress.
Even a byte-equivalent final response may violate the original I/O contract.

Offer an explicitly bounded protocol variant when fixed storage is required.
Specify maximum record bytes, delimiter treatment and oversized-input behavior.
Choose whether to drain, reject or close, and define the returned error.
Only a caller accepting that policy can use the stronger bounded variant.

### Experiment I • Keep errors and slow paths honest

A diagnostic in sync.Pool concerns an array of per-worker state.
A diagnostic in internal/poll constructs an unsupported-file error.
Others point to socket descriptors, address errors and time-zone data.
Some are behind impossible conditions. Others represent real failures.

For a constant immutable error, check pointer identity before sharing storage.
Two freshly created errors with equal text may compare differently.
A package-level sentinel can often retain its original static identity.
A per-call wrapper carrying an address needs storage for its own lifetime.

A caller-provided error destination can avoid allocation in a leaf.
An error retained by errgroup or sent through a channel needs a longer owner.
Keep wrapping, unwrapping, comparison and formatting behavior intact.
Exercise an unsuccessful dial and a failed accept alongside successful clients.

### The expected outcome

The first milestone is a smaller, explained residual set.
The second is a strict pass for independently provable subprograms.
The third is a complete strict proof for the unmodified example if attainable.
A fixed-memory guarantee for arbitrary peers is a different deliverable.

Do not promise a strict pass by a particular date or by deleting diagnostics.
A remaining genuine lifetime violation should identify the exact escape.
A missing proof should name the fact the compiler could not establish.
An explicit service policy can then resolve a real requirement conflict.

## Variants

### What to borrow from Koru

Koru’s [Variant Seam: One Contract, Many Representations](https://www.korulang.org/blog/variant-seam)
describes implementation bodies selected against one declared interface.
The compiler derives wrapper details from the declaration.
The article also uses prose to describe unfinished behavior.
Its worked differential example compares program output against a golden file.
The broader automatic sweep across implementations is presented as future work.

The useful design principle here is to establish the observable contract once.
A compiler can then compare several implementations of it.
The compiler must still prove that each candidate meets the contract.
Matching symbol names and types discharges only part of the obligation.

### Keep the first version internal

Do not start by changing the Go grammar or introducing an LLVM dependency.
Use internal, versioned implementation alternatives for existing operations.
Let FinCore expose an explicit selection mechanism later if the experiment works.
A standard Go package should continue to build under the reference toolchain.

Define each contract with the following information.

| Field | Purpose |
|---|---|
| Identity and revision | Stable selection, audit and cache invalidation |
| Typed inputs and outputs | Layout, calling convention and return ownership |
| Preconditions | Facts required at the point of selection |
| Observable outcomes | Results, errors, panic values, termination and order |
| Effects | Memory writes, I/O, synchronization and suspension |
| Aliasing | Permitted overlap and retention of references |
| Resource behavior | Allocation classes, bounds and backing storage |
| Target requirements | ISA, alignment, runtime facilities and ABI |
| Evidence | Reference tests, proof obligations and known gaps |
| Costs | Measured latency, code bytes, scratch space and confidence |

Generate wrappers from that description where a wrapper is necessary.
Check offsets, alignment, return buffers, hidden environments and error channels.
Reject an unsupported signature with the field that could not be represented.
Never silently discard a result branch to fit a simpler ABI.

### Selection order

First eliminate candidates incompatible with the language’s observable behavior.
Then filter by target, available runtime and proved preconditions.
Apply the requested resource contract next.
Only then compare speed, code size and compile cost.

Prefer a single static choice when the required facts hold at compile time.
Avoid generating a runtime dispatch table for every operation.
A guarded fast path may be useful for ordinary builds.
Its fallback remains reachable for a strict proof unless ruled out statically.
A heap-using fallback under an input-dependent guard cannot certify no heap.

Allow a diagnostic mode to pin one candidate for comparison.
A pin cannot override safety, target support or the allocation contract.
Report why a candidate was rejected and which evidence was missing.
An unknown variant name should fail at selection, before machine emission.

### Pilot 1 • Concatenation

The reference accepts two immutable byte sequences and returns their ordered bytes.
The result must remain valid while a legal observer can use it.
A static candidate applies to immutable compile-time values.
A destination candidate requires sufficient capacity and an owner covering uses.
A region candidate requires a suitable lifetime and legal backing policy.
A general allocating candidate remains available for ordinary Go.

Test empty values, embedded zeros, long strings and a retained interface value.
Inject a candidate that aliases a scratch buffer reused by the next call.
The differential test must detect the first result changing after the second.
This pilot directly exercises hello and the reply construction in echo.

### Pilot 2 • Channel creation

Use one logical contract for capacity, element layout, synchronization,
closed-channel behavior, blocking and select participation.
Compare generic creation, owner-provided ring storage and a zero-payload token path.
The last path still tracks occupancy and wakeups.

Validate a waiting sender during close and a receiver registered in select.
Exercise a buffered pointer whose producer returns before consumption.
A test that only counts integers would miss the critical lifetime boundary.
Keep scheduler interleavings controllable for repeatable failures.

### Pilot 3 • Constant initialization

Use an executable reference initializer and a candidate static image.
Compare memory after initialization through typed reads and identity tests.
Also compare the sequence of observable initialization effects.
An image with the right final bytes can still have skipped an earlier panic.

Run the same tests through both front ends and the shared linker.
The generic contract concerns data, fixups, visibility and ordering.
Go package initialization and FinCore effect semantics remain distinct inputs.
This is the best first cross-language demonstration of the design.

### Evidence that deserves confidence

The local x64 translation validator reports 1,318 of 1,318 for echo.
Inspect fcodegen/backend/x64/tv.fc before interpreting the number.
The code constructs four-bit variables for ADD, SUB, XOR and AND.
Both sides call the same corresponding bit-vector builder.
It then counts matching IR operations against those schema results.

This check cannot establish that the emitted machine instructions implement
the correct width, register choice, flags, memory addressing or calling convention.
A wrong operand in the actual encoder could leave the count unchanged.
Keep the existing solver check, label its scope and add an independent observer.

Start by decoding selected emitted sequences into a small independent model.
Compare the model with the source operation at the actual width.
Include live flags, clobbers, extension rules and memory effects.
Require a deliberate wrong-register or wrong-width mutation to fail.
Report checked, unsupported, timed-out and failed cases separately.

For pure operations, compare a reference evaluation with each legal variant.
For effectful programs, compare traces at the relevant observation boundary.
Permit different legal schedules while checking required ordering relations.
Require exact bytes where the protocol specifies bytes.
Compare error types and identities when those are observable.

A prose-only description can record an unresolved contract.
Give it an owner, a missing test and a condition for completion.
Exclude it from executable selection and from proof counts.
Retire duplicate prose when executable specifications cover its obligations.

## Delivery sequence

### First change set • Measure without changing decisions

Add phase counters, retained-root explanations and per-site refusal reasons.
Emit one allocation record per final instruction with a stable source origin.
Record the owner considered, rejected placements and first unknown effect.
Include both a machine-readable record and a short human summary.

The first acceptance test is reconciliation of this exact echo build.
Every one of 341 operations should map to an origin or explicit synthetic helper.
Every rendered error should identify its contributing operations.
The seven main-file errors should be individually navigable.
Adding instrumentation should preserve executable bytes.

### Second change set • Remove repeated compiler work

Index the embedded archive and count eliminated path visits.
Try sparse constant resets independently on the finc streaming path.
Measure a declaration-only validation pass plus active-body validation.
Land each improvement separately so its effect remains attributable.

Use tiny programs, the two echo workloads and a compiler self-build.
Include a large function and many tiny functions with the same instruction total.
The latter pair distinguishes per-function overhead from instruction cost.
Require stable bootstrap output across the final two stages.

### Third change set • Make initialization cheaper

Produce the package-by-package breakdown of _zg_init.
Select the largest pure group with straightforward relocation requirements.
Compare a static image, compact template and existing executable initializer.
Publish net file savings, time to first useful work and touched pages.
Extend to mutable and pointer-containing aggregates only after identity tests.

### Fourth change set • Prove the smallest heap cases

Start with strict hello and preserve strict Fibonacci.
Add the fresh-group SetLimit case and its active-group counterexample.
Then prove numeric endpoint properties through listen and dial.
Measure changes to DNS roots, code bytes and strict diagnostics separately.
A drop in diagnostic groups alone is insufficient evidence.

### Fifth change set • Storage ownership across tasks

Define channel payload ownership and borrowed-reference lifetime first.
Then extend constructor specialization to stable task and result destinations.
Check every exit of runServer and each point of semaphore transfer.
Exercise long-lived silent peers and canceled waiters.
Keep the ordinary implementation available for unconstrained callers.

### Regression matrix

These existing files are useful starting points for future validation.
I inspected selected sources and did not execute the full test suite.

| Existing input | Property to protect |
|---|---|
| [region reuse](https://github.com/fincore-lang/zerogo/blob/16f799fbe0cb00cbada38002704f7b0e47c49db7/testdata/region_reuse_stage0.go) | Reclaim independent iterations |
| [retained aliases](https://github.com/fincore-lang/zerogo/blob/16f799fbe0cb00cbada38002704f7b0e47c49db7/testdata/region_reuse_negative.go) | Preserve first and previous buffers |
| [early exits](https://github.com/fincore-lang/zerogo/blob/16f799fbe0cb00cbada38002704f7b0e47c49db7/testdata/region_early_exits.go) | Restore region state across exits |
| [constructor chain](https://github.com/fincore-lang/zerogo/blob/16f799fbe0cb00cbada38002704f7b0e47c49db7/testdata/stage3_ctor_bufio.go) | Support user and library constructors |
| [constructor escape](https://github.com/fincore-lang/zerogo/blob/16f799fbe0cb00cbada38002704f7b0e47c49db7/testdata/stage3_ctor_negative.go) | Reject unsafe caller storage |
| [interface call](https://github.com/fincore-lang/zerogo/blob/16f799fbe0cb00cbada38002704f7b0e47c49db7/testdata/stage3_iface_writestring.go) | Use precise method effects |
| [interface escape](https://github.com/fincore-lang/zerogo/blob/16f799fbe0cb00cbada38002704f7b0e47c49db7/testdata/stage3_iface_negative.go) | Keep retaining implementations safe |
| [panic and recovery](https://github.com/fincore-lang/zerogo/blob/16f799fbe0cb00cbada38002704f7b0e47c49db7/testdata/stage3_panic_recover_negative.go) | Preserve observable panic paths |
| [unknown argument count](https://github.com/fincore-lang/zerogo/blob/16f799fbe0cb00cbada38002704f7b0e47c49db7/testdata/stage3_reach_negative.go) | Keep rare reachable branches |
| [channel escape](https://github.com/fincore-lang/zerogo/blob/16f799fbe0cb00cbada38002704f7b0e47c49db7/testdata/stage4_chan_lifetime_negative.go) | Separate send, cancellation and join |
| [parallel fibers](https://github.com/fincore-lang/zerogo/blob/16f799fbe0cb00cbada38002704f7b0e47c49db7/testdata/stage4_mn_parallel.go) | Exercise worker migration and synchronization |
| [ABI behavior](https://github.com/fincore-lang/zerogo/blob/16f799fbe0cb00cbada38002704f7b0e47c49db7/testdata/stage5_abi_semantics.go) | Preserve cross-boundary representation |

Add runtime tests for zero-length records, CRLF split across buffers,
multiple records per write, a record larger than the reader buffer,
EOF after partial data, a reset during reply and a failed listener.
Add nine or more overlapping connections to test pending admission.
Test a peer that connects but never sends a delimiter.
Run with one worker and multiple workers.
Record hangs independently from wrong output and memory failures.

For FinCore, include the compiler bootstrap, calc and the tcp-echo live test.
For the shared backend, include cold-start and steady-state CPU benchmarks.
For devices, measure flash and worst-case RAM separately.
A valid host executable is insufficient evidence for AVR or RP2040.
For Windows, retain stack probing and native PE execution checks.
A successful cross-link alone cannot validate worker startup or unwind behavior.

### Release decision

Ship front-end and streaming changes when the same program is generated faster.
Ship size changes after net file savings and protected runtime results agree.
Ship strict-mode improvements when formerly unknown obligations have evidence
and negative examples still fail for the right reason.
Explain a remaining failure in terms the application author can act on.

The highest-value first demonstration is small enough to audit end to end.
Make strict hello pass through a general string-storage rule.
Show exactly why the rule is insufficient for an arbitrary socket record.
That distinction is the foundation for a credible compiler guarantee.

## Commit ledger

The following index lists all commits in the review window by repository.
Dates use Sofia time and the committer timestamp.
Subjects are historical labels from Git, including performance claims.
The measurements above are the independently checked results.
Each section links to the repository at the reviewed revision.


### [fincore-lang/zerogo](https://github.com/fincore-lang/zerogo/tree/fea0764c22099620cd27a388625298f94c74d6ff)

```text
2026-12-10 0949a63 feat: initialize zerogo under fincore-lang organization
2026-12-10 6b3351d feat(fmir): integrate github.com/fincore-lang/fmir v0.1.0 for JSON evidence audit, Windows PE32+ target, and 5-backend verification
2026-12-10 faf8702 refactor: wire zerogo to modular 4-repo stack (fmir v0.2.0, fsolve v0.1.0, fverify v0.1.0, fcodegen v0.1.0)
2026-12-10 4232d08 feat(targets): unlock linux-arm64, linux-riscv64, and proof-gated WebGPU WGSL in zerogo via fcodegen v0.2.0
2026-12-10 eae837a verify: upgrade to fsolve v0.2.1 + fverify v0.2.0 + fcodegen v0.3.0, add zerogo verify CLI & shared CHC lattice
2026-12-10 390c004 codegen: upgrade to fcodegen v0.4.0, emit DWARF4 OpLoc/FatPtr/ZeroInit/Syscall in fMIR bridge & --target=linux-amd64-fmir
2026-12-10 1a927b4 deps: align with fmir v0.2.1 + fsolve v0.2.2 + fverify v0.2.1 + fcodegen v0.4.2
2026-12-10 afa235e codegen: upgrade to fcodegen v0.5.0 & wire OpEffect continuations + Perceus RC slab runtime
2026-12-10 7f7a63f codegen: wire Go maps & fmt.Println/Print through fmir v0.2.2 + fcodegen v0.6.0
2026-12-10 c7df7de ci: run finc get before make build & verify fMIR CLI
2026-12-10 7e7e0bc release: add automated Linux ELF64 & Windows PE32+ GitHub Release workflow
2026-12-10 2431ce4 goast/gopool: use token-bounded Layer-2 Total parser loops, parenthesized types & 512K AST / 16MiB src BSS arenas
2026-12-10 937e389 goast/golex: add parser progress guards (no duplicate error loops), explicit AST overflow diag & 2M node BSS arena
2026-12-10 effe7b2 diag: Rust-style ANSI snippet diagnostics, error codes, Levenshtein hints, dedup & cap
2026-12-10 adda860 gotype/loader: O(1) hash scope/exports, order-independent consts, full dir/file loader, actual import PkgName & std/syscall POSIX types
2026-12-10 9ed0258 gostd: embed full upstream Go 1.27.5 stdlib (347 pkgs, LZ4) + minimal overlay pinned in go_stdlib.json
2026-12-10 61021e7 chore: untrack __pycache__ and ignore *.pyc
2026-12-10 9389c53 feat: switch all 8 targets to universal fmir+fcodegen, delete gocodegen, 14/14 Go 1.27.5 parity + handoff doc
2026-12-10 48f5af4 feat(v0.15.0): eliminate gomir completely — direct goast+gotype -> golower -> fmir -> fverify -> fcodegen
2026-12-10 1b72afe fix(cli,lint,audit): accurate ZGO-W003 user-global tracking, consistent audit/lint tiers, FormatType, -g ELF stripping, and --help
2026-12-11 b7c640c Universal zero-heap optimizations: static const-string boxing, dead-global pruning, .bss init promo, value-embedded net addrs, and structured-concurrency join proofs
2026-12-12 8defc2e Refine return and capture escape analysis, require all-path joins and copy small spawn environments into fiber slots
2026-12-12 f5079c2 Copy immutable Go captures and carry single pointers directly in closures
2026-12-12 69d6218 Specialize leaf constructors and statically place provably one-shot returns
2026-12-12 16e1736 Resolve block-local Go type declarations in lexical scope
2026-12-13 1e63516 Stage 0: trustworthy final-IR --no-heap gate, unified memory audit, uncapped args/env, and upstream Go 1.27.5 stdlib
2026-12-13 bab24d1 Stage 1: real physical region lowering, callee region specialization, and receiver parameter escape soundness
2026-12-13 3821eba Stage 2: compositional bottom-up SCC summaries and context-sensitive region specialization
2026-12-13 d6dac6e Stage 3: multi-level caller-owned constructors, non-capturing interface regions, static init/sync.Once placement, cold panic & reachability narrowing
2026-12-13 cd3e98f ci: fix YAML indentation in Test B python3 snippet
2026-12-13 a1dc5cb fix(analyze): sound FnRecover/unknown type-assert narrowing + O(1) LookupMethod/IndirectHints (bump fverify v0.3.5, fcodegen v0.7.3)
2026-12-13 411c2bf Stage 4: M:N parallel zfiber scheduler, thread-safe channels, per-fiber panic/region, bridge-free FinCore fiber contract, and sound cross-task lifetime analysis
2026-12-13 0f52f41 Stage 5: 512-bit untyped constants, struct tags, transfer summaries, corpus & FinCore parity (v0.21.0)
2026-12-13 3569eb4 Windows x64 PE32+: fcodegen v0.7.4 full runtime + live windows-latest CI verification (v0.22.0)
2026-12-13 4e5e826 ci(windows): pass explicit *.go files to go run for multi-file directory without go.mod
2026-12-13 f1fa7bb Windows x64 PE32+: bump fcodegen v0.7.5 with Win64 __chkstk guard-page probing (v0.22.1)
2026-12-13 140dea6 ci(windows): test native zerogo.exe on both hello.go and --no-heap region_reuse_stage0.go
2026-12-13 3f71ab8 refactor(v2): eliminate all Globals from zerogo main via region.Alloc[Compiler] + on-demand backend regions
2026-12-13 2290c1d chore(release): v0.23.0 — zero-globals ZeroGo on FinCore V2 lexical regions + verified Windows PE32+ CI
2026-12-13 35c12ec docs(plan): add Phase 6 killer app roadmap (fincore-lang/zero-llm + uefi-amd64 target)
2026-12-14 797aaef chore: migrate zerogo to FinCore v2.0 (ambient Syscall main, clean casts) and update fmir/fsolve/fverify/fcodegen
2026-12-14 3dc7da6 feat(verify,audit): integrate composable HoTT Id[IR] proof paths (v0.23.2)
2026-12-14 2b53921 feat(golower,ci): universal heap-elision passes, SummaryState regions, and self-contained fiber CI (v0.23.3)
2026-12-14 ca2e937 fix(golower): mark all loop blocks in newBlock and verify CFG acyclicity in promoteSummaryStackAllocs (v0.23.4)
2026-12-14 e3495a2 feat(golower): Pass 2 universal reachability, defer regions, cold panic elision, and unbounded summary --no-heap gate (v0.24.0)
2026-12-14 fea0764 v0.25.0: universal Pass 3 boxing-site RTA, FieldSet/RetSet pruning, 6-30x faster compile, -55% ELF size
```

### [fincore-lang/fincore](https://github.com/fincore-lang/fincore/tree/7e87985d6842f2abe68d93646cfbf59c947a0f89)

```text
2026-12-09 a45a2e3 v0.51.0: GPU Datalog compute shaders, Andersen MIR alias/escape/LICM, interproc ReadOnly Mod/Ref, small-leaf MIR inliner, x86-64 & AVR linear-scan regalloc
2026-12-09 92935b2 fix(v0.51.1): disable MIR small-leaf inlining in --hot-reload/--hot-patch modes
2026-12-09 59db3dd v0.52.0: Flix lattice BCE + Wave3 refinements bridge, ISLE x86-64 rewriter + Alive2 verifier, bounded e-graph, demangled DWARF, Zerolog++ std/log, formatTo fast-path, MIR NRVO & CallerOwnedParams
2026-12-09 72c3dc8 fix(v0.52.1): resolve stdlib DWARF source dirs, real DW_AT_comp_dir, and prologue .loc for GDB TUI (Ctrl-x a)
2026-12-09 a3f1349 fix(v0.52.2): disambiguate arr[*idx] deref from pointer type arg, support nested && in Layer-2 Total loops, add std/os.Cap.Chmod
2026-12-09 44d7153 syntax: replace 512-stmt stack buffer in parseBlockStmts with 16384 BSS BlockScratch (no silent truncation)
2026-12-10 55a1b66 phase6: integrate fmir+fsolve+fverify+fcodegen into fincore compiler (fmir_bridge, finc verify, 32K str pool, 3-stage bootstrap verified)
2026-12-10 385863e verify: upgrade to fcodegen v0.5.0, lower Perform/Resume & add --emit-x64/arm64/riscv64/pe64/wgsl
2026-12-10 359ece6 build: add first-class --target=linux_arm64 & --target=linux_riscv64 via fmir+fverify+fcodegen v0.6.0
2026-12-10 904ebfc codegen/x64: raise XMaxRodata to 32 MiB to match sema.MaxEmbedBytes
2026-12-10 8ecf230 docs: add DESIGN_V2.md FinCore v2.0 ideal universal fMIR showcase roadmap
2026-12-13 04e1d95 runtime/linux_amd64: export stable SysV C-ABI fiber yield callback (_fc_rt_fiber_yield_sysv)
2026-12-13 b74fd09 runtime/windows_amd64: call _fc_entry from _start so main() capability params are initialized
2026-12-13 e8f7710 docs(DESIGN_V2): add E7 effect-oriented main (user default handlers, Exit effect, FsRead/FsWrite)
2026-12-13 f4da2d9 sema(V2-E1): monotonic struct-field & unsigned shift/div-shrink loop termination inference + DESIGN_V2 migration plan
2026-12-13 1d03e73 feat(v2-e2): lossless primitive integer widening & string/slice u32 index BCE
2026-12-13 bf0a872 feat(v2-e7): add first-class Exit OS effect (Linux, Windows, Wasm32)
2026-12-13 568e256 feat(v2-e7): add package-scoped 'default handler' for user/library effects
2026-12-13 805cb1a feat(v2-e3): lexical 'region r { ... }' blocks end-to-end (sema, MIR, fMIR, x64 Linux/Windows)
2026-12-13 b6ae5d3 chore(seed): promote verified v0.53.0 rolling seed with V2-E1/E2/E3/E7 support
2026-12-13 4cb14e5 feat(v2-e3): typed Region.Alloc[T]/Slice[T], 16B slab alignment, x64_from_mir V2-E2 cleanup
2026-12-13 6bc883d fix(mir): track RegionAlloc.B liveness/hash/verify; feat(v2-c): region-scoped DynVec[T], DynU64Map[V], DynStrMap[V]
2026-12-13 1bdab22 chore(v2): dogfood V2-E2 indexing in mir/codegen/sema and promote rolling seed with Region.Alloc/Slice
2026-12-13 9190ac5 chore(mir): eliminate W3015 large-stack warnings in mir_prop_test via region.Alloc + copyFunc
2026-12-13 9f10642 refactor(v2): eliminate all Globals from finc compiler (store, main, build, run, test, studio) via lexical regions
2026-12-13 9472da7 docs(v2): add Phase V2-E pragmatic 0/1-truncated HoTT roadmap & update shipped V2 status
2026-12-13 aaa0418 chore(release): v0.53.0 — FinCore V2 Wave 1 (monotonic loops, lossless widening, lexical regions, DynVec/DynMaps, Exit & default handlers, zero-globals finc)
2026-12-13 16b38d7 feat(v2-e): first-class HoTT Quotient Types (type Q = T / rel|canon) + pure std/hott (Prop, Path, Equiv)
2026-12-13 32ef307 feat(v2-e3): zero-heap ${expr} string interpolation in r.Fmt/formatTo + dynamic baseCap + zero-llm roadmap
2026-12-13 33ea9d5 feat(v2-e): HoTT univalent isoCast[T] zero-cost transport + automated BMC quotient law proofs in finc verify
2026-12-13 dcb0e4a chore(release): bump FinCore to v0.54.0 and promote rolling seed (HoTT quotients + isoCast + BMC proofs + ${expr} interpolation)
2026-12-13 d051ffd feat(v2-a): add finc build --fmir (fMIR + fcodegen/x64 Linux ELF64 & Win64 PE32+) with tree-shaking, generics, comptime, rtfmt (26/27 pass suite)
2026-12-13 3720b29 feat(v2-a): 3-stage bit-for-bit self-hosting on fMIR + fcodegen/x64 (v0.55.0)
2026-12-14 5f07198 feat(v2-a): make universal fMIR + fcodegen the default x86-64/Win64 backend (v0.56.0)
2026-12-14 1a5d8e2 feat(v2-a): complete 100% x86-64/Win64 cutover to fMIR + fcodegen (DWARF -g, dynamic C FFI, live hot-reload, zero-runtime-asm seed) (v0.57.0)
2026-12-14 fa33e61 refactor(v2-a): delete all 23K lines of legacy x64 codegen, linkers, X64State, and Windows asm runtime (v0.58.0)
2026-12-14 cc4fa27 feat(v2-c): first-class ?T optionals (some/none/??), sizeOf[T], generic Drop(), and Perceus FBIP OwnedVec/OwnedU64Map/OwnedStrMap (v0.59.0)
2026-12-14 14b26ee chore: FinCore v2.0 compiler syntax cleanup, zero-copy external blobs, and v0.60.0 seed
2026-12-14 dd37df2 feat(v2d): function contracts (requires/ensures -> fMIR OpAssume/OpAssert), linear typestate protocols, gpu func kernels, and v0.61.0 seed
2026-12-14 c8a3072 feat(verify,mir): complete Phase V2-E composable Id[IR] proof paths and wire FS.ListDir (v0.62.0)
2026-12-14 32558ae feat(mir,codegen): wire _fc_rt_fiber_yield_sysv_ptr and upgrade fverify v0.3.8 + fcodegen v0.7.25 (v0.63.0)
2026-12-14 69a0553 chore: upgrade fverify v0.3.9 + fcodegen v0.7.26 and update rolling seed (v0.63.1)
2026-12-14 ff960d4 fix(mir/win64): guard NULL envp in Env.GetEnv + upgrade fverify v0.3.10 & fcodegen v0.7.27 (v0.63.2)
2026-12-14 7e87985 v0.64.0: upgrade fmir v0.3.8, fverify v0.3.11, fcodegen v0.7.28 (compact x64 codegen + faster compile)
```

### [fincore-lang/fmir](https://github.com/fincore-lang/fmir/tree/cc710ced10004208c52d2f77befa9154dd142acf)

```text
2026-12-10 0f28af6 docs: initialize fMIR universal proof-carrying zero-GC MIR plan and spec
2026-12-10 cf20976 feat(ir): implement fMIR core IR, types, proofs, dialects, validator, print, binary codec, and semantic diff
2026-12-10 61952c8 feat(eval,verify,opt): implement EvalVM oracle, Andersen 5-tier, CHC+gamma-crown VRange, RustHorn linear, TLA+ temporal, GPU gate, audit JSON, and E-Graph opt
2026-12-10 80e8d43 feat(backend,cli): implement zero-toolchain x64+ISLE+Alive2+ELF64+PE32+, Wasm32, RP2040 Thumb-16+UF2+VM, AVR+HEX+VM, and fmir CLI
2026-12-10 0e14336 docs: mark Phases 1-4 completed in PLAN.md
2026-12-10 0992a6c refactor: extract verify/opt/backend into modular repos; slim fmir to trusted kernel (ir + eval)
2026-12-10 4f0a94b docs: record fcodegen v0.2.0 (AArch64, RISC-V 64, WGSL) and 8-target zerogo integration
2026-12-10 9bb640b docs: add Track 1 (deep verifiers) and Track 2 (backend parity + zerogo deduplication) plan
2026-12-10 f8a800c docs: mark Track 1 & Track 2 milestones complete in PLAN.md
2026-12-10 8e1aabd compat: support finc_seed v0.51.0 bootstrap (finc 0.50.0 + explicit deref index)
2026-12-10 2410ce0 docs: record fcodegen v0.4.2 parity and Phase 6 fincore compiler integration in PLAN.md
2026-12-10 c531629 docs: record fcodegen v0.5.0 runtime hooks and finc verify 5-target cross-compilation in PLAN.md
2026-12-10 23655d2 dialect: add GoOpPrintInt, GoOpPrintStr, GoOpPrintNewline for zero-libc stdout
2026-12-10 3313597 docs: record fcodegen v0.6.0 Map/Stdout runtime and first-class ARM64/RISC-V64 finc build
2026-12-10 00fa885 ci: add GitHub Actions workflow building & testing fmir
2026-12-10 6eea31a feat(ir): add universal low-level ops, Module.InitFunc, and raise arena capacities
2026-12-13 c39f37a Stage 1: CFG-aware region-stack validation and zeroed bounds-checked VM region alloc
2026-12-13 1d91c19 feat(ir): per-function streaming arenas (AddFuncDecl, BeginStreamFunc, EndStreamFunc) and signature deduplication
2026-12-13 cf5e3c6 feat(ir): align StrPool MaxStrBytes (2 MiB) with fcodegen MaxRoBuf for embedded binary assets
2026-12-13 a78d6f4 fix(ir): allow caller-owned region handles loaded from scoped struct fields in OpRegionAlloc
2026-12-14 5b68259 chore: migrate fmir CLI to FinCore v2.0 idioms (zero globals, region, ambient main)
2026-12-14 d698fcd feat(ir): add zero-copy external read-only blob table and explicit StrPool overflow tracking
2026-12-14 bd22f4b feat(ir): add HoTT composable proof paths Id[IR](a, b) with structural Fingerprint and independent VerifyProofPath
2026-12-14 cc710ce perf(ir): O(1) open-addressing hash tables for Module.AddConst and TypeTable.Intern* (v0.3.8)
```

### [fincore-lang/fverify](https://github.com/fincore-lang/fverify/tree/aa16e30c2e3b53a8e504f1b375e2d6719942760a)

```text
2026-12-10 d5188e3 feat: initialize fverify formal verification engine over fmir v0.2.0 and fsolve v0.1.0
2026-12-10 a49dc8d feat(v0.2.0): add TLA2 BFS state-space model checker, Sunder RustHorn prophecy VC, Zani RUP-verified BMC pass, and tRust domination gate
2026-12-10 70b7bc0 compat: finc 0.50.0 + fmir v0.2.1 + fsolve v0.2.2 for bootstrap seed
2026-12-10 49132f6 ci: add GitHub Actions workflow testing fverify
2026-12-10 636e7a9 verify/andersen: upgrade to fmir v0.3.0, fat/cast/memcopy/multi-ret propagation & transitive escape closure
2026-12-13 e7ed9ed feat(verify): Andersen word-skip + convergence tracking, linear fat-return ownership, and unified audit JSON
2026-12-13 55ee3e4 Stage 2: compositional bottom-up SCC function summary engine in fverify
2026-12-13 6c6407c Stage 3: apply per-call-site IndirectHints on OpCall dispatch sites with deduplication and overflow guard
2026-12-13 ab74d0b Stage 3: field-offset sensitive parameter tracking, scalar ptr filtering, and OpMemCopy in compositional summaries
2026-12-13 9cf6301 verify/summary: O(1) IndirectHead/Next and SiteAtInst indexing (eliminates quadratic hint scans)
2026-12-14 db068dc chore: update to fmir v0.3.5, fsolve v0.2.3 and clean FinCore v2.0 index casts
2026-12-14 023c422 feat(verify): emit & gate composable HoTT Id[IR] proof paths in fmir-evidence-v1 JSON
2026-12-14 6922d46 feat(summary): unbounded per-instruction SiteSummaryAt and skip pure-scalar inert OpAlloca
2026-12-14 e933675 feat(summary): skip scalar call objects, record budget diagnostics, and raise fixpoint convergence bounds (v0.3.9)
2026-12-14 2051107 feat(summary): exact canonicalization of scalar/global/static SSA values in SolveSummaries
2026-12-14 aa16e30 perf(summary): compact active pointer instructions in fixpoint + upgrade fmir v0.3.8 (v0.3.11)
```

### [fincore-lang/fsolve](https://github.com/fincore-lang/fsolve/tree/731120807cacca2c8dfcfb308269a2dd516daf25)

```text
2026-12-10 5db7ea7 feat: implement fsolve pure-FinCore SAT, BV, CHC lattice, and gamma-CROWN float solver
2026-12-10 ed54ddb feat(v0.2.0): add Lean5-style RUP UNSAT proof checker, Zani bitvector BMC with counterexamples, and alpha/beta-CROWN linear relaxation + BaB
2026-12-10 6b992ed bv/sat: single-adder Sub + larger RUP proof arena for 4-bit BMC TV
2026-12-10 1ca43b5 compat: lower finc.mod minimum version to finc 0.50.0 for bootstrap seed
2026-12-10 c52419c ci: add GitHub Actions workflow testing fsolve
2026-12-14 7311208 chore: migrate sat undoTo loop to FinCore v2.0 monotonic loop
```

### [fincore-lang/fcodegen](https://github.com/fincore-lang/fcodegen/tree/2d8a45564a55dadbe37a8d82c7abed389226f222)

```text
2026-12-10 0588edb feat: initialize fcodegen verified zero-toolchain multi-target backend over fmir v0.2.0, fsolve v0.1.0, and fverify v0.1.0
2026-12-10 d7dd31d feat(backend): add AArch64 ELF64+VM, RISC-V 64 ELF64+VM, Proof-Gated WGSL GPU backend, and x64 ELF symtab/field/index/syscall
2026-12-10 b217693 feat(v0.3.0): add RUP-verified per-instruction translation validation (tv.fc), .rodata/.bss globals, indirect calls, zero-init, and fat-ptr support
2026-12-10 7dd2cad x64 v0.4.0: SSE2 f64 floats, 1/2/4/8B sub-word mem, 16B FatPtr, scoped regions & DWARF v4 .debug_line
2026-12-10 88327aa compat: finc 0.50.0 + explicit deref index for finc_seed v0.51.0 bootstrap
2026-12-10 dd82ed7 rp2040/avr: add OpUnary (UnNot/UnNeg/UnBitNot) + CmpSGt/SGe lowering
2026-12-10 9b3aa8c x64 v0.5.0: on-demand Zero-GC Perceus RC slab allocator & one-shot delimited continuation runtime
2026-12-10 ccf1198 x64 v0.6.0: on-demand Zero-GC Hash Map + zero-libc Stdout runtime & void-entry exit(0)
2026-12-10 1800cfb ci: add GitHub Actions workflow testing fcodegen & live ELF64 execution
2026-12-10 f073496 feat(x64,opt): full universal fmir lowering, SSE2 f32, closure/setjmp/cont ABI, and multi-return copy-prop fix
2026-12-13 a9c68b0 feat(backend,opt): unified stack frame layout, x64 native atomics, and atomic use tracking
2026-12-13 d5c1006 Stage 1: safe bounded physical region arena, x64 heap free-list reuse, Wasm32 regions, and explicit unsupported-op rejection
2026-12-13 5a71639 x64: thread-safe M:N runtime (atomic RC, spinlock alloc, per-fiber region, R11 sret, clone thread spawn)
2026-12-13 d1ed718 x64/win64: full 4-section PE32+, kernel32 IAT, VirtualAlloc/Free, WriteFile syscall adapter & Win64 shadow-space fix (v0.7.4)
2026-12-13 8b78690 x64/win64: emit inline 4KiB __chkstk guard-page stack probe for frames >= 4096 (v0.7.5)
2026-12-13 11cac95 feat(x64): streaming per-function codegen (StreamBegin/StreamCompileFunc/StreamFinish) with local fixup compaction
2026-12-13 677478f feat(x64): ISLE-4b/ISLE-7 single-use SSA slot forwarding + bounds-safe 12 MiB code buffer
2026-12-13 6c6a206 feat(x64): immediate folding in OpBinary/OpCmp + ISLE-8 dead immediate-store elimination
2026-12-13 a257fba fix(x64): raise single OpRegionAlloc guard from 256 MiB to 2 GiB for demand-paged compiler arenas
2026-12-13 2df80c2 feat(x64): support delimited continuations (OpContStart/Yield/Resume) on Win64 PE32+
2026-12-13 2cadcd4 feat(x64): add CLONE_CHILD_CLEARTID futex join handle and (sys, ctx) arg forwarding in LblThreadSpawn
2026-12-13 627401c fix(x64): properly narrow source width in CastZExt/CastSExt and normalize narrow OpConstInt
2026-12-13 b0d39e8 fix(x64): IEEE-754 round-to-nearest-even f32ToBits and 1/2-byte atomics
2026-12-14 1a33d40 fix(x64): size BlkLbl to ir.MaxBlocks and fail loudly on overflow
2026-12-14 bd6b7d2 feat(x64): emit full DWARF v4 (.debug_abbrev, .debug_info, multi-file .debug_line) and symtab st_size
2026-12-14 7eb3f6c feat(x64): add zero-toolchain dynamic C FFI (ELF64 PT_DYNAMIC/PLT/GOT + Win64 PE32+ multi-DLL IAT)
2026-12-14 2d97d41 feat(x64): add native hot-reload trampolines, .hotsym map, and .fcpatch serializer
2026-12-14 8016982 feat(x64): add O(1)-memory streaming self-contained GAS emitter for --emit-asm and rolling seeds
2026-12-14 9d8b10a feat(x64): implement Win64 CreateThread OS thread spawn for OpContStart(Aux=2) (v0.7.19)
2026-12-14 95ff126 chore: migrate fcodegen CLI to FinCore v2.0 (zero globals, region allocation, ambient main) and update deps
2026-12-14 d5f7702 feat(x64): zero-copy external rodata blobs, caller-sized ELF/PE output buffers, and explicit RoOver checks
2026-12-14 adfbf92 fix(x64/gas): emit FixAbsExtBlob64 relocations and external rodata blobs in --emit-asm / rolling seed
2026-12-14 83bc250 feat(opt,x64): record composable HoTT Id[IR] proof steps across opt passes and x64 RUP TV
2026-12-14 eca8b27 feat(opt): universal intra-procedural heap-to-stack promotion and dead-alloc DCE (v0.7.24)
2026-12-14 e475241 fix(x64/gas): emit PC-relative FixRel32Dyn external C symbol relocations in GAS assembly (v0.7.25)
2026-12-14 049ebca chore: upgrade fverify to v0.3.9 (v0.7.26)
2026-12-14 6558a8a chore: upgrade fverify to v0.3.10 (v0.7.27)
2026-12-14 2d8a455 x64: compact encoding, per-function ISLE-9..13, live-range slot reuse, const folding, rodata dedup
```

### [fincore-lang/tcp-echo](https://github.com/fincore-lang/tcp-echo/tree/df44a331ad1d7da18bc0c13169981516481d2782)

```text
2026-12-09 df44a33 v0.6.0: adopt Zerolog++ fluent linear std/log API and pre-baked per-connection sub-logger (FinCore v0.52.0)
```

### [fincore-lang/vulkan](https://github.com/fincore-lang/vulkan/tree/59f58f2462219d2f03279defc4d28c0438578be8)

```text
2026-12-09 59f58f2 v0.8.0: batched Vulkan compute handler, pipeline cache & buffer pool, GPU Datalog & Andersen bit-matrix benchmarks
```

### [rosenk/zerogo](https://github.com/rosenk/zerogo/tree/409580946e3f260c7dfec65a56debba26beae3e1)

```text
2026-12-09 353cb63 v0.1.0: Phase 0 zero-GC native Go compiler in FinCore (lexer, parser, typechecker, escape/audit, x86-64 ELF64+DWARF)
2026-12-09 ec3b71b feat: Phase 1+2 — multi-file Go packages, interfaces+devirt, zero-GC map, scoped Tier-1 regions, ZGO-E001/002/003
2026-12-09 49ef727 feat: Phase 1 — gomir CFG, Andersen points-to/devirt, path-sensitive linear tracker, BiBOP 16KiB slab RC, --no-heap
2026-12-09 f41ea50 chore: set module path to github.com/rosenk/zerogo and update README for v0.3.0
2026-12-09 3f7d141 feat: direct MIR->x86-64 backend, MIR optimizer, loop-weighted regalloc, automatic Tier2Linear BiBOP drop, and zerogo lint (ZGO-W001..W004)
2026-12-09 00510e6 ci: add GitHub Actions workflow with FinCore build, unit tests, 6-example differential check vs go build, --no-heap, and lint
2026-12-09 a3c12f6 ci: fetch FinCore git tags so finc builds with v0.52.2 version
2026-12-09 fee60ac ci: pass *.go files to go build for module-less multi-file example
2026-12-09 b9896d5 feat: v0.5.0 — standalone single-exe with embedded Go 1.27.5 stdlib (8 packages), multi-pkg imports, _zg_init, CI, and HANDOFF.md
2026-12-09 9ed7ee5 docs: add concrete TCP echo + errgroup gap checklist to HANDOFF.md
2026-12-09 71516db feat: v0.6.0 — Go generics monomorphization, SSE2 float64, type switches, variadics, named returns, build tags, reachability DCE, and 12 unmodified upstream Go 1.27 stdlib packages
2026-12-09 39c4312 v0.7.0: closures, function values, SSE2 float32/hex floats, 3-val returns, 7 more unmodified Go 1.27.5 stdlib pkgs
2026-12-09 0c893c4 v0.8.0: generic types, Go 1.27 range-over-func iterators, bufio/binary/sort/crc32/FIPS-140 SHA-256/512/HMAC (44 embedded stdlib pkgs)
2026-12-09 d4cadbb v0.9.0: generic receiver methods, method values/exprs, defer+panic/recover unwind, fmt/csv/pem/md5/sha1 (51 embedded stdlib pkgs)
2026-12-09 376d494 v0.10.0: deep principle-based static verifier, std/syscall+os+time, go.mod & zerogo lint ./...
2026-12-09 f091896 v0.11.0: pure Linux TCP net, 9 upstream Go 1.27.5 pkgs (net/url, FIPS-140 aes/gcm/ctr, flate/zlib/gzip), Go 1.27 new(expr), and zero-hardcoded-name linear resource inference
2026-12-09 5f6e551 v0.12.0: real zero-GC Go concurrency over FinCore-style one-shot delimited continuations (epoll fibers, chan/select, context, vendored errgroup TCP Echo Server, MIR syscall dependent contracts)
2026-12-09 08e47f1 v0.13.0: Flix-style Lattice Datalog relational dependent types & BCE (gomir/vrange.fc)
2026-12-09 4095809 v0.14.0: Multi-device TinyGo-alternative MIR backends (Wasm32 WASI, RP2040 Thumb-16 UF2, AVR ATmega32U4 HEX)
```
