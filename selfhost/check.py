"""Run all High-MIR (.fms) self-hosting checks directly via the native self-hosted K1b compiler.

Bootstrap flow:
  1. fms2zig + Zig 0.17.1 is called ONLY ONCE to build the stage-0 compiler K1a.
  2. K1a compiles compiler.fms -> K1b (native Linux x64 ELF64).
  3. K1b compiles compiler.fms -> K1c and proves sha256(K1b) == sha256(K1c).
  4. ALL 15 test packages, native ELF examples, and static negative checks are
     compiled and executed directly via the native K1b binary (zero Zig calls!).
"""
from pathlib import Path
import hashlib
import json
import os
import shutil
import struct
import subprocess
import tempfile
import time

root = Path(os.environ.get("FINCORE_WORKSPACE", Path(__file__).resolve().parents[2])).resolve()
fms2zig_dir = root / "fmir/tools/fms2zig"
fms2zig_bin = fms2zig_dir / "fms2zig"
mir = root / "fmir"
solver = root / "fsolve"
ir = mir / "ir"
ir_lib = [ir / "types.fms", *sorted(f for f in ir.glob("*.fms")
                                     if f.name != "types.fms" and not f.name.endswith("_test.fms"))]
frame = root / "fcodegen/frame"
frame_lib = [frame / f for f in ("types.fms", "frame.fms", "slots.fms")]
ev = mir / "eval"
opt = root / "fcodegen/opt"
x64 = root / "fcodegen/x64"
hm = mir / "highmir"
hm_core = [hm / f for f in ("types.fms", "int.fms", "graph.fms", "aggregate.fms", "float.fms", "eval.fms")]
hm_all = [*hm_core, *(hm / f for f in ("effect.fms", "text.fms", "parse.fms", "validate.fms", "layout.fms", "lower.fms"))]
x64_lib = [*ir_lib, *frame_lib, *(opt / f for f in ("types.fms", "inline.fms", "egraph.fms", "andersen.fms", "bce.fms", "opt.fms")),
           *(x64 / f for f in ("types.fms", "minst.fms", "elf.fms", "lower.fms", "regalloc.fms", "stack.fms")),
           root / "fcodegen/fmt/pe64.fms"]
hello_fms = root / "fmir/examples/hello.fms"

cases = {
    "blake3": [mir / "blake3/blake3.fms"],
    "softfloat": [mir / "softfloat/softfloat.fms"],
    "solver": [solver / name / (name + suffix + ".fms")
               for suffix in ("", "_test") for name in ("cnf", "rup", "cdcl")],
    "ir": [*ir_lib, *sorted(ir.glob("*_test.fms")),
           Path(__file__).resolve().parent / "notes/ir/blocked_test.fms"],
    "frame": [*ir_lib, *frame_lib, frame / "frame_test.fms"],
    "eval": [*ir_lib, ("notest", mir / "softfloat/softfloat.fms"),
             *(ev / f for f in ("types.fms", "memory.fms", "fiber.fms", "run.fms", "eval_test.fms"))],
    "opt": [*ir_lib, *(opt / f for f in ("types.fms", "inline.fms", "egraph.fms", "andersen.fms", "bce.fms", "opt.fms", "opt_test.fms"))],
    "x64": [*ir_lib, *frame_lib,
            *(x64 / f for f in ("types.fms", "minst.fms", "elf.fms", "types_test.fms", "minst_test.fms", "elf_test.fms"))],
    "highmir0": [*ir_lib, *hm_core, hm / "a_highmir0_test.fms"],
    "highmir1": [*ir_lib, *hm_core,
                 *(hm / f for f in ("effect.fms", "text.fms", "parse.fms", "validate.fms", "b_highmir1_test.fms"))],
    "highmir2": [*ir_lib, ("notest", mir / "softfloat/softfloat.fms"),
                 *(ev / f for f in ("types.fms", "memory.fms", "fiber.fms", "run.fms")),
                 *hm_all, hm / "c_lower_test.fms"],
    "x64_e2e": [*x64_lib, *hm_all, x64 / "loops.fms", x64 / "memory.fms", x64 / "x64_e2e_test.fms"],
    "effects": [mir / "effects/effects_test.fms", ("nomain", hello_fms)],
    "datalog": [mir / "datalog/datalog_test.fms"],
    "stream": [mir / "stream/stream_test.fms"],
    "store": [*ir_lib, ("notest", mir / "blake3/blake3.fms"), *hm_core,
              *(hm / f for f in ("effect.fms", "text.fms", "parse.fms", "validate.fms")),
              *(mir / "store" / f for f in ("identity.fms", "store.fms", "store_test.fms"))],
    "cont": [mir / "cont/cont_test.fms"],
    "verify": [*ir_lib, *hm_core,
               *(hm / f for f in ("effect.fms", "text.fms", "parse.fms", "validate.fms")),
               *(mir / "verify" / f for f in ("verify.fms", "verify_test.fms"))],
    "dyn": [mir / "std/linux/syscall.fms", x64 / "dyn_test.fms"],
    "spirv": [*ir_lib, *hm_all, root / "fcodegen/spirv/spirv.fms", root / "fcodegen/spirv/spirv_test.fms"],
    "pe": [*x64_lib, *hm_all, x64 / "pe_test.fms"],
    "tetris": [root / "tetris/fms" / f for f in ("effects.fms", "game.fms", "font.fms", "render.fms", "app.fms", "tetris_test.fms")],
}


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


def strip_forms(text, prefixes):
    out, skip, depth = [], False, 0
    for line in text.splitlines():
        if not skip and any(line.startswith(p) for p in prefixes):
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


def read_part(item):
    if isinstance(item, tuple):
        kind, path = item
        body = path.read_text()
        if kind == "notest":
            body = strip_forms(body, ("func @test.", "(func @test."))
        elif kind == "nomain":
            body = strip_forms(body, ("(func @main",))
    else:
        path = item
        body = path.read_text()
    try:
        rel = path.resolve().relative_to(root)
    except ValueError:
        rel = path
    return f"; #file {rel}\n" + body


