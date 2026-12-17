# 6. Targets: what each of the eight did, and what was really verified

Reader: author of a new High-MIR back end or of the acceptance tests for one. The back ends live in
fcodegen@51376a8 `backend/*` and are not deleted; the old ZeroGo driver that selected them
(zerogo@57ca508:main.fc:1313–1545) and `fcodegen/baremetal/` are. Use this as the specification
of what the old path claimed and the evidence it had. "Verified" = read in code. "CI" = checked by
zerogo@57ca508:.github/workflows/ci.yml.

Targets accepted by `--target` (main.fc:1325): `linux-amd64`, `linux-arm64`, `linux-riscv64`,
`windows-amd64`, `wasm32`, `rp2040`, `avr`, `wgsl`. Aliases: `amd64`, `pe64`/`win64`, `aarch64`,
`rv64`, `wasm`, `pico`/`thumb`, `arduino`/`atmega32u4`, `webgpu`.

## Cross-target facts (verified)

- One Low-MIR module for all targets; std selected per profile (doc 05). Data model was 64-bit
  everywhere: `int` and pointers 8 bytes even on rp2040 and avr.
- The runtime (`internal/zsys.Syscall6`, zfiber) uses Linux x86-64 syscall numbers
  (zsys.go:3–8). Only `windows-amd64` translated them (`rt_win.fc`). `linux-riscv64` emits
  `ecall` with the number unchanged in `a7` (riscv64.fc:1192). The riscv64 Linux ABI uses the
  generic table (exit = 93, read = 63, write = 64, mmap = 222), so any zfiber or zsys call with
  x86-64 numbers was wrong on riscv64. std's own `syscall` package was packed with
  `GOARCH=riscv64` and has correct numbers. Unknown: whether a riscv64 Go program ever reached a
  zsys call at run time; CI never ran one (below).
- `linux-arm64` has no `OpSyscall`, no `OpCallIndirect`, no float, no fiber ops: the opcodes
  referenced in aarch64.fc are Alloca, AllocLinear, Binary, Borrow*, Br, Call, Cmp, CondBr,
  ConstInt, Copy, Dealloc, FieldAddr, IsUnique, Load, Region*, Release, Retain, Return, Store.
- `rp2040` and `avr` reference no `OpCall` at all and only integer ops; `Supported` accepts 32-bit
  words (rp2040) or 16-bit words (avr) (rp2040.fc:324, avr.fc:291). `CompileModule` accepts
  unsupported instructions and counts them in `State.Gaps` instead of failing. "A program is right
  only if its functions have no gap" (rp2040.fc:320 comment). The driver did not refuse on gaps.
- `wasm32` emits no import section: no WASI, no I/O. All functions and the memory are exported;
  all scalar parameters and results are `i64` (wasm.fc:375–426). The header says "WASI Preview 1",
  the code does not import it.
- Each back end has a built-in VM (x64 `vm.fc`, `X64VM` runs the linked ELF; riscv64 `RV64VM`;
  aarch64, rp2040, avr VMs) for "triple-oracle" comparison: interpreter result = VM result =
  native result. VMs execute only what the back end emits.

## Per target

### linux-amd64 (ELF64)
- Static ELF, base `0x400000`, `.text` at file offset `0x1000`, NX stack; optional `.symtab`,
  `.strtab`, DWARF v4 `.debug_abbrev/.debug_info/.debug_line` (elf.fc:7, :120–200). A dynamic
  variant with `PT_INTERP /lib64/ld-linux-x86-64.so.2`, PLT, GOT, `__libc_start_main` exists for
  C FFI (elf.fc:394).
- `_start` calls the entry function and exits with its result (x64/lower.fc:663). How the
  static binary passes `argc/argv` to `os.Args`: unknown, look at x64/lower.fc:663 and the
  `process.args` profile primitive (it reads `/proc/self/cmdline` format).
- Runtime emitted on demand (runtime.fc): slab allocator for `OpAllocLinear` with free list and a
  spinlock (`mmap`, `munmap` for large blocks, CAS double-free guard), RC ops, regions, continuations.
- Codegen: MInst lowering, ISLE-style peephole rewriter with a bit-exact verifier for its rules
  (isle.fc), streaming per-function compilation (stream.fc), GAS text output (`--emit-asm`),
  independent decoder cross-check (dual_decode.fc), translation validation of add/sub/xor/and
  (tv.fc: schema SAT proof with RUP check at `TVSchemaWidth` bits, encoding check by the decoder,
  behaviour check on 64-bit vectors; other opcodes counted as uncovered). PRD §M4 reports
  1,318/1,318 echo instructions passing the schema check with 4-bit operands: a narrow claim.
