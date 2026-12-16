[Documentation index](../../README.md) · [Source code](https://github.com/fincore-lang/fcodegen)

# fCodegen — Verified Zero-Toolchain 8-Target Compiler Backend for fMIR

`fCodegen` is the pure-FinCore, zero-LLVM, zero-GCC compiler backend for [`fincore-lang/fmir`](https://github.com/fincore-lang/fmir), with 64-bit SAT bitvector translation validation powered by [`fincore-lang/fsolve`](https://github.com/fincore-lang/fsolve) and GPU gating via [`fincore-lang/fverify`](https://github.com/fincore-lang/fverify):

- **`opt/`** — Proof-preserving optimizer (constant folding, copy prop, `PFDischarged` assert elision, DCE, bounded E-Graph).
- **`backend/x64/`** — x86-64 `MInst` + ISLE rewriter + **Alive2 64-bit SAT verifier** + static Linux **ELF64** (with `.symtab`) + static Windows **PE32+ (`.exe`)**.
- **`backend/aarch64/`** — ARM64 (ARMv8-A) encoder + static Linux **AArch64 ELF64 (`EM_AARCH64`)** + built-in 64-bit **AArch64VM**.
- **`backend/riscv64/`** — RISC-V 64 (RV64IM) encoder + static Linux **RISC-V 64 ELF64 (`EM_RISCV`)** + built-in 64-bit **RV64VM**.
- **`backend/wasm/`** — WebAssembly 1.0 binary backend (single-block fast path + `loop + br_table` CFG dispatch).
- **`backend/rp2040/`** — ARMv6-M Thumb-16 encoder + RP2040 Boot2 MPEG-2 CRC32 + Microsoft UF2 + built-in **ThumbVM**.
- **`backend/avr/`** — ATmega32U4 8-bit AVR encoder + Intel HEX + built-in **AVRVM**.
- **`backend/wgsl/`** — Proof-Gated **WebGPU WGSL** compute shader backend (strictly requires `fverify` `IsGPUSafe`).

## Backend regression checks

When fixing a backend defect, inspect every target that lowers the same fMIR operation. Check target-specific limits before narrowing offsets or emitting instructions. Add regression tests for affected targets and run `make test`. For targets with a VM, compare execution with the fMIR evaluator when possible.

The native and WebAssembly backends use `backend/frame` to size fixed stack objects. The reservation and emission passes must visit allocations in the same order. WGSL emits named variables instead of numeric stack offsets.
