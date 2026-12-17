"""Run independent High-MIR packages from sibling main checkouts on Linux x64."""
from pathlib import Path
import os
import subprocess
import tempfile

root = Path(os.environ.get("FINCORE_WORKSPACE", Path(__file__).resolve().parents[2])).resolve()
tool = root / "zerogo/bin/zerogo"
mir = root / "fmir/hm"
solver = root / "fsolve/hm"
ir = mir / "ir"
cases = {
    "blake3": [mir / "blake3/blake3.hmir"],
    "softfloat": [mir / "softfloat/softfloat.hmir"],
    "solver": [solver / name / (name + suffix + ".hmir")
               for suffix in ("", "_test") for name in ("cnf", "rup", "cdcl")],
    "ir": [ir / "types.hmir", *sorted(f for f in ir.glob("*.hmir")
                                     if f.name != "types.hmir" and not f.name.endswith("_test.hmir")),
           *sorted(ir.glob("*_test.hmir")), Path(__file__).resolve().parent / "notes/ir/blocked_test.hmir"],
}
frame = root / "fcodegen/hm/frame"
cases["frame"] = [f for f in cases["ir"] if not f.name.endswith("_test.hmir")] + [frame / f for f in ("types.hmir", "frame.hmir", "slots.hmir", "frame_test.hmir")]
with tempfile.TemporaryDirectory(dir=Path.cwd()) as scratch:
    for name, paths in cases.items():
        src = Path(scratch) / (name + ".hmir")
        src.write_text("\n".join(f.read_text() for f in paths))
        count = src.read_text().count("func @test.")
        result = subprocess.run([tool, "test", "-o", src.with_suffix(".test"), src],
                                cwd=scratch, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        print(result.stdout, flush=True)
        passed = result.stdout.count("--- PASS")
        if result.returncode or not count or count != passed:
            raise SystemExit(f"{name}: {passed}/{count}, exit {result.returncode}")
        print(f"{name}: {passed}/{count}", flush=True)