- CI: 14 example programs and Go parity, std examples, corpus, fuzzers (doc 08). This is the only
  target with real run-time evidence.
- Known defects: `exec.Command().Output()` empty; frame > 2 GiB fails (OLD_PATH_DEFECTS.md).

### windows-amd64 (PE32+)
- Four sections `.text`, `.rdata`, `.bss`, `.idata`; `ImageBase 0x140000000`, relocations
  stripped, no `DYNAMIC_BASE` (no ASLR), `NX_COMPAT`, console subsystem, stack reserve 8 MiB /
  commit 64 KiB (pe.fc:289–330). Imports only kernel32 functions the code uses, `ExitProcess`
  always (pe.fc:124, :182–205): `GetStdHandle`, `WriteFile`, `ReadFile`, `VirtualAlloc/Free`,
  `CreateThread`, `Sleep`, `GetLastError`, `CreateFileA`, `CloseHandle`,
  `GetFileAttributesExA`, `Create/RemoveDirectoryA`, `DeleteFileA`, `SetCurrentDirectoryA`,
  `MoveFileExA`, `GetCurrentDirectoryA`, `GetSystemTimePreciseAsFileTime`,
  `QueryPerformanceCounter/Frequency`, `GetCurrentProcessId`, `GetCommandLineA`,
  `GetEnvironmentStringsA`. FFI DLLs are grouped by name prefix (`WSA*`, `socket` → ws2_32).
- ABI: Win64 (RCX, RDX, R8, R9, 32-byte shadow space, 16-byte alignment). Frames above 4 KiB
  probe each guard page inline (`__chkstk` equivalent, x64/lower.fc:1049); without it a large
  `sub rsp` skips the guard page and faults with 0xC0000005 (commit f1fa7bb).
- Syscall adapter `_fc_rt_win_syscall` (rt_win.fc): every `OpSyscall` with a Linux x86-64 number
  is mapped: read 0, write 1, open 2, close 3, stat 4/lstat 6, mmap 9, pread64 17, nanosleep 35,
  getpid 39, exit 60/exit_group 231, chdir 80, rename 82, mkdir 83, rmdir 84, unlink 87, chmod 90
  (no-op), getcwd 79, clock_gettime 228, openat 257; `38` returns 0. Unmapped numbers return
  `-ENOSYS`. Results are Linux-style (`>= 0` or `-errno`); Win32 errors map 2/3 → ENOENT, 5 →
  EACCES, 80/183 → EEXIST, 145 → ENOTEMPTY, else EIO. fd 0/1/2 map to `GetStdHandle(-10/-11/-12)`;
  other fds are HANDLEs. Broken pipe (109) on read is EOF. `stat` synthesises `S_IFDIR|0755` or
  `S_IFREG|0644`, size and mtime (1601→1970 offset 116444736000000000). `getcwd` turns `\` into `/`.
- Arguments: `GetCommandLineA` split by Microsoft C runtime rules (`"` toggles, backslashes special
  only before a quote) into `{argc, argv, envp}` (rt_win.fc, `emitWinProcArgs`).
- Threads: `CreateThread` with a Win64 trampoline that clears `*tidAddr` on exit (runtime.fc:787).
  `futex`, `epoll`, `eventfd`, `clone` are not in the adapter: they return `-ENOSYS`. Unknown: how
  zfiber behaved on Windows with goroutines; CI ran no goroutine program there.
- Std: Linux profile (doc 05). `runtime.GOOS` = "linux".
- CI: `file` says PE32+; on `windows-latest` the 14 examples ran natively and matched Go 1.27.5;
  `zerogo.exe` itself (built by `finc`) built hello and a region test on Windows (ci.yml:273–366).
  Known failure: Windows `zerogo.exe` start failure (memory note "Known ecosystem failures").

### linux-arm64 (ELF64, EM_AARCH64 = 183)
- `_start`: `BL entry; MOV X8, #93; SVC #0` (aarch64.fc:270). Frame: `[SP+0] X29`, `[SP+8] X30`,
  then value slots. Region trap exits with a fixed code.
- CI: builds `sumTo` (a pure integer loop) and checks `file` says "ARM aarch64". Never executed in CI.

### linux-riscv64 (ELF64, EM_RISCV = 243, RV64IMAFD)
- `_start`: `JAL ra, entry; ADDI a7, x0, 93; ECALL` (riscv64.fc:760). Traps exit with 134.
  Region arena at `0x10000000`. F/D extensions: operands move to `ft0/ft1` per operation, binary32
  values are NaN-boxed (`FMV.W.X`) (riscv64/float.fc header). Widest opcode coverage after x64,
  including fibers, atomics, setjmp/longjmp, syscalls.
