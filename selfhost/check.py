"""Run independent High-MIR (.fms) packages via fms2zig + Zig 0.17.1."""
from pathlib import Path
import os
import shutil
import struct
import subprocess
import tempfile

root = Path(os.environ.get("FINCORE_WORKSPACE", Path(__file__).resolve().parents[2])).resolve()
fms2zig_dir = root / "fmir/tools/fms2zig"
fms2zig_bin = fms2zig_dir / "fms2zig"
mir = root / "fmir/hm"
solver = root / "fsolve/hm"
ir = mir / "ir"
ir_lib = [ir / "types.fms", *sorted(f for f in ir.glob("*.fms")
                                     if f.name != "types.fms" and not f.name.endswith("_test.fms"))]
cases = {
    "blake3": [mir / "blake3/blake3.fms"],
    "softfloat": [mir / "softfloat/softfloat.fms"],
    "solver": [solver / name / (name + suffix + ".fms")
               for suffix in ("", "_test") for name in ("cnf", "rup", "cdcl")],
    "ir": [*ir_lib, *sorted(ir.glob("*_test.fms")),
           Path(__file__).resolve().parent / "notes/ir/blocked_test.fms"],
}
frame = root / "fcodegen/hm/frame"
frame_lib = [frame / f for f in ("types.fms", "frame.fms", "slots.fms")]
cases["frame"] = [*ir_lib, *frame_lib, frame / "frame_test.fms"]
ev = mir / "eval"
cases["eval"] = [*ir_lib, ("notest", mir / "softfloat/softfloat.fms"),
                 *(ev / f for f in ("types.fms", "memory.fms", "fiber.fms", "run.fms", "eval_test.fms"))]
opt = root / "fcodegen/hm/opt"
cases["opt"] = [*ir_lib, *(opt / f for f in ("types.fms", "egraph.fms", "opt.fms", "opt_test.fms"))]
x64 = root / "fcodegen/hm/x64"
cases["x64"] = [*ir_lib, *frame_lib,
                *(x64 / f for f in ("types.fms", "minst.fms", "elf.fms", "types_test.fms", "minst_test.fms", "elf_test.fms"))]
hm = mir / "highmir"
hm_core = [hm / f for f in ("types.fms", "int.fms", "graph.fms", "aggregate.fms", "float.fms", "eval.fms")]
cases["highmir0"] = [*ir_lib, *hm_core, hm / "a_highmir0_test.fms"]
cases["highmir1"] = [*ir_lib, *hm_core,
                     *(hm / f for f in ("effect.fms", "text.fms", "parse.fms", "validate.fms", "b_highmir1_test.fms"))]
cases["highmir2"] = [*ir_lib, ("notest", mir / "softfloat/softfloat.fms"),
                     *(ev / f for f in ("types.fms", "memory.fms", "fiber.fms", "run.fms")),
                     *hm_core,
                     *(hm / f for f in ("effect.fms", "text.fms", "parse.fms", "validate.fms", "layout.fms", "lower.fms", "c_lower_test.fms"))]
x64_lib = [*ir_lib, *frame_lib, *(opt / f for f in ("types.fms", "egraph.fms", "opt.fms")),
           *(x64 / f for f in ("types.fms", "minst.fms", "elf.fms", "lower.fms"))]
hm_all = [*hm_core, *(hm / f for f in ("effect.fms", "text.fms", "parse.fms", "validate.fms", "layout.fms", "lower.fms"))]
cases["x64_e2e"] = [*x64_lib, *hm_all, x64 / "x64_e2e_test.fms"]
cases["effects"] = [mir / "effects/effects_test.fms", root / "fmir/examples/hello.fms"]


def zig_cmd():
    if os.environ.get("ZIG"):
        return [os.environ["ZIG"]]
    if shutil.which("mise"):
        return ["mise", "x", "zig@0.17.1", "--", "zig"]
    return ["zig"]


def ensure_fms2zig(zig):
    srcs = list(fms2zig_dir.glob("*.zig"))
    newest_src = max(p.stat().st_mtime for p in srcs)
    if not fms2zig_bin.exists() or fms2zig_bin.stat().st_mtime < newest_src:
        subprocess.run(
            [*zig, "build-exe", str(fms2zig_dir / "main.zig"), f"-femit-bin={fms2zig_bin}"],
            check=True,
        )