def compile_k1(compiler_bin, src_bytes, out_path, timeout=30):
    res = subprocess.run([str(compiler_bin)], input=src_bytes, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    if res.returncode != 0 or len(res.stdout) < 512:
        return res.returncode, len(res.stdout), b""
    out_path.write_bytes(res.stdout)
    os.chmod(out_path, 0o755)
    return 0, len(res.stdout), res.stdout


def check_html_paths(compiler):
    import resource
    import signal

    def limit_file():
        signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
        resource.setrlimit(resource.RLIMIT_FSIZE, (128, 128))

    payload = '</script><script>alert("Ω")</script>&'
    src = f"; #file {payload}\n(func @main {{:ret u8}} (ret 0))\n".encode()
    with tempfile.TemporaryDirectory() as work:
        def run(*args, limit=False):
            return subprocess.run([str(compiler), *args], input=src, cwd=work, capture_output=True,
                                  timeout=15, preexec_fn=limit_file if limit else None)

        baseline = run()
        path = Path(work) / "тест = 1.html"
        opt = "--report-html=" + path.name
        html = run(opt)
        if baseline.returncode or html.returncode or html.stdout != baseline.stdout or html.stderr:
            raise SystemExit("HTML-only mode changed stdout or stderr")
        original = path.read_text()
        if payload in original or payload.encode().hex() not in original or original.count("</script>") != 2:
            raise SystemExit("HTML source injection or lost input")
        (Path(work) / "link").symlink_to(path)
        for args in [("--report-html",), ("--report-html=",), (opt, opt), ("--report-html=" + "a"*4096,)]:
            p = run(*args)
            if p.returncode != 5 or not p.stderr:
                raise SystemExit("invalid HTML option accepted")
        for dest in [path.name, "link", ".", "missing/out", "/dev/full", "short"]:
            p = run("--report-html=" + dest, limit=dest == "short")
            if p.returncode != 6 or not p.stderr or p.stdout != baseline.stdout:
                raise SystemExit(f"HTML write failure mishandled for {dest}: {p.returncode}")
        if path.read_text() != original or (Path(work) / "short").exists():
            raise SystemExit("HTML destination clobbered or partial output left behind")
        print("HTML: paths, escaping, short write and stdout PASS", flush=True)


def mmap_length(binary):
    # Decode the Linux bootstrap at e_entry through its PT_LOAD mapping.
    entry, phoff = struct.unpack_from("<QQ", binary, 24)
    entsize, count = struct.unpack_from("<HH", binary, 54)
    for i in range(count):
        kind, _, off, base, _, size = struct.unpack_from("<IIQQQQ", binary, phoff + entsize * i)
        if kind == 1 and base <= entry < base + size:
            pc = off + entry - base
            if binary[pc:pc+7] != bytes.fromhex("48 31 ed 31 ff 48 be"):
                raise SystemExit("unexpected Linux mmap bootstrap")
            return struct.unpack_from("<Q", binary, pc + 7)[0]
    raise SystemExit("missing entry load segment")


def read_memory(page, lines, binary):
    raw = page.split("<script type=application/json id=memory>", 1)[1].split("</script>", 1)[0]
    data = json.loads(raw)
    status, why, total, ro, link, rw, runtime, bump, headers, owner, file, line, site, layout_type, reserve, loops = data[-1]
    result = dict(pair.split("=", 1) for row in lines[:2] for pair in row.split() if "=" in pair)
    text_loops = [dict(pair.split("=", 1) for pair in line.split() if "=" in pair)
                  for line in lines if line.startswith("loop_block=")]
    if len(loops) != len(text_loops):
        raise SystemExit("HTML and text loop counts disagree")
    for (bid, fid, each, hdr, visits, _, _, upper), row in zip(loops, text_loops):
        if ([bid, fid, each, hdr] != [int(row[k]) for k in ("loop_block", "fn", "bump_per_visit", "headers_per_visit")]
                or row["visit_kind"] != ("unknown" if visits is None else "upper" if upper else "exact")
                or row["visits"] != ("Unknown" if visits is None else str(visits))):
            raise SystemExit("HTML and text loop evidence disagree")
    result["loops"] = loops
    state = bytes.fromhex(status).decode()
    reason = bytes.fromhex(why).decode()
    if (result["total_ram"] != state or result.get("reason", "proven") != reason
            or [ro, link, rw, runtime] != [int(result[k]) for k in ("rodata", "link_data", "zero_globals", "runtime")]
            or runtime != 4096 or state not in ("Bounded", "Unknown", "Refused")):
        raise SystemExit("HTML and text application bounds disagree")
    policy = "proven" if state == "Bounded" else "fallback-unproven"
    expected = ((runtime + rw + bump + 4095) & ~4095) if state == "Bounded" else (64 << 20 if data[1] else 4 << 30)
    if (reserve != expected or reserve != int(result["arena_reserve"]) or result["arena_policy"] != policy
            or (not data[1] and mmap_length(binary) != reserve)):
        raise SystemExit("incorrect arena immediate, policy or report")
    if state == "Bounded":
        stack = int(next(tok.split("=")[1] for tok in lines[3].split() if tok.startswith("stack_bytes=")))
        if (total != int(result["total_bytes"]) or bump != int(result["bump"])
                or headers != int(result["headers_in_bump"]) or not 0 <= headers <= bump
                or total != ro + link + rw + runtime + bump + stack):
            raise SystemExit("application components do not add up")
    elif (total is not None or bump is not None or headers is not None or "total_bytes" in result
          or "at" not in result or (owner and int(result["fn"]) != owner - 1)
          or (layout_type and int(result["high_type"]) != layout_type)
          or (site and int(result["inst"]) != site - 1) or (line and not result["at"].endswith(f":{line}"))):
        raise SystemExit("missing application witness or spurious numeric bound")
    return data[:-1], result


def check_application(compiler):
    import resource

    def restrict_address_space():
        resource.setrlimit(resource.RLIMIT_AS, (8 << 20, 8 << 20))

    def probe(src, state="Bounded", reason="proven", exit_code=None, limit=False, forever=False):
        with tempfile.TemporaryDirectory() as work:
            page = Path(work) / "app.html"
            res = subprocess.run([compiler, "--report-html=" + str(page), "--mem-report"],
                                 input=src.encode(), capture_output=True, check=True, timeout=15)
            plain = subprocess.run([compiler], input=src.encode(), capture_output=True, check=True, timeout=15)
            if plain.stdout != res.stdout or plain.stderr:
                raise SystemExit("reports changed compilation")
            lines = res.stderr.decode().splitlines()
            data, row = read_memory(page.read_text(), lines, res.stdout)
            if "(new_slice 9000 9000)" in src and (not any(a[4] == 9000 for a in data[9])
                    or not any(" bytes=9000 " in line for line in lines)):
                raise SystemExit("constant large allocation missing from site list")
            if exit_code is not None or forever:
                exe = Path(work) / "probe"
                exe.write_bytes(plain.stdout)
                exe.chmod(0o700)
                if forever:
                    try:
                        subprocess.run([exe], capture_output=True, timeout=0.1, preexec_fn=restrict_address_space)
                    except subprocess.TimeoutExpired:
                        return row
                    raise SystemExit("expected endless nonallocating loop to keep running")
                run = subprocess.run([exe], capture_output=True, timeout=5,
                                     preexec_fn=restrict_address_space if limit else None)
                if run.returncode != exit_code:
                    raise SystemExit(f"arena executable returned {run.returncode}, expected {exit_code}")
            if row["total_ram"] != state or row.get("reason", "proven") != reason:
                raise SystemExit(f"unexpected application proof {row} for {src}")
            return row

    def reject(src, reason):
        with tempfile.TemporaryDirectory() as work:
            page = Path(work) / "bad.html"
            for flags in ([], ["--mem-report", f"--report-html={page}"]):
                res = subprocess.run([compiler, *flags], input=("; #file overflow.fms\n" + src).encode(), capture_output=True, timeout=15)
                if (res.returncode != 7 or res.stdout or page.exists() or b"total_ram=Refused" not in res.stderr
                        or reason.encode() not in res.stderr or b" at=overflow.fms:1" not in res.stderr):
                    raise SystemExit(f"unsafe allocation not refused cleanly: {res.stderr!r}")

    empty = "(func @main {:ret u8} (ret 0))"
    if probe(empty, exit_code=0, limit=True)["total_bytes"] != "4112" or probe("(global @a u8) " + empty)["total_bytes"] != "4120":
        raise SystemExit("expected 4096 runtime + 16 stack + optionally 8 aligned global bytes")
    start = "(func @main {:ret u8 :effects [Alloc State]} "
    read = "(ret (load (addr x [0]))))"
    literal = probe(start + '(let x (slice u8) (bytes_of (text "abc"))) ' + read)
    if (literal["rodata"], literal["bump"], literal["headers_in_bump"]) != ("8", "16", "16"):
        raise SystemExit("literal storage or hidden header missing")
    local = probe(start + "(let x (slice u8) (new_slice 9 9)) (store (addr x [0]) 42) " + read, exit_code=42, limit=True)
    if local["bump"] != "0" or local["headers_in_bump"] != "0":
        raise SystemExit(f"expected local buffer and fat header promoted to stack: {local}")
    helper = ("(func @mk {:params [[n usize]] :ret (slice u8) :effects [Alloc State]} "
              "(if (= n 0) (do (ret (new_slice 1 1)))) (ret (new_slice 9 9))) ")
    calls = start + "(let x (slice u8) (call @mk 9)) "
    once = probe(helper + calls + read, exit_code=0)
    twice = probe(helper + calls + "(let y (slice u8) (call @mk 9)) "
                  "(ret (add.wrap (load (addr x [0])) (load (addr y [0])))))", exit_code=0)
    # Forward branch sum: align8(1) + align8(9) = 24 B per invocation (fat headers sret-promoted to caller stack).
    if once["bump"] != "24" or twice["bump"] != "48" or twice["headers_in_bump"] != "0":
        raise SystemExit(f"direct call multiplicity lost: once={once} twice={twice}")
    probe(helper.replace("9 9", "n n") + calls + read, "Unknown", "dynamic-bump-count")
    # Iteration-local small slice in a loop promotes both buffer and fat header to stack (0 B bump).
    local_loop = (start + "(loop [[i u32 0]] (if (>= i 3) (do (break))) "
                  "(let x (slice u8) (new_slice 9 9)) (store (addr x [0]) 42) "
                  "(next (add.wrap i 1))) (ret 0))")
    row = probe(local_loop, exit_code=0, limit=True)
    if row["bump"] != "0" or row["arena_reserve"] != "4096" or row["loops"]:
        raise SystemExit(f"expected iteration-local loop slice promoted to stack: {row}")
    # Phase 2.8 positive: 1000-iter loop calling sret struct & slice callees -> 0 B bump, 4096 B mmap, RLIMIT_AS.
    sret_loop = (
        "(type @P28Pair (struct [a u64] [b u64])) "
        "(type @P28Buf (struct [data (array u8 8)])) "
        "(global @p28_buf @P28Buf) "
        "(func @p28_mk {:params [[x u64]] :ret @P28Pair} (ret (make x (add.wrap x 1)))) "
        "(func @p28_view {:params [[b (ptr @P28Buf)] [off usize]] :ret (slice u8) :effects [State]} "
        "(if (>= off 8) (do (ret (slice (addr b .data) 0 0 0)))) (ret (slice (addr b .data) off 8 8))) "
        + start
        + "(let g (ptr @P28Buf) (var_addr @p28_buf)) (store (addr g .data [0]) 1) "
        + "(let sum u64 (loop [[i u64 0] [acc u64 0]] (if (>= i 1000) (do (break acc))) "
        + "(let p @P28Pair (call @p28_mk i)) "
        + "(let v (slice u8) (call @p28_view g 0)) "
        + "(let inc u64 (add.wrap (sub.wrap (field p .b) (field p .a)) (convert.wrap (load (addr v [0]))))) "
        + "(next (add.wrap i 1) (add.wrap acc inc)))) "
        + "(ret (if (= sum 2000) (do (yield 42)) (do (yield 1)))))"
    )
    row = probe(sret_loop, exit_code=42, limit=True)
    if row["bump"] != "0" or row["headers_in_bump"] != "0" or row["arena_reserve"] != "8192" or row["loops"]:
        raise SystemExit(f"expected 0 B bump for 1000-iter sret struct+slice loop: {row}")
    # Pure 1000-iter sret struct loop (no globals) -> 0 B bump AND minimal 4096 B mmap reserve under RLIMIT_AS.
    sret_min = (
        "(type @P28Pair (struct [a u64] [b u64])) "
        "(func @p28_mk {:params [[x u64]] :ret @P28Pair} (ret (make x (add.wrap x 1)))) "
        "(func @main {:ret u8} "
        "(let sum u64 (loop [[i u64 0] [acc u64 0]] (if (>= i 1000) (do (break acc))) "
        "(let p @P28Pair (call @p28_mk i)) "
        "(next (add.wrap i 1) (add.wrap acc (sub.wrap (field p .b) (field p .a)))))) "
        "(ret (if (= sum 1000) (do (yield 42)) (do (yield 1)))))"
    )
    row = probe(sret_min, exit_code=42, limit=True)
    if row["bump"] != "0" or row["arena_reserve"] != "4096" or row["loops"]:
        raise SystemExit(f"expected 0 B bump and 4096 B mmap for 1000-iter sret loop: {row}")
    # Phase 2.8 negative 1: loop storing (new) pointers into an array ptrs[i]=p MUST NOT promote to shared stack slot.
    alias_arr_loop = (
        start
        + "(let ptrs (ptr (array (ptr u64) 4)) (new)) "
        + "(loop [[i usize 0]] (if (>= i 3) (do (break))) "
        + "(let p (ptr u64) (new)) (store p (add.wrap (convert.wrap i) 10)) "
        + "(store (addr ptrs [i]) p) (next (add.wrap i 1))) "
        + "(let a u64 (load (load (addr ptrs [0])))) "
        + "(let b u64 (load (load (addr ptrs [1])))) "
        + "(let c u64 (load (load (addr ptrs [2])))) "
        + "(if (= a b) (do (ret 99))) "
        + "(ret (convert.wrap (add.wrap a (add.wrap b c)))))"
    )
    row = probe(alias_arr_loop, exit_code=33, limit=True)
    if int(row["bump"]) < 24:
        raise SystemExit(f"loop array-aliased alloc was unsafely promoted: {row}")
    # Phase 2.8 negative 2: loop carrying a pointer to local (new) to the next iteration MUST NOT promote to shared stack slot.
    carry_ptr_loop = (
        start
        + "(let initp (ptr u64) (new)) (store initp 0) "
        + "(let tot u64 (loop [[i u64 0] [prev (ptr u64) initp] [acc u64 0]] "
        + "(if (>= i 3) (do (break acc))) "
        + "(let cur (ptr u64) (new)) (store cur (add.wrap i 20)) "
        + "(let pv u64 (load prev)) "
        + "(next (add.wrap i 1) cur (add.wrap acc pv)))) "
        + "(ret (convert.wrap tot)))"
    )
    row = probe(carry_ptr_loop, exit_code=41, limit=True)
    if int(row["bump"]) < 24:
        raise SystemExit(f"loop-carried pointer alloc was unsafely promoted: {row}")
    # Every visit requests 4104 B (> AndMaxAllocBytes=4096 -> stays on R15 bump; fat header is stack-promoted).
    loop = (start + "(loop [[i u32 0]] (if (>= i 3) (do (break))) "
            "(let x (slice u8) (new_slice 4104 4104)) (store (addr x [0]) 42) "
            "(next (add.wrap i 1))) (ret 0))")
    for n in (0, 1, 3):
        row = probe(loop.replace("i 3", f"i {n}"), exit_code=0)
        if any(x[7] for x in row["loops"]) or int(row["bump"]) != n * 4104 or [x[2:5] for x in row["loops"]] != [[4104, 0, n]]:
            raise SystemExit(f"incorrect loop visit count: {row}")
    stepped = loop.replace("u32 0", "usize 2").replace("i 3", "i 11").replace("i 1)", "i 4)")
    if probe(stepped, exit_code=0)["bump"] != "12312":
        raise SystemExit("expected three steps with overshoot")
    multi = loop.replace("i 3", "i 4").replace("4104 4104", "9000 9000").replace("x [0]", "x [8999]")
    if probe(multi, exit_code=0, limit=True)["arena_reserve"] != "40960":
        raise SystemExit("multi-page loop reservation")
    for early in (multi.replace("(let x", "(if (= i 1) (do (break))) (let x"),
                  multi.replace("(next", "(if (= i 2) (do (break))) (next")):
        row = probe(early, exit_code=0, limit=True)
        if row["arena_reserve"] != "40960" or [(x[4], x[7]) for x in row["loops"]] != [(4, 1)]:
            raise SystemExit("early exit requires a four-visit upper bound")
    called = helper + loop.replace("(new_slice 4104 4104)", "(call @mk 9)")
    row = probe(called, exit_code=0)
    if row["bump"] != "72" or row["headers_in_bump"] != "0":
        raise SystemExit(f"callee or its headers charged incorrectly: {row}")
    init = "(let init (slice u8) (new_slice 5000 5000)) (store (addr init [4999]) 42) "
    finish = "(ret (load (addr init [4999])))"
    for src in (loop.replace("(loop", init + "(loop").replace("(ret 0)", finish),
                loop.replace("(ret 0)", init + finish)):
        if probe(src, exit_code=42)["bump"] != "17312":
            raise SystemExit("one-shot block was scaled with the loop")
    guard = '(let tag (slice u8) (bytes_of (text "abc"))) (store (addr init [0]) (load (addr tag [0]))) '
    row = probe(loop.replace("(loop", init + "(loop").replace("(if (>=", guard + "(if (>="), exit_code=0)
    if row["bump"] != "17376" or sorted(x[4] for x in row["loops"]) != [3, 4]:
        raise SystemExit(f"final guard visit not charged: {row}")
    infinite = start + init + "(loop [] (next)) (ret 0))"
    if probe(infinite, forever=True)["bump"] != "5000":
        raise SystemExit("one-time initialization of a nonallocating endless loop")
    nested = (loop.replace("(let x", "(loop [[j u32 0]] (if (>= j 2) (do (break))) (let x")
                  .replace("(next (add.wrap i", "(next (add.wrap j 1))) (next (add.wrap i"))
    row = probe(nested, exit_code=0, limit=True)
    if row["bump"] != "24624" or row["headers_in_bump"] != "0" or row["arena_reserve"] != "32768":
        raise SystemExit(f"nested bounded loop proof mismatch: {row}")
    # Multi-latch loop (2 paths to next iteration with proven positive steps) and multi-carry loop:
    two_latch = (start + "(loop [[i u32 0] [acc u32 0]] (if (>= i 4) (do (break))) "
                 "(let x (slice u8) (new_slice 4104 4104)) (store (addr x [0]) 42) "
                 "(if (= acc 0) (do (next (add.wrap i 1) 1)) (do (next (add.wrap i 1) 0)))) (ret 0))")
    row = probe(two_latch, exit_code=0, limit=True)
    if row["bump"] != "16416" or [(x[4], x[7]) for x in row["loops"]] != [(4, 1)]:
        raise SystemExit(f"multi-latch loop proof mismatch: {row}")
    # Multi-latch with asymmetric positive steps (min=1, max=2): upper bound 4 visits, no wrap.
    asym_latch = two_latch.replace("(next (add.wrap i 1) 0)", "(next (add.wrap i 2) 0)")
    row = probe(asym_latch, exit_code=0, limit=True)
    if row["bump"] != "16416" or [(x[4], x[7]) for x in row["loops"]] != [(4, 1)]:
        raise SystemExit(f"asymmetric multi-latch loop proof mismatch: {row}")
    # Preceding bounded loop with monotone-nonincreasing carry variable bounding a follow-up loop:
    carry_bound = (start + "(loop [[s u32 0] [w i32 3]] (if (>= s 3) (do "
                   "(loop [[r i32 0]] (if (> r w) (do (break))) "
                   "(let x (slice u8) (new_slice 4104 4104)) (store (addr x [0]) 42) (next (add.wrap r 1))) (break))) "
                   "(if (= s 1) (do (next (add.wrap s 1) w)) (do (next (add.wrap s 1) (sub.wrap w 1))))) (ret 0))")
    row = probe(carry_bound, exit_code=0, limit=True)
    if row["bump"] != "16416" or [(x[4], x[7]) for x in row["loops"]] != [(4, 1)]:
        raise SystemExit(f"carry-bounded loop proof mismatch: {row}")
    for bad in (
        loop.replace("i 1)", "i 0)"),
        loop.replace("u32 0", "u32 4294967294").replace("i 3", "i 4294967295").replace("i 1)", "i 2)"),
        loop.replace("u32 0", "i32 2147483646").replace("i 3", "i 2147483647").replace("i 1)", "i 2)"),
        loop.replace("(next", "(if (= i 1) (do (next i))) (next"),
        loop.replace("(loop", init + "(loop").replace("i 3", "i (convert.wrap (load (addr init [4999])))"),
        loop.replace("i 1", "i (convert.wrap (load (addr x [0])))"),
        # Unbounded inner loop inside bounded outer loop must stay Unknown
        loop.replace("(let x", "(loop [[j u32 0]] (if (>= j (convert.wrap (load (addr init [0])))) (do (break))) (let x")
            .replace("(loop [[i", init + "(loop [[i")
            .replace("(next (add.wrap i", "(next (add.wrap j 1))) (next (add.wrap i"),
        # Multi-latch where one latch wraps u32 must stay Unknown
        two_latch.replace("(next (add.wrap i 1) 0)", "(next (add.wrap i 4294967295) 0)"),
        # Carry variable that INCREASES (not monotone-nonincreasing) must stay Unknown
        carry_bound.replace("(sub.wrap w 1)", "(add.wrap w 1)"),
    ):
        probe(bad, "Unknown", "loop-bump-multiplicity")
    # Two mutually exclusive 1.2 GB requests do not prove a capacity violation.
    probe(called.replace("1 1)", "1200000000 1200000000)").replace("9 9)", "1200000000 1200000000)"),
          "Unknown", "analysis-range-limit")
    probe(loop.replace("i 3", "i 200000000"), "Unknown", "analysis-range-limit")
    print("Loop costs: visits, calls, headers, one-shot blocks, mmap and negative cases PASS", flush=True)
    probe("(func @main {:ret u8} (ret (call @main)))", "Unknown", "unbounded-recursion")
    probe(start + "(let x (slice u8) (new_slice 1 2147483648)) " + read, "Unknown", "analysis-range-limit")
    big = start + "(let x (slice u8) (new_slice 9000 9000)) (store (addr x [8999]) 42) (ret (load (addr x [8999]))))"
    if probe(big, exit_code=42, limit=True)["arena_reserve"] != "16384":
        raise SystemExit("wrong multi-page reserve")
    probe(big.replace("9000", "16777216"), exit_code=125, limit=True)
    double = helper.replace("9 9", "9000 9000") + calls + (
        "(let y (slice u8) (call @mk 9)) (store (addr x [8999]) 18) (store (addr y [8999]) 24) "
        "(ret (add.wrap (load (addr x [8999])) (load (addr y [8999])))))")
    if probe(double, exit_code=42)["arena_reserve"] != "24576":
        raise SystemExit("multiple calls need two buffers")
    roots = big.replace("@main", "@test.NAME").replace(" 42)", " 0)")
    if probe(roots.replace("NAME", "a") + " " + roots.replace("NAME", "b"), exit_code=0)["arena_reserve"] != "16384":
        raise SystemExit("independent test roots must reuse arena pages")
    # Keep the capacity visible to the static memory planner, even for
    # signed literals and large aggregates that overflow a 32-bit product.
    for setup in ("(let x (slice u8) (new_slice 0 18446744073709551615))",
                  "(let c i64 2305843009213693952) (let x (slice u64) (new_slice 0 c))",
                  "(let x (slice (array u8 2147483649)) (new_slice 2 2))"):
        reject(start + setup + " (ret 0))", "arena-capacity-exceeded")
    reject(start + "(let x (slice u8) (new_slice 1 4294963208)) " + read, "arena-capacity-exceeded")
    reject(start + "(let x (slice u64) (new_slice 1 2305843009213693953)) "
           "(ret (convert.wrap (load (addr x [0])))))", "arena-capacity-exceeded")
    reject(start + "(let x (ptr (array u8 2147483648)) (new)) " + read, "signed-bump-immediate-overflow")
    reject(start + "(let x (slice u8) (new_slice 1 2147483648)) (let y (slice u8) (new_slice 1 2147483648)) "
           "(ret (add.wrap (load (addr x [0])) (load (addr y [0])))))", "arena-capacity-exceeded")
    probe("; target: windows-x64\n" + empty, "Unknown", "extern-no-contract")
    reject(start + "(let x (ptr (array u64 536870913)) (new)) (ret (convert.wrap (load (addr x [0])))))",
           "layout-overflow")
    probe("(func @main {:ret u8 :effects [Unsafe]} (let n i64 (syscall 39)) (ret (convert.wrap n)))",
          "Unknown", "syscall-no-contract")
    test = '(func @test.NAME {:ret u8 :effects [State]} (let x (slice u8) (bytes_of (text "abc"))) ' + read
    test = test.replace("(ret (load (addr x [0])))", "(ret (sub.wrap (load (addr x [0])) 97))")
    if probe(test.replace("NAME", "a") + " " + test.replace("NAME", "b"), exit_code=0)["bump"] != "16":
        raise SystemExit("test runner failed to account for R15 reset")
    print("Linux mmap: entry immediate, page rounding, execution, failure and refusal PASS", flush=True)
    print("Application bounds: static, frames, headers, call counts and negative cases PASS", flush=True)


def check_mem_report(compiler, src, binary, label):
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "memory.html"
        args = ["--mem-report", f"--report-html={report}"]
        if label == "cont":
            args.reverse()
        result = subprocess.run([str(compiler), *args], input=src, capture_output=True, timeout=60)
        page = report.read_text()
    data, proof = read_memory(page, result.stderr.decode().splitlines(), result.stdout)
    source, win, reason, peak, via, overflow, paths, funcs, sites, allocs, effects = data
    if bytes.fromhex(source) != src or win != (label == "tetris-windows") or overflow:
        raise SystemExit(f"{label}: HTML source or platform mismatch")
    if result.returncode or result.stdout != binary:
        raise SystemExit(f"{label}: --mem-report changed the executable or failed")
    lines = result.stderr.decode().splitlines()
    if proof["total_ram"] != "Unknown" or (label == "cont" and proof["reason"] != "fiber-lifetime-unproven"):
        raise SystemExit(f"{label}: unexpected application proof")
    if label == "K1b" or label.startswith("tetris-"):
        loops = proof["loops"]
        loop_fns = {bytes.fromhex(funcs[f][0]).decode() for _, f, *_ in loops}
        if label == "K1b":
            if "ir.StrPool.Intern" in loop_fns:
                raise SystemExit(f"{label}: ir.StrPool.Intern should have 0 B loop bump after Phase 2.8")
        else:
            hot = {"tetris.fits", "tetris.lockAndClear", "tetris.ghostY", "tetris.rotate"}
            if hot & loop_fns:
                raise SystemExit(f"{label}: Tetris hot loops should have 0 B loop bump after Phase 2.8: {hot & loop_fns}")
        unknown = sum(x[4] is None for x in loops)
        upper = sum(x[7] for x in loops)
        table = next((line for line in lines if line.startswith("cost_table ")), "cost_table none")
        print(f"{label} loops: upper={upper} exact={len(loops)-unknown-upper} unknown={unknown} {table}", flush=True)
    roots = [row for row in lines if row.startswith("root ")]
    rows = [row for row in lines if row.startswith(("root ", "fn="))]
    if len(rows) != sum(len(f) >= 12 for f in funcs) or len(allocs) != sum(row.startswith("alloc=") for row in lines):
        raise SystemExit(f"{label}: HTML live graph differs from text")
    for row in rows:
        rec = dict(item.split("=", 1) for item in row.split() if "=" in item)
        f = funcs[int(rec["fn"])]
        if (bytes.fromhex(f[0]).decode() != rec["name"] or f[7] != int(rec["frame"])
                or f[11] != int(rec.get("via", -1)) + 1 or (not f[9] and f[10] != int(rec["stack_bytes"]))):
            raise SystemExit(f"{label}: HTML frame mismatch at {row}")
    if not roots:
        raise SystemExit(f"{label}: no executable roots")
    if label == "cont":
        fibers = [dict(pair.split("=", 1) for pair in line.split()[1:]) for line in lines if line.startswith("fiber ")]
        if b"@cont.Step".hex() not in effects:
            raise SystemExit("HTML missing user effects")
        if [s[4] for s in sites] != [int(row["reserved"]) for row in fibers]:
            raise SystemExit("HTML fiber reservations differ from text")
        sized = [row for row in fibers if row["status"] == "Fits"]
        unknown = [row for row in fibers if row["status"] == "Unknown"]
        if len(sized) < 2 or not unknown:
            raise SystemExit(f"{label}: expected both bounded and unknown continuations")
        for row in sized:
            size, need = int(row["reserved"]), int(row["stack_bytes"])
            if size % 16 or not need + 31 <= size < 65536:
                raise SystemExit(f"{label}: invalid fiber stack {row}")
        if any(row.get("reserved") != "65536" or not row.get("reason") for row in unknown):
            raise SystemExit(f"{label}: unknown fiber must retain the original stack")
    else:
        if not any("status=Unknown reason=" in row for row in roots):
            raise SystemExit(f"{label}: unexpected whole-entry proof")
        if label.startswith("tetris") and not any("reason=extern-no-contract" in row for row in lines):
            raise SystemExit(f"{label}: missing external call diagnostics")
    bounded = sum("status=Bounded" in line for line in lines)
    print(f"{label}: --mem-report + HTML PASS ({bounded} bounded functions, stdout identical)", flush=True)


t_start = time.time()
zig = zig_cmd()
ensure_fms2zig(zig)
opt_flags = os.environ.get("FMS_ZIG_OPT", "").split()

with tempfile.TemporaryDirectory(dir=Path.cwd()) as scratch:
    scratch_dir = Path(scratch)

    # 1. Bootstrap K1a ONCE via fms2zig + Zig 0.17.1, then K1a -> K1b == K1c (fixed point!)
    k1a_src = scratch_dir / "compiler.fms"
    k1a_zig = scratch_dir / "k1a.zig"
    k1a_bin = scratch_dir / "k1a"
    common = "\n".join(read_part(f) for f in [*x64_lib, *hm_all, x64 / "k1a_driver.fms", x64 / "loops.fms", x64 / "memory.fms", x64 / "mem_report.fms"])
    # The frozen stage-0 bridge calls a zero-argument entry. Native ELF receives argc/argv.
    k1a_src.write_text(common + "\n" + read_part(x64 / "bootstrap_main.fms"))
    native = ("html_report.fms", "k1_main.fms")
    compiler_bytes = (common + "\n" + "\n".join(read_part(x64 / f) for f in native)).encode()

    subprocess.run([str(fms2zig_bin), "build", str(k1a_src), "-o", str(k1a_zig)], check=True)
    subprocess.run([*zig, "build-exe", *opt_flags, str(k1a_zig), f"-femit-bin={k1a_bin}"], check=True)

    k1b_bin = scratch_dir / "k1b"
    rc_b, sz_b, bytes_b = compile_k1(k1a_bin, compiler_bytes, k1b_bin, timeout=60)
    if rc_b != 0:
        raise SystemExit(f"K1a -> K1b failed: rc={rc_b}, bytes={sz_b}")
    sha_k1b = hashlib.sha256(bytes_b).hexdigest()

    k1c_bin = scratch_dir / "k1c"
    rc_c, sz_c, bytes_c = compile_k1(k1b_bin, compiler_bytes, k1c_bin, timeout=60)
    if rc_c != 0:
        raise SystemExit(f"K1b -> K1c failed: rc={rc_c}, bytes={sz_c}")
    sha_k1c = hashlib.sha256(bytes_c).hexdigest()
    if sha_k1b != sha_k1c:
        raise SystemExit(f"K1 fixed-point mismatch: sha256(K1b)={sha_k1b} != sha256(K1c)={sha_k1c}")
    print(f"K1 fixed-point: K1a -> K1b == K1c PASS (bytes={sz_b}, sha256={sha_k1b})", flush=True)

    check_html_paths(k1b_bin)
    check_application(k1b_bin)
    check_mem_report(k1b_bin, compiler_bytes, bytes_b, "K1b")
    # Phase 3.1: Verify K1b self-compilation is byte-for-byte identical across forward/reverse/evenodd codegen schedules.
    for order in ("reverse", "evenodd"):
        r_ord = subprocess.run([str(k1b_bin), f"--codegen-order={order}"], input=compiler_bytes, capture_output=True, timeout=60)
        if r_ord.returncode != 0 or r_ord.stdout != bytes_b:
            raise SystemExit(f"K1b codegen-order={order} diverged from forward (rc={r_ord.returncode}, bytes={len(r_ord.stdout)} vs {len(bytes_b)})")
    print(f"K1b codegen order independence: forward == reverse == evenodd PASS (sha256={sha_k1b})", flush=True)
    # Phase 3.2: Multi-threaded Linux OS threads (--jobs=2, --jobs=4 x5 stress, --jobs=4 --mem-report, invalid --jobs refusal).
    for bad_jobs in ("--jobs=0", "--jobs=9", "--jobs=x"):
        rb = subprocess.run([str(k1b_bin), bad_jobs], input=b"(func @main {:ret u8} (ret 0))", capture_output=True, timeout=15)
        if rb.returncode != 5 or rb.stdout:
            raise SystemExit(f"invalid {bad_jobs} not refused cleanly: rc={rb.returncode}")
    for j in (2, 4):
        reps = 5 if j == 4 else 1
        for rep in range(reps):
            rj = subprocess.run([str(k1b_bin), f"--jobs={j}"], input=compiler_bytes, capture_output=True, timeout=60)
            if rj.returncode != 0 or rj.stdout != bytes_b:
                raise SystemExit(f"K1b --jobs={j} rep={rep} diverged from --jobs=1 (rc={rj.returncode}, bytes={len(rj.stdout)} vs {len(bytes_b)})")
    rm4 = subprocess.run([str(k1b_bin), "--jobs=4", "--mem-report"], input=compiler_bytes, capture_output=True, timeout=60)
    if rm4.returncode != 0 or rm4.stdout != bytes_b or b"total_ram=" not in rm4.stderr:
        raise SystemExit(f"K1b --jobs=4 --mem-report mismatch (rc={rm4.returncode})")
    print(f"K1b multi-threaded codegen: --jobs=1 == --jobs=2 == --jobs=4 (5x) + --mem-report PASS (sha256={sha_k1b})", flush=True)
    # Phase 3.3: M:N Work-Stealing CPU benchmark (M=16 tasks on N=1 vs N=4 OS threads -> identical hash + real speedup).
    t_ws1 = time.perf_counter()
    r_ws1 = subprocess.run([str(k1b_bin), "--bench-ws=1"], capture_output=True, timeout=30)
    dt_ws1 = (time.perf_counter() - t_ws1) * 1000
    t_ws4 = time.perf_counter()
    r_ws4 = subprocess.run([str(k1b_bin), "--bench-ws=4"], capture_output=True, timeout=30)
    dt_ws4 = (time.perf_counter() - t_ws4) * 1000
    if r_ws1.returncode != 0 or r_ws4.returncode != 0 or r_ws1.stdout != r_ws4.stdout or len(r_ws1.stdout.strip()) != 16:
        raise SystemExit(f"M:N work-stealing bench mismatch: rc1={r_ws1.returncode} rc4={r_ws4.returncode} out1={r_ws1.stdout!r} out4={r_ws4.stdout!r}")
    if dt_ws4 >= dt_ws1 * 0.75:
        raise SystemExit(f"M:N work-stealing expected speedup on 4 threads: N=1 {dt_ws1:.1f}ms vs N=4 {dt_ws4:.1f}ms")
    print(f"M:N work-stealing (M=16): N=1 {dt_ws1:.1f}ms -> N=4 {dt_ws4:.1f}ms ({dt_ws1/dt_ws4:.2f}x speedup, hash={r_ws1.stdout.decode().strip()}) PASS", flush=True)

    # 2. Compile & run ALL 15 test packages directly via native K1b (zero Zig calls!)
    total_tests = 0
    for name, paths in cases.items():
        text = "\n".join(read_part(f) for f in paths)
        count = text.count("\n(func @test.") + (1 if text.startswith("(func @test.") else 0)
        exe = scratch_dir / f"{name}.elf"
        rc, sz, elf_bytes = compile_k1(k1b_bin, text.encode(), exe, timeout=30)
        if rc != 0:
            raise SystemExit(f"{name}: K1b compile failed (rc={rc}, bytes={sz})")
        run_res = subprocess.run([str(exe)], cwd=scratch, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
        dots = run_res.stdout.count(b".")
        if run_res.returncode != 0 or not count or dots != count:
            raise SystemExit(f"{name}: native K1b run failed ({dots}/{count}, exit={run_res.returncode})")
        total_tests += dots
        print(f"{name}: {dots}/{count} PASS via K1b ({sz} B)", flush=True)

        if name == "cont":
            check_mem_report(k1b_bin, text.encode(), elf_bytes, name)

        # Extra cross-check: K1a and K1b produce byte-for-byte identical blake3 ELF64
        if name == "blake3":
            b3_a_path = scratch_dir / "blake3_from_k1a.elf"
            rc_a, _, bytes_a = compile_k1(k1a_bin, text.encode(), b3_a_path, timeout=30)
            if rc_a != 0 or bytes_a != elf_bytes:
                raise SystemExit(f"blake3 K1a vs K1b mismatch: rc_a={rc_a}")
            print(f"native_blake3 (K1a == K1b): PASS (31/31, sha256={hashlib.sha256(elf_bytes).hexdigest()[:16]}...)", flush=True)

    # 3. Native Linux x64 Hello World executable built directly by K1b from fmir/examples/hello.fms
    hello_bin = scratch_dir / "hello_from_k1b"
    rc_h, sz_h, _ = compile_k1(k1b_bin, hello_fms.read_bytes(), hello_bin, timeout=15)
    if rc_h != 0:
        raise SystemExit(f"K1b hello.fms compile failed: rc={rc_h}, bytes={sz_h}")
    hello_run = subprocess.run([str(hello_bin)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
    if hello_run.returncode != 0 or hello_run.stdout != b"Hello, world!\n":
        raise SystemExit(f"hello_from_k1b failed: rc={hello_run.returncode}, out={hello_run.stdout!r}")
    print(f"native_hello_effects (via K1b): Hello, world! PASS (exit=0, bytes={sz_h})", flush=True)

    # 4. Self-hosted elf_driver.fms compiled by K1b -> native_sum10, native_fact5, native_hello
    drv_text = "\n".join(read_part(f) for f in [*x64_lib, *hm_all, x64 / "elf_driver.fms"])
    drv_bin = scratch_dir / "elf_driver"
    rc_d, sz_d, _ = compile_k1(k1b_bin, drv_text.encode(), drv_bin, timeout=30)
    if rc_d != 0:
        raise SystemExit(f"K1b elf_driver compile failed: rc={rc_d}, bytes={sz_d}")
    drv_res = subprocess.run([str(drv_bin)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
    if drv_res.returncode != 0:
        raise SystemExit(f"elf_driver failed: rc={drv_res.returncode}, stderr={drv_res.stderr!r}")
    blob = drv_res.stdout
    pos = 0
    for ename, want_rc, want_out in [
        ("native_sum10", 55, b""),
        ("native_fact5", 120, b""),
        ("native_hello", 0, b"Hello, world!\n"),
    ]:
        if pos + 4 > len(blob):
            raise SystemExit(f"{ename}: truncated ELF stream")
        elen = struct.unpack_from("<I", blob, pos)[0]
        pos += 4
        ebytes = blob[pos : pos + elen]
        pos += elen
        epath = scratch_dir / ename
        epath.write_bytes(ebytes)
        os.chmod(epath, 0o755)
        eres = subprocess.run([str(epath)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
        if eres.returncode != want_rc or eres.stdout != want_out:
            raise SystemExit(f"{ename} failed: got rc={eres.returncode} (want {want_rc}), out={eres.stdout!r} (want {want_out!r})")
        print(f"{ename} (via K1b): native Linux x64 ELF64 PASS (exit={eres.returncode}, bytes={elen})", flush=True)

    # 5. All negative static checks directly through native K1b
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
        ("unknown builtin effect 'IO'",
         b"(func @main {:ret u8 :effects [IO]}\n"
         b"  (ret 0))\n"),
        ("refine fd=3 violation",
         b"(effect @linux.Syscall (op write {:params [[fd (refine u8 (<= 1 self 2))] [msg str]] :ret usize}))\n"
         b"(func @main {:ret u8 :effects [@linux.Syscall]}\n"
         b"  (let n usize (perform @linux.Syscall.write 3 (text \"hi\")))\n"
         b"  (ret 0))\n"),
        ("refine div-zero violation",
         b"(func @safeDiv {:params [[a u64] [b (refine u64 (!= self 0))]] :ret u64} (ret (div a b)))\n"
         b"(func @main {:ret u8} (let q u64 (call @safeDiv 10 0)) (ret 0))\n"),
        ("unstratifiable datalog negation",
         b"(datalog @bad.cycle\n"
         b"  {:inputs  [(rel seed [x u32])]\n"
         b"   :outputs [(rel p [x u32])]\n"
         b"   :budget  {:max-tuples 64}}\n"
         b"  (rule (p x) (seed x) (not (p x))))\n"
         b"(func @main {:ret u8} (ret 0))\n"),
        ("unstratifiable stream negation",
         b"(stream @bad.stream_cycle\n"
         b"  {:inputs  [(rel ev [x u64] {:window-ms 1000})]\n"
         b"   :outputs [(rel p [x u64])]\n"
         b"   :budget  {:max-tuples 64}}\n"
         b"  (rule (p x) (ev x) (not (p x))))\n"
         b"(func @main {:ret u8} (ret 0))\n"),
    ]
    for label, code in k1b_neg:
        rn = subprocess.run([str(k1b_bin)], input=code, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
        if rn.returncode == 0:
            raise SystemExit(f"K1b negative test '{label}' unexpectedly succeeded")
    print(f"K1b static checks: rejected {len(k1b_neg)}/{len(k1b_neg)} invalid programs (one-shot, effects, builtin-3, refine, datalog, stream)", flush=True)

    # 5b. Runtime bounds checks & Opt-5 BCE elimination (fixed arrays + slices + objdump 0 ud2 check)
    def run_native_fms(name, src_text):
        exe = scratch_dir / f"bce_{name}"
        rc_c, _, _ = compile_k1(k1b_bin, src_text.encode(), exe, timeout=15)
        if rc_c != 0:
            raise SystemExit(f"bce_{name} compile failed: rc={rc_c}")
        rr = subprocess.run([str(exe)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
        return exe, rr.returncode

    # NSlice must trap during construction even when its result is dead.
    def slice_case(name, setup, ends, expected, kind="(slice u8)", result="(convert.wrap (len s))"):
        src = ("(func @main {:ret u8 :effects [Alloc State]} " + setup
               + f" (let s {kind} (slice a {ends})) (ret {result}))")
        exe, code = run_native_fms("view_" + name, src)
        if code != expected:
            raise SystemExit(f"slice {name}: exit {code}, expected {expected}")
        return exe

    buf = "(let a (slice u8) (new_slice 4 4))"
    arr = "(let a (ptr (array u8 4)) (new))"
    for label, setup, kind in (
        ("array", "(let a (array u8 4) (zero))", "(slice u8)"),
        ("ptr", arr, "(slice u8)"), ("slice", buf, "(slice u8)"),
        ("text", '(let a str (text "abcd"))', "str"),
        ("bytes", '(let a bytes (bytes_of (text "abcd")))', "bytes"),
    ):
        slice_case(label + "_empty", setup, "4 4", 0, kind)
        slice_case(label + "_past", setup, "1 5", -4, kind, "0")
    clean = slice_case("cap", arr, "1 3 4", 2)
    slice_case("value", buf + " (store (addr a [2]) 42)", "1 3 4", 42, result="(load (addr s [1]))")
    zero_buf = "(let a (slice u8) (new_slice 0 0))"
    slice_case("zero", zero_buf, "0 0 0", 0)
    slice_case("zero_bad", zero_buf, "0 1", -4, result="0")
    nested = "(let b (slice u8) (new_slice 8 8)) (let a (slice u8) (slice b 2 5 7))"
    slice_case("nested", nested, "1 3", 2)
    slice_case("nested_bad", nested, "0 4", -4, result="0")
    for tag, ends in (("order", "3 2"), ("short_cap", "1 3 2"), ("long_cap", "0 2 5"),
                      ("max", "0 18446744073709551615"), ("negative", "(sub.wrap 0 1) 3")):
        slice_case(tag, buf, ends, -4, result="0")
    raw = "(let a (ptr u8) (new))"
    slice_case("raw", raw, "0 1", 1)
    slice_case("raw_neg", raw + " (let n i16 (sub.wrap 0 1))", "n n", -4, result="0")
    slice_case("raw_wrap", raw, "0 18446744073709551615", -4, result="0")
    slice_case("scale_wrap", "(let a (ptr u64) (new))", "0 2305843009213693952", -4, "(slice u64)", "0")
    dynamic = (buf + " (store (addr a [0]) END) (let n u8 (load (addr a [0])))"
               " (let lo i32 1) (let cap u32 4)")
    slice_case("mixed", dynamic.replace("END", "4"), "lo n cap", 3)
    trapped = slice_case("mixed_bad", dynamic.replace("END", "5"), "lo n cap", -4, result="0")
    for ends in ("0", "0 1 2 3", "false 1"):
        bad = f"(func @main {{:ret u8 :effects [Alloc State]}} {buf} (let s (slice u8) (slice a {ends})) (ret 0))"
        rejected = subprocess.run([str(k1b_bin)], input=bad.encode(), capture_output=True, timeout=10)
        if rejected.returncode not in (2, 3) or rejected.stdout:
            raise SystemExit(f"invalid slice operands accepted: {ends}")
    if shutil.which("objdump"):
        def user_code(exe):
            listing = subprocess.check_output(["objdump", "-d", str(exe)], text=True, timeout=10)
            return listing.split("<main>:", 1)[1]
        code = user_code(trapped)
        if "ud2" in user_code(clean) or "ud2" not in code or "\tja " not in code:
            raise SystemExit("unexpected slice trap in disassembly")
    print("Slice construction: inclusive endpoints, cap, nested views, widths, overflow and unused results PASS", flush=True)

    # A view retains its element type, including through aliases and pointers.
    def allocation_case(label, body, expected, result="0", prefix=""):
        src = prefix + "(func @main {:ret u8 :effects [Alloc State]} " + body + " (ret " + result + "))"
        if expected is None:
            bad = subprocess.run([str(k1b_bin)], input=src.encode(), capture_output=True, timeout=10)
            if bad.returncode != 3 or bad.stdout:
                raise SystemExit(f"{label}: expected validation failure without output, got {bad.returncode}")
            return
        _, rc = run_native_fms("allocation_" + label, src)
        if rc != expected:
            raise SystemExit(f"{label}: exit {rc}, expected {expected}")

    for n, (setup, kind) in enumerate((
        (buf, "(slice u64)"), (buf, "(slice i8)"), (buf, "u64"),
        (arr, "(slice u16)"), ("(let a (ptr u32) (new))", "(slice u8)"),
        ("(let a (array u32 4) (zero))", "(slice f32)"),
        ("(let a u32 0)", "(slice u8)"), ('(let a str (text "abcd"))', "(slice u64)"),
        ('(let a bytes (bytes_of (text "abcd")))', "(slice u16)"),
    )):
        allocation_case(f"type_{n}", setup + f" (let s {kind} (slice a 0 4))", None)
    for n, body in enumerate(("(let a u64 (new_slice 1 1))", "(let a (slice u8) (new_slice false 1))",
                              "(let a (slice u8) (new_slice 0 true))")):
        allocation_case(f"bad_new_{n}", body, None)
    allocation_case("aliases", "(let a @Buf (new_slice 4 4)) (let s (slice u8) (slice a 1 4))", 3,
                    "(convert.wrap (len s))", "(type @Byte u8) (type @Buf (slice @Byte)) ")
    allocation_case("ptr", "(let a (ptr u32) (new)) (store a 42) (let s (slice u32) (slice a 0 1))",
                    42, "(convert.wrap (load (addr s [0])))")
    allocation_case("aggregate", "(let a (slice @Pair) (new_slice 2 2)) "
                    "(let b (slice u64) (new_slice 2 2)) (store (addr b [1]) 42) "
                    "(store (addr a [1] .B) 9)", 42, "(convert.wrap (load (addr b [1])))",
                    "(type @Pair (struct [A u64] [B u64])) ")
    allocation_case("too_long", "(let a (slice u8) (new_slice 5 4))", -4)
    allocation_case("empty", "(let a (slice u8) (new_slice 0 0))", 0, "(convert.wrap (len a))")
    allocation_case("spare", "(let a (slice u8) (new_slice 2 4))", 2, "(convert.wrap (len a))")

    # Load through slots to keep these checks dynamic, including the cases
    # where multiplication or the subsequent +7 alone would wrap to zero.
    for label, ty, count, cap, elem, rc in (
        ("equal", "i32", "3", "3", "u8", 3), ("zero", "i16", "0", "0", "u16", 0),
        ("negative_len", "i8", "(sub.wrap 0 1)", "4", "u8", -4),
        ("negative_cap", "i64", "0", "(sub.wrap 0 1)", "u8", -4),
        ("length", "u32", "5", "4", "u8", -4),
        ("multiply", "u64", "0", "2305843009213693952", "u64", -4),
        ("align", "usize", "0", "18446744073709551615", "u8", -4),
        ("arena", "usize", "0", "4294967296", "u8", -4),
    ):
        allocation_case(label, f"(let p (ptr {ty}) (new)) (let q (ptr {ty}) (new)) "
                        f"(store p {count}) (store q {cap}) (let a (slice {elem}) (new_slice (load p) (load q)))",
                        rc, "0" if rc < 0 else "(convert.wrap (len a))")
    print("Slice types and new_slice: aliases, stride, signed counts, length, capacity and overflow PASS", flush=True)

    arr_tpl = (
        "(func @get {:params [[a (ptr (array u64 4))] [i usize]] :ret u64 :effects [State]} "
        "(ret (load (addr a [i])))) "
        "(func @main {:ret u8 :effects [Alloc State]} "
        "(let a (ptr (array u64 4)) (new)) (store (addr a [3]) 42) "
        "(ret (convert.wrap (call @get a IDX))))"
    )
    _, rc_ok = run_native_fms("arr_ok", arr_tpl.replace("IDX", "3"))
    if rc_ok != 42:
        raise SystemExit(f"array in-bounds [N-1] returned {rc_ok}, expected 42")
    for tag, idx in (("arr_oob_n", "4"), ("arr_oob_max", "18446744073709551615"), ("arr_oob_neg", "(sub.wrap 0 1)")):
        _, rc_oob = run_native_fms(tag, arr_tpl.replace("IDX", idx))
        if rc_oob != -4:
            raise SystemExit(f"{tag} did not trap with SIGILL (-4): got rc={rc_oob}")

    sl_tpl = (
        "(func @get {:params [[s (slice u8)] [i usize]] :ret u8 :effects [State]} "
        "(ret (load (addr s [i])))) "
        "(func @main {:ret u8 :effects [Alloc State]} "
        "(let s (slice u8) (new_slice 4 4)) (store (addr s [3]) 42) "
        "(ret (call @get s IDX)))"
    )
    _, rc_ok = run_native_fms("sl_ok", sl_tpl.replace("IDX", "3"))
    if rc_ok != 42:
        raise SystemExit(f"slice in-bounds [N-1] returned {rc_ok}, expected 42")
    for tag, idx in (("sl_oob_n", "4"), ("sl_oob_max", "18446744073709551615"), ("sl_oob_neg", "(sub.wrap 0 1)")):
        _, rc_oob = run_native_fms(tag, sl_tpl.replace("IDX", idx))
        if rc_oob != -4:
            raise SystemExit(f"{tag} did not trap with SIGILL (-4): got rc={rc_oob}")

    bce_clean_src = (
        "(func @sum_arr {:params [[a (ptr (array u64 8))] [k usize]] :ret u64 :effects [State]} "
        "(let m u64 (load (addr a [(bit_and k 7)]))) "
        "(ret (loop [[i usize 0] [acc u64 m]] (if (>= i 8) (do (break acc))) "
        "(next (add.wrap i 1) (add.wrap acc (load (addr a [i]))))))) "
        "(func @sum_sl {:params [[b (slice u8)]] :ret u64 :effects [State]} "
        "(let n usize (len b)) "
        "(ret (loop [[i usize 0] [acc u64 0]] (if (>= i n) (do (break acc))) "
        "(next (add.wrap i 1) (add.wrap acc (convert.wrap (load (addr b [i])))))))) "
        "(func @main {:ret u8 :effects [Alloc State]} "
        "(let a (ptr (array u64 8)) (new)) (store (addr a [5]) 20) "
        "(let b (slice u8) (new_slice 8 8)) (store (addr b [7]) 2) "
        "(ret (convert.wrap (add.wrap (call @sum_arr a 13) (call @sum_sl b)))))"
    )
    bce_exe, rc_bce = run_native_fms("bce_clean", bce_clean_src)
    if rc_bce != 42:
        raise SystemExit(f"bce_clean returned {rc_bce}, expected 42")
    if shutil.which("objdump"):
        od = subprocess.run(["objdump", "-d", str(bce_exe)], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=10)
        # _start carries its own ud2 for the mmap-failure path; user functions must have none.
        cur_fn = None
        bad_traps = []
        for ln in od.stdout.splitlines():
            if ln.endswith(">:"):
                cur_fn = ln.split("<", 1)[1].rsplit(">:", 1)[0]
            elif cur_fn and cur_fn != "_start" and ("\tud2" in ln or " ud2" in ln):
                bad_traps.append(f"{cur_fn}: {ln.strip()}")
        if bad_traps:
            raise SystemExit("bce_clean still emitted ud2 trap despite proven bounds:\n" + "\n".join(bad_traps))
    print("Bounds safety & Opt-5 BCE: array/slice [N-1] PASS, OOB [N]/[UINT64_MAX]/[-1] SIGILL trap PASS, proven loops 0 ud2 PASS", flush=True)

    # 6. Validate SPIR-V 1.3 shaders with official Khronos spirv-val (if installed)
    if shutil.which("spirv-val"):
        spv_drv_src = "\n".join([
            *(read_part(f) for f in [*ir_lib, *hm_all, root / "fcodegen/spirv/spirv.fms"]),
            """
(effect @linux.Syscall (op write {:params [[fd u8] [msg str]] :ret usize}))
(func @spv.writeU32 {:params [[v u32]] :effects [Alloc State @linux.Syscall]}
  (let b (slice u8) (new_slice 4 4))
  (store (addr b [0]) (convert.wrap v))
  (store (addr b [1]) (convert.wrap (shr v 8)))
  (store (addr b [2]) (convert.wrap (shr v 16)))
  (store (addr b [3]) (convert.wrap (shr v 24)))
  (let _ usize (perform @linux.Syscall.write 1 (str_of b)))
  (ret))
(func @main {:ret u8 :effects [Alloc State @linux.Syscall]}
  (let b1 (slice u8) (new_slice 8192 8192))
  (let n1 usize (call @spirv.EmitQuadVert b1))
  (call @spv.writeU32 (convert.wrap n1))
  (let _ usize (perform @linux.Syscall.write 1 (str_of (slice b1 0 n1 n1))))
  (let b2 (slice u8) (new_slice 8192 8192))
  (let n2 usize (call @spirv.EmitQuadFrag b2))
  (call @spv.writeU32 (convert.wrap n2))
  (let _ usize (perform @linux.Syscall.write 1 (str_of (slice b2 0 n2 n2))))
  (ret 0))
""",
        ])
        spv_drv = scratch_dir / "spv_drv"
        rc_sv, _, _ = compile_k1(k1b_bin, spv_drv_src.encode(), spv_drv, timeout=30)
        if rc_sv != 0:
            raise SystemExit(f"spv_drv compile failed: rc={rc_sv}")
        spv_out = subprocess.run([str(spv_drv)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
        if spv_out.returncode != 0:
            raise SystemExit(f"spv_drv run failed: rc={spv_out.returncode}")
        sblob = spv_out.stdout
        spos = 0
        for sname in ("quad.vert.spv", "quad.frag.spv"):
            slen = struct.unpack_from("<I", sblob, spos)[0]
            spos += 4
            spath = scratch_dir / sname
            spath.write_bytes(sblob[spos : spos + slen])
            spos += slen
            vr = subprocess.run(["spirv-val", "--target-env", "vulkan1.1", str(spath)],
                                text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=10)
            if vr.returncode != 0:
                raise SystemExit(f"spirv-val failed on {sname}: {vr.stdout}")
        print("spirv-val (vulkan1.1): quad.vert.spv & quad.frag.spv PASS", flush=True)

    # 7. Cross-compile Windows PE32+ hello_win.exe directly via native K1b!
    win_hello_src = (
        "; target: windows-x64\n"
        "(extern @win.GetStdHandle {:lib \"kernel32.dll\" :sym \"GetStdHandle\" :params [[n u32]] :ret u64 :effects [Unsafe]})\n"
        "(extern @win.WriteFile {:lib \"kernel32.dll\" :sym \"WriteFile\" :params [[h u64] [buf (ptr u8)] [n u32] [written (ptr u32)] [ov u64]] :ret i32 :effects [State Unsafe]})\n"
        "(func @main {:ret u8 :effects [Alloc State Unsafe]}\n"
        "  (let h u64 (call @win.GetStdHandle 4294967285))\n"
        "  (let w (ptr u32) (new))\n"
        "  (let _ i32 (call @win.WriteFile h (cstr \"Hello, Windows!\\n\") 16 w 0))\n"
        "  (ret 0))\n"
    ).encode()
    win_exe = scratch_dir / "hello_win.exe"
    rc_w, sz_w, _ = compile_k1(k1b_bin, win_hello_src, win_exe, timeout=15)
    if rc_w != 0:
        raise SystemExit(f"K1b hello_win.exe compile failed: rc={rc_w}, bytes={sz_w}")
    if shutil.which("file"):
        finfo = subprocess.run(["file", str(win_exe)], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=10)
        if "PE32+ executable" not in finfo.stdout or "x86-64" not in finfo.stdout:
            raise SystemExit(f"hello_win.exe invalid PE32+: {finfo.stdout}")
        print(f"hello_win.exe (via K1b): PASS ({sz_w} B, {finfo.stdout.split(':', 1)[1].strip()})", flush=True)

    # 8. Build & verify universal Tetris for Linux (ELF64) and Windows (PE32+ GUI) from ONE .fms codebase via K1b!
    tetris_bin_dir = root / "tetris/bin"
    tetris_bin_dir.mkdir(parents=True, exist_ok=True)
    tetris_common = [
        ir / "types.fms",
        root / "fcodegen/spirv/spirv.fms",
        *(root / "tetris/fms" / f for f in ("effects.fms", "game.fms", "font.fms", "render.fms", "app.fms", "vk.fms")),
    ]

    # 8a. tetris-linux (dynamic Linux x64 ELF64: libxcb.so.1 + libvulkan.so.1)
    tetris_linux_src = "\n".join(read_part(f) for f in [*tetris_common, mir / "std/linux/syscall.fms", root / "tetris/fms/platform_linux.fms"]).encode()
    tetris_linux_bin = tetris_bin_dir / "tetris-linux"
    rc_tl, sz_tl, _ = compile_k1(k1b_bin, tetris_linux_src, tetris_linux_bin, timeout=30)
    if rc_tl != 0:
        raise SystemExit(f"K1b tetris-linux compile failed: rc={rc_tl}, bytes={sz_tl}")
    if shutil.which("file"):
        fl = subprocess.run(["file", str(tetris_linux_bin)], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=10)
        if "ELF 64-bit LSB executable" not in fl.stdout or "dynamically linked" not in fl.stdout:
            raise SystemExit(f"tetris-linux invalid ELF64: {fl.stdout}")
    if shutil.which("readelf"):
        re_out = subprocess.run(["readelf", "-d", str(tetris_linux_bin)], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=10)
        for lib in ("libxcb.so.1", "libvulkan.so.1"):
            if lib not in re_out.stdout:
                raise SystemExit(f"tetris-linux missing NEEDED {lib}: {re_out.stdout}")
    if shutil.which("ldd"):
        ldd_out = subprocess.run(["ldd", str(tetris_linux_bin)], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=10)
        if "not found" in ldd_out.stdout:
            raise SystemExit(f"tetris-linux unresolved library: {ldd_out.stdout}")
    # Headless smoke run (no DISPLAY): must exit cleanly with code 0 without crashing
    env_no_disp = {k: v for k, v in os.environ.items() if k != "DISPLAY"}
    env_no_disp["DISPLAY"] = ""
    smoke = subprocess.run([str(tetris_linux_bin)], env=env_no_disp, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
    if smoke.returncode != 0:
        raise SystemExit(f"tetris-linux headless run failed: rc={smoke.returncode}")
    check_mem_report(k1b_bin, tetris_linux_src, tetris_linux_bin.read_bytes(), "tetris-linux")
    tl_bytes = tetris_linux_bin.read_bytes()
    for order in ("reverse", "evenodd"):
        r_ord = subprocess.run([str(k1b_bin), f"--codegen-order={order}"], input=tetris_linux_src, capture_output=True, timeout=30)
        if r_ord.returncode != 0 or r_ord.stdout != tl_bytes:
            raise SystemExit(f"tetris-linux codegen-order={order} diverged from forward")
    for j in (2, 4):
        rj = subprocess.run([str(k1b_bin), f"--jobs={j}"], input=tetris_linux_src, capture_output=True, timeout=30)
        if rj.returncode != 0 or rj.stdout != tl_bytes:
            raise SystemExit(f"tetris-linux --jobs={j} diverged from --jobs=1 (rc={rj.returncode})")
    print(f"tetris-linux (via K1b): PASS ({sz_tl} B, ELF64 dyn libxcb.so.1 + libvulkan.so.1, headless rc=0, order+jobs4 identical)", flush=True)

    # 8b. tetris-windows.exe (native Windows x64 PE32+ GUI: kernel32.dll + user32.dll + vulkan-1.dll)
    tetris_win_src = (
        "; target: windows-x64-gui\n"
        + "\n".join(read_part(f) for f in [*tetris_common, root / "tetris/fms/platform_windows.fms"])
    ).encode()
    tetris_win_bin = tetris_bin_dir / "tetris-windows.exe"
    rc_tw, sz_tw, tw_bytes = compile_k1(k1b_bin, tetris_win_src, tetris_win_bin, timeout=30)
    if rc_tw != 0:
        raise SystemExit(f"K1b tetris-windows.exe compile failed: rc={rc_tw}, bytes={sz_tw}")
    if shutil.which("file"):
        fw = subprocess.run(["file", str(tetris_win_bin)], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=10)
        if "PE32+ executable" not in fw.stdout or "(GUI)" not in fw.stdout or "x86-64" not in fw.stdout:
            raise SystemExit(f"tetris-windows.exe invalid PE32+ GUI: {fw.stdout}")
    for imp in (b"kernel32.dll", b"user32.dll", b"vulkan-1.dll", b"CreateWindowExA", b"vkCreateWin32SurfaceKHR", b"vkCreateInstance"):
        if imp not in tw_bytes:
            raise SystemExit(f"tetris-windows.exe missing PE import {imp.decode()}")
    check_mem_report(k1b_bin, tetris_win_src, tw_bytes, "tetris-windows")
    for order in ("reverse", "evenodd"):
        r_ord = subprocess.run([str(k1b_bin), f"--codegen-order={order}"], input=tetris_win_src, capture_output=True, timeout=30)
        if r_ord.returncode != 0 or r_ord.stdout != tw_bytes:
            raise SystemExit(f"tetris-windows codegen-order={order} diverged from forward")
    for j in (2, 4):
        rj = subprocess.run([str(k1b_bin), f"--jobs={j}"], input=tetris_win_src, capture_output=True, timeout=30)
        if rj.returncode != 0 or rj.stdout != tw_bytes:
            raise SystemExit(f"tetris-windows --jobs={j} diverged from --jobs=1 (rc={rj.returncode})")
    print(f"tetris-windows.exe (via K1b): PASS ({sz_tw} B, PE32+ GUI kernel32.dll + user32.dll + vulkan-1.dll, order+jobs4 identical)", flush=True)

    if output := os.environ.get("K1B_OUT"):
        shutil.copy(k1b_bin, output)
    print(f"\nALL PASS via native K1b: {len(cases)}/{len(cases)} packages, {total_tests} tests, K1b==K1c fixed-point ({time.time() - t_start:.2f}s)", flush=True)