- CI: builds `sumTo`, checks `file` says "RISC-V". The built-in VM ran tests in fcodegen. No
  hardware or QEMU run in zerogo CI. `--high-mir` path supports linux-amd64 and linux-riscv64
  (main.fc:1605).

### wasm32 (WebAssembly 1.0)
- One memory page (64 KiB) at start, stack in the first page, region arena from `0x10000`
  (wasm.fc:93); CFG lowered to `loop` + `br_table` dispatch, single-block fast path.
- CI: Node.js instantiates with an empty import object and calls exported `sumTo(10n) = 55n` and
  `sumRegion(500n) = 374250n` (region reuse, 600 KB through a 256 KB arena). No `main` with I/O.

### rp2040 (ARMv6-M Thumb-16, UF2)
- Flash at `0x10000000`; boot2 = first 256 bytes, CRC-32/MPEG-2 over 252 bytes stored in the last 4
  (rp2040.fc:241–264); code at offset `0x100`; SRAM `0x20000000`, VM window 16 KiB; region
  magic `RGN1`; max image 32 KiB in this encoder. UF2: 512-byte blocks, 256 payload bytes each,
  target address `FlashBase + i*256` (rp2040.fc:294–313).
- Firmware accesses hardware with `(*uint32)(unsafe.Pointer(0x400140CC))` style MMIO from Go
  (examples/rp2040_blink.go).
- Memory account (`baremetal.RP2040`, baremetal.fc:122): flash = code size; RAM = data + arena +
  stack; stack = deepest call chain + one handler per interrupt priority (36 bytes each frame:
  8 words saved + 1 alignment word); unknown handler list ⇒ `Unknown`, not a smaller number;
  handlers with parameters are refused; more than 4 parameters is a gap.
- CI: UF2 file is non-empty. Gaps were not checked. Not run on a board or emulator in CI.

### avr (ATmega32U4, Intel HEX)
- Flash limit reported as 28,672 bytes (32 KiB minus 4 KiB bootloader). Every function's slots get
  fixed SRAM addresses from `0x0200` (no stack frames) (avr.fc:17). Consequence: an interrupt
  handler with slots would overwrite the interrupted program's slots, so `baremetal.AVR` refuses it
  (baremetal.fc:144–169); interrupts stay disabled in a handler, so only one is active; a call costs
  2 bytes of stack; more than 1 parameter is a gap. Region magic `RG`.
- CI: the HEX ends with `:00000001FF`. Not run on hardware.

### wgsl (WebGPU compute shader text)
- Emits only functions that the GPU gate proves pure, non-panicking, terminating, low divergence,
  syscall-free, heap-free (verify/gpu_gate.fc); others are skipped and counted
  (`skipped-host`). Ops: integer/float arithmetic, compare, branches, local slots.
- CI: output contains `fn fib`. Never executed on a GPU in CI.

## Bare-metal memory accounting (deleted file fcodegen/baremetal/baremetal.fc)

Separate limits for flash, RAM and stack, with three answers `Fits`, `Refused(reason)`,
`Unknown(reason)`. Reasons: gap, flash, RAM, stack, unbounded depth, unknown interrupts, handler
sharing fixed addresses, handler with parameters. Rule worth keeping: an account without the full
interrupt handler list is `Unknown`. Reachability includes every handler as a root.

## Lessons for the acceptance specification

1. "Builds and `file` recognises the format" is not acceptance. Only linux-amd64 and windows-amd64
   ran real Go programs against Go output. Every new back end needs a run of the same corpus slice
   on hardware, QEMU or a VM that is independent of the back end.
2. A back end must fail the build on an unsupported instruction. Counting gaps hid that rp2040 and
   avr could not compile calls.
3. The syscall layer must be per target. Use the profile primitives (`fcodegen/profile/profile.fc`)
   instead of passing Linux x86-64 numbers through `OpSyscall`.
4. Word width per target, not 64-bit everywhere.
5. Windows needs its own std profile, not Linux std behind a syscall adapter.

## If doing it again on High-MIR

High-MIR property: the target description (word width, alignment, primitives, memory limits,
interrupt list) as a parameter of analysis and planning; the memory account of baremetal.fc as a
general planner output. Go front end: nothing target specific except the std profile choice.
The ESP32 plan (`ecosystem/projects/zerogo/docs/ESP32.md`) and fibers plan (FIBERS.md) are the
next targets; the user requires that no existing target, Windows included, is dropped.