def read_part(item):
    if isinstance(item, tuple) and item[0] == "notest":
        out, skip, depth = [], False, 0
        for line in item[1].read_text().splitlines():
            if not skip and (line.startswith("func @test.") or line.startswith("(func @test.")):
                skip = True
                if line.startswith("("):
                    depth = line.count("(") - line.count(")")
                    if depth <= 0:
                        skip = False
                continue
            if skip:
                if depth > 0:
                    depth += line.count("(") - line.count(")")
                    if depth <= 0:
                        skip = False
                elif line == "}":
                    skip = False
                continue
            out.append(line)
        return "\n".join(out)
    return item.read_text()


zig = zig_cmd()
ensure_fms2zig(zig)
opt_flags = os.environ.get("FMS_ZIG_OPT", "").split()

with tempfile.TemporaryDirectory(dir=Path.cwd()) as scratch:
    for name, paths in cases.items():
        src = Path(scratch) / (name + ".fms")
        zig_src = Path(scratch) / (name + ".zig")
        exe = Path(scratch) / (name + ".test")
        text = "\n".join(read_part(f) for f in paths)
        src.write_text(text)
        count = text.count("\n(func @test.") + (1 if text.startswith("(func @test.") else 0)
        transpile = subprocess.run([str(fms2zig_bin), "test", str(src), "-o", str(zig_src)],
                                   cwd=scratch, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if transpile.returncode:
            print(transpile.stdout, flush=True)
            raise SystemExit(f"{name}: fms2zig failed (exit {transpile.returncode})")
        compile_res = subprocess.run([*zig, "build-exe", *opt_flags, str(zig_src), f"-femit-bin={exe}"],
                                     cwd=scratch, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if compile_res.returncode:
            print(compile_res.stdout, flush=True)
            raise SystemExit(f"{name}: zig build-exe failed (exit {compile_res.returncode})")
        result = subprocess.run([str(exe)], cwd=scratch, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=15)
        print(result.stdout, flush=True)
        passed = result.stdout.count("--- PASS")
        if result.returncode or not count or count != passed:
            raise SystemExit(f"{name}: {passed}/{count}, exit {result.returncode}")
        print(f"{name}: {passed}/{count}", flush=True)

    # Verify Linux Hello World executable built from fmir/examples/hello.fms
    hello_fms = root / "fmir/examples/hello.fms"
    hello_zig = Path(scratch) / "hello_bin.zig"
    hello_bin = Path(scratch) / "hello_bin"
    subprocess.run([str(fms2zig_bin), "build", str(hello_fms), "-o", str(hello_zig)], check=True)
    subprocess.run([*zig, "build-exe", *opt_flags, str(hello_zig), f"-femit-bin={hello_bin}"], check=True)
    hello_res = subprocess.run([str(hello_bin)], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=15)
    if hello_res.returncode != 0 or hello_res.stdout != "Hello, world!\n":
        raise SystemExit(f"hello_bin failed: exit={hello_res.returncode}, stdout={hello_res.stdout!r}")
    print("hello_bin: Hello, world! (exit 0)", flush=True)

    # Negative test: multi-shot resume must be statically rejected by fms2zig
    bad_fms = Path(scratch) / "bad_multishot.fms"
    bad_fms.write_text(
        "(effect @bad.Choice (op flip {:ret u32}))\n"
        "(func @test.bad {:ret u8}\n"
        "  (let r u32 (handle (perform @bad.Choice.flip)\n"
        "    [@bad.Choice (op flip [] k (resume k 1) (resume k 2))]))\n"
        "  (ret 0))\n"
    )
    bad_res = subprocess.run([str(fms2zig_bin), "test", str(bad_fms), "-o", str(Path(scratch) / "bad.zig")],
                             text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if bad_res.returncode == 0 or "not one-shot" not in bad_res.stdout:
        raise SystemExit(f"multishot negative test failed: rc={bad_res.returncode}, out={bad_res.stdout}")
    print("one-shot check: rejected multi-shot resume", flush=True)

    # Negative test: unknown builtin effect (e.g. IO / FileWrite / Yield) must be rejected
    bad_eff_fms = Path(scratch) / "bad_effect.fms"
    bad_eff_fms.write_text(
        "(func @test.badEff {:ret u8 :effects [IO]}\n"
        "  (ret 0))\n"
    )
    bad_eff_res = subprocess.run([str(fms2zig_bin), "test", str(bad_eff_fms), "-o", str(Path(scratch) / "bad_eff.zig")],
                                 text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if bad_eff_res.returncode == 0 or "unknown builtin effect 'IO'" not in bad_eff_res.stdout:
        raise SystemExit(f"builtin effect negative test failed: rc={bad_eff_res.returncode}, out={bad_eff_res.stdout}")
    print("effect check: rejected unknown builtin effect 'IO'", flush=True)

    # End-to-end native Linux x64 ELF64 execution via self-hosted .fms compiler driver
    drv_src = Path(scratch) / "elf_driver.fms"
    drv_zig = Path(scratch) / "elf_driver.zig"
    drv_bin = Path(scratch) / "elf_driver"
    drv_src.write_text("\n".join(read_part(f) for f in [*x64_lib, *hm_all, x64 / "elf_driver.fms"]))
    subprocess.run([str(fms2zig_bin), "build", str(drv_src), "-o", str(drv_zig)], check=True)
    subprocess.run([*zig, "build-exe", *opt_flags, str(drv_zig), f"-femit-bin={drv_bin}"], check=True)
    drv_res = subprocess.run([str(drv_bin)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
    if drv_res.returncode != 0:
        raise SystemExit(f"elf_driver failed: rc={drv_res.returncode}, stderr={drv_res.stderr!r}")
    blob = drv_res.stdout
    pos = 0
    elf_specs = [
        ("native_sum10", 55, b""),
        ("native_fact5", 120, b""),
        ("native_hello", 0, b"Hello, world!\n"),
    ]
    for ename, want_rc, want_out in elf_specs:
        if pos + 4 > len(blob):
            raise SystemExit(f"{ename}: truncated ELF stream")
        elen = struct.unpack_from("<I", blob, pos)[0]
        pos += 4
        ebytes = blob[pos : pos + elen]
        pos += elen
        epath = Path(scratch) / ename
        epath.write_bytes(ebytes)
        os.chmod(epath, 0o755)
        eres = subprocess.run([str(epath)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
        if eres.returncode != want_rc or eres.stdout != want_out:
            raise SystemExit(f"{ename} failed: got rc={eres.returncode} (want {want_rc}), out={eres.stdout!r} (want {want_out!r})")
        print(f"{ename}: native Linux x64 ELF64 PASS (exit={eres.returncode}, bytes={elen})", flush=True)

    # K1a self-hosted compiler: compile blake3.fms natively to Linux x64 ELF64 and run all 31 tests!
    k1a_src = Path(scratch) / "k1a_driver.fms"
    k1a_zig = Path(scratch) / "k1a_driver.zig"
    k1a_bin = Path(scratch) / "k1a_driver"
    k1a_src.write_text("\n".join(read_part(f) for f in [*x64_lib, *hm_all, x64 / "k1a_driver.fms"]))
    subprocess.run([str(fms2zig_bin), "build", str(k1a_src), "-o", str(k1a_zig)], check=True)
    subprocess.run([*zig, "build-exe", *opt_flags, str(k1a_zig), f"-femit-bin={k1a_bin}"], check=True)
    b3_in = (mir / "blake3/blake3.fms").read_bytes()
    k1a_res = subprocess.run([str(k1a_bin)], input=b3_in, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
    if k1a_res.returncode != 0 or len(k1a_res.stdout) < 4096:
        raise SystemExit(f"k1a blake3 compile failed: rc={k1a_res.returncode}, bytes={len(k1a_res.stdout)}")
    b3_native = Path(scratch) / "blake3_native"
    b3_native.write_bytes(k1a_res.stdout)
    os.chmod(b3_native, 0o755)
    b3_res = subprocess.run([str(b3_native)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
    if b3_res.returncode != 0 or b3_res.stdout != b"." * 31:
        raise SystemExit(f"blake3_native failed: rc={b3_res.returncode}, dots={len(b3_res.stdout)}")
    print(f"native_blake3: native Linux x64 ELF64 PASS (31/31, bytes={len(k1a_res.stdout)})", flush=True)
