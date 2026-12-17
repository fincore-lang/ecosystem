"""Run independent High-MIR (.fms) packages via fms2zig + Zig 0.17.1."""
from pathlib import Path
import hashlib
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

    # K1 3-stage self-hosting bootstrap: K1a -> K1b -> K1c (byte-for-byte fixed point!)
    # Plus K1b natively compiling blake3.fms (31/31 PASS, identical SHA-256 to K1a)!
    k1a_src = Path(scratch) / "compiler.fms"
    k1a_zig = Path(scratch) / "k1a.zig"
    k1a_bin = Path(scratch) / "k1a"
    compiler_text = "\n".join(read_part(f) for f in [*x64_lib, *hm_all, x64 / "k1a_driver.fms"])
    k1a_src.write_text(compiler_text)
    subprocess.run([str(fms2zig_bin), "build", str(k1a_src), "-o", str(k1a_zig)], check=True)
    subprocess.run([*zig, "build-exe", *opt_flags, str(k1a_zig), f"-femit-bin={k1a_bin}"], check=True)

    # Stage 1: K1a (from fms2zig) compiles compiler.fms -> K1b (native Linux x64 ELF64)
    compiler_bytes = compiler_text.encode()
    k1b_res = subprocess.run([str(k1a_bin)], input=compiler_bytes, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    if k1b_res.returncode != 0 or len(k1b_res.stdout) < 4096:
        raise SystemExit(f"K1a -> K1b failed: rc={k1b_res.returncode}, bytes={len(k1b_res.stdout)}")
    k1b_bin = Path(scratch) / "k1b"
    k1b_bin.write_bytes(k1b_res.stdout)
    os.chmod(k1b_bin, 0o755)
    sha_k1b = hashlib.sha256(k1b_res.stdout).hexdigest()

    # Stage 2: K1b (100% native, zero Zig/fms2zig!) compiles compiler.fms -> K1c (native Linux x64 ELF64)
    k1c_res = subprocess.run([str(k1b_bin)], input=compiler_bytes, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    if k1c_res.returncode != 0 or len(k1c_res.stdout) < 4096:
        raise SystemExit(f"K1b -> K1c failed: rc={k1c_res.returncode}, bytes={len(k1c_res.stdout)}")
    sha_k1c = hashlib.sha256(k1c_res.stdout).hexdigest()
    if sha_k1b != sha_k1c:
        raise SystemExit(f"K1 fixed-point mismatch: sha256(K1b)={sha_k1b} != sha256(K1c)={sha_k1c}")
    print(f"K1 fixed-point: K1a -> K1b == K1c PASS (bytes={len(k1b_res.stdout)}, sha256={sha_k1b})", flush=True)

    # Prove K1b on real program: blake3.fms -> native ELF64 (31/31 PASS & identical to K1a!)
    b3_in = (mir / "blake3/blake3.fms").read_bytes()
    b3_k1a = subprocess.run([str(k1a_bin)], input=b3_in, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
    b3_k1b = subprocess.run([str(k1b_bin)], input=b3_in, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
    if b3_k1a.returncode != 0 or b3_k1b.returncode != 0 or b3_k1a.stdout != b3_k1b.stdout:
        raise SystemExit(f"K1b blake3 compile mismatch: rc_a={b3_k1a.returncode}, rc_b={b3_k1b.returncode}")
    b3_native = Path(scratch) / "blake3_from_k1b"
    b3_native.write_bytes(b3_k1b.stdout)
    os.chmod(b3_native, 0o755)
    b3_res = subprocess.run([str(b3_native)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
    if b3_res.returncode != 0 or b3_res.stdout != b"." * 31:
        raise SystemExit(f"blake3_from_k1b failed: rc={b3_res.returncode}, dots={len(b3_res.stdout)}")
    sha_b3 = hashlib.sha256(b3_k1b.stdout).hexdigest()
    print(f"native_blake3 (via K1b): native Linux x64 ELF64 PASS (31/31, bytes={len(b3_k1b.stdout)}, sha256={sha_b3})", flush=True)

    # Prove K1b directly on algebraic effects & static refine (zero fms2zig!):
    # 1) fmir/examples/hello.fms -> native ELF64 printing "Hello, world!\n" (exit 0)
    hello_k1b_res = subprocess.run([str(k1b_bin)], input=hello_fms.read_bytes(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
    if hello_k1b_res.returncode != 0 or len(hello_k1b_res.stdout) < 4096:
        raise SystemExit(f"K1b hello.fms compile failed: rc={hello_k1b_res.returncode}, bytes={len(hello_k1b_res.stdout)}")
    hello_k1b_bin = Path(scratch) / "hello_from_k1b"
    hello_k1b_bin.write_bytes(hello_k1b_res.stdout)
    os.chmod(hello_k1b_bin, 0o755)
    hello_k1b_run = subprocess.run([str(hello_k1b_bin)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
    if hello_k1b_run.returncode != 0 or hello_k1b_run.stdout != b"Hello, world!\n":
        raise SystemExit(f"hello_from_k1b failed: rc={hello_k1b_run.returncode}, out={hello_k1b_run.stdout!r}")
    print(f"native_hello_effects (via K1b): Hello, world! PASS (exit=0, bytes={len(hello_k1b_res.stdout)})", flush=True)

    # 2) effects_test.fms + hello.fms (without @main) -> native ELF64 passing all 7/7 tests!
    hello_nomain, skip_main, mdepth = [], False, 0
    for ln in hello_fms.read_text().splitlines():
        if not skip_main and ln.startswith("(func @main"):
            skip_main = True
            mdepth = ln.count("(") - ln.count(")")
            continue
        if skip_main:
            mdepth += ln.count("(") - ln.count(")")
            if mdepth <= 0:
                skip_main = False
            continue
        hello_nomain.append(ln)
    eff_all_src = ((mir / "effects/effects_test.fms").read_text() + "\n" + "\n".join(hello_nomain) + "\n").encode()
    eff_k1b_res = subprocess.run([str(k1b_bin)], input=eff_all_src, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
    if eff_k1b_res.returncode != 0 or len(eff_k1b_res.stdout) < 4096:
        raise SystemExit(f"K1b effects_test compile failed: rc={eff_k1b_res.returncode}, bytes={len(eff_k1b_res.stdout)}")
    eff_k1b_bin = Path(scratch) / "effects_from_k1b"
    eff_k1b_bin.write_bytes(eff_k1b_res.stdout)
    os.chmod(eff_k1b_bin, 0o755)
    eff_k1b_run = subprocess.run([str(eff_k1b_bin)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
    if eff_k1b_run.returncode != 0 or eff_k1b_run.stdout != b"." * 7:
        raise SystemExit(f"effects_from_k1b failed: rc={eff_k1b_run.returncode}, dots={len(eff_k1b_run.stdout)}")
    print(f"native_effects (via K1b): native Linux x64 ELF64 PASS (7/7, bytes={len(eff_k1b_res.stdout)})", flush=True)

    # 3) Negative static checks directly through K1b (one-shot resume, effect soundness, static refine):
    k1b_neg = [
        ("multi-shot resume",
         b"(effect @bad.Choice (op flip {:ret u32}))\n"
         b"(func @main {:ret u8}\n"
         b"  (let r u32 (handle (perform @bad.Choice.flip)\n"
         b"    [@bad.Choice (op flip [] k (resume k 1) (resume k 2))]))\n"
         b"  (ret 0))\n"),
        ("unhandled effect",
         b"(effect @bad.Log (op emit {:params [[x u32]] :ret u32}))\n"
         b"(func @main {:ret u8}\n"
         b"  (let r u32 (perform @bad.Log.emit 1))\n"
         b"  (ret 0))\n"),
        ("refine fd=3 violation",
         b"(effect @linux.Syscall (op write {:params [[fd (refine u8 (<= 1 self 2))] [msg str]] :ret usize}))\n"
         b"(func @main {:ret u8 :effects [@linux.Syscall]}\n"
         b"  (let n usize (perform @linux.Syscall.write 3 (text \"hi\")))\n"
         b"  (ret 0))\n"),
        ("refine div-zero violation",
         b"(func @safeDiv {:params [[a u64] [b (refine u64 (!= self 0))]] :ret u64} (ret (div a b)))\n"
         b"(func @main {:ret u8} (let q u64 (call @safeDiv 10 0)) (ret 0))\n"),
    ]
    for label, code in k1b_neg:
        rn = subprocess.run([str(k1b_bin)], input=code, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
        if rn.returncode == 0:
            raise SystemExit(f"K1b negative test '{label}' unexpectedly succeeded")
    print(f"K1b static checks: rejected {len(k1b_neg)}/{len(k1b_neg)} invalid programs (one-shot, effects, refine)", flush=True)

    # 4) Pillar #4: Datalog with monotone lattices (:min, :max, :or) + stratified negation via K1b!
    dl_src = (mir / "datalog/datalog_test.fms").read_bytes()
    dl_k1b_res = subprocess.run([str(k1b_bin)], input=dl_src, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
    if dl_k1b_res.returncode != 0 or len(dl_k1b_res.stdout) < 4096:
        raise SystemExit(f"K1b datalog_test compile failed: rc={dl_k1b_res.returncode}, bytes={len(dl_k1b_res.stdout)}")
    dl_k1b_bin = Path(scratch) / "datalog_from_k1b"
    dl_k1b_bin.write_bytes(dl_k1b_res.stdout)
    os.chmod(dl_k1b_bin, 0o755)
    dl_k1b_run = subprocess.run([str(dl_k1b_bin)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
    if dl_k1b_run.returncode != 0 or dl_k1b_run.stdout != b"." * 4:
        raise SystemExit(f"datalog_from_k1b failed: rc={dl_k1b_run.returncode}, dots={len(dl_k1b_run.stdout)}")
    print(f"native_datalog (via K1b): native Linux x64 ELF64 PASS (4/4, bytes={len(dl_k1b_res.stdout)})", flush=True)

    # Negative test: unstratifiable recursion through (not ...) must be statically rejected by K1b!
    bad_dl = (
        b"(datalog @bad.cycle\n"
        b"  {:inputs  [(rel seed [x u32])]\n"
        b"   :outputs [(rel p [x u32])]\n"
        b"   :budget  {:max-tuples 64}}\n"
        b"  (rule (p x) (seed x) (not (p x))))\n"
        b"(func @main {:ret u8} (ret 0))\n"
    )
    bad_dl_res = subprocess.run([str(k1b_bin)], input=bad_dl, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
    if bad_dl_res.returncode == 0:
        raise SystemExit("K1b negative test 'unstratifiable datalog negation' unexpectedly succeeded")
    print("K1b datalog stratification check: rejected negative cycle through (not ...)", flush=True)

    # 5) Pillar #5: DBSP Z-Set Streams (:window-ms, auto -1 retractions, delta +1/0/-1) via K1b!
    st_src = (mir / "stream/stream_test.fms").read_bytes()
    st_k1b_res = subprocess.run([str(k1b_bin)], input=st_src, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
    if st_k1b_res.returncode != 0 or len(st_k1b_res.stdout) < 4096:
        raise SystemExit(f"K1b stream_test compile failed: rc={st_k1b_res.returncode}, bytes={len(st_k1b_res.stdout)}")
    st_k1b_bin = Path(scratch) / "stream_from_k1b"
    st_k1b_bin.write_bytes(st_k1b_res.stdout)
    os.chmod(st_k1b_bin, 0o755)
    st_k1b_run = subprocess.run([str(st_k1b_bin)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
    if st_k1b_run.returncode != 0 or st_k1b_run.stdout != b"." * 3:
        raise SystemExit(f"stream_from_k1b failed: rc={st_k1b_run.returncode}, dots={len(st_k1b_run.stdout)}")
    print(f"native_stream (via K1b): native Linux x64 ELF64 PASS (3/3, bytes={len(st_k1b_res.stdout)})", flush=True)

    # Negative test: unstratifiable (stream ...) cycle through (not ...) must be statically rejected by K1b!
    bad_st = (
        b"(stream @bad.stream_cycle\n"
        b"  {:inputs  [(rel ev [x u64] {:window-ms 1000})]\n"
        b"   :outputs [(rel p [x u64])]\n"
        b"   :budget  {:max-tuples 64}}\n"
        b"  (rule (p x) (ev x) (not (p x))))\n"
        b"(func @main {:ret u8} (ret 0))\n"
    )
    bad_st_res = subprocess.run([str(k1b_bin)], input=bad_st, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
    if bad_st_res.returncode == 0:
        raise SystemExit("K1b negative test 'unstratifiable stream negation' unexpectedly succeeded")
    print("K1b stream stratification check: rejected negative cycle through (not ...)", flush=True)
