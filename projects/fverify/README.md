[Documentation index](../../README.md) · [Source code](https://github.com/fincore-lang/fverify)

# fVerify — Formal Verification Engine for fMIR

`fVerify` is the unified, pure-FinCore formal verification suite for [`fincore-lang/fmir`](https://github.com/fincore-lang/fmir), powered by [`fincore-lang/fsolve`](https://github.com/fincore-lang/fsolve):

- **Whole-Program Andersen Points-To + 5-Tier Zero-GC Memory Planner** (`verify/andersen.fc`)
- **CHC Relational Integer + `gamma-crown` Floating-Point Bound Verifier** (`verify/vrange.fc`, powered by `fsolve/chc` & `fsolve/crown`)
- **Linear Resource Lifecycle + Sunder/RustHorn Prophecy Borrow Checker + Termination + Kernel Syscall ABI Contracts** (`verify/linear.fc`)
- **TLA+-Style State-Machine Safety & Liveness Checker** (`verify/temporal.fc`)
- **tMIR GPU Eligibility Gate** (`verify/gpu_gate.fc`)
- **tRust Machine-Readable JSON Evidence Bundle & Proof Lineage Emitter** (`verify/audit.fc`)
