[Documentation index](../../README.md) · [Source code](https://github.com/fincore-lang/fsolve)

# fSolve — Pure-FinCore SAT, Bitvector, CHC Lattice & gamma-CROWN Solver

`fSolve` is the zero-dependency, zero-GC, Layer-2 Total mathematical solver library for the [`fincore-lang`](https://github.com/fincore-lang) verification and compiler ecosystem (no Z3, no C++ FFI):

- **`sat/`** — Iterative DPLL/CDCL Boolean SAT solver (unit propagation, conflict backtracking, model extraction, UNSAT refutation).
- **`bv/`** — Bitvector & LIA equivalence/refutation checker (bit-blasting to `sat` + edge-case verification for Alive2 machine-code translation validation).
- **`chc/`** — Flix-style Lattice Datalog & Constrained Horn Clause (CHC) relational solver (`LT`/`LE`/`EQ` closure + integer intervals).
- **`crown/`** — `gamma-crown`-inspired floating-point interval & affine/monotonic bound propagation (`Add`, `Sub`, `Mul`, `ReLU`, `Clamp`, `Affine`, `FiniteFloat`).
