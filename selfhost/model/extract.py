#!/usr/bin/env python3
"""Extract the facts of the self-hosting model from the real FinCore code.

Run:  python3 extract.py            (reads FINCORE_WORKSPACE, writes facts/*.tsv)

Source of truth for functions and calls: the old compiler's own semantic graph,
`fincore/bin/finc graph --json <dir>` (read-only invocation of the built binary).
It is run once per package directory; results are merged by (file, line).
Everything else (lines, imports, features) is parsed from the sources.
"""
import json, os, re, subprocess, sys, collections

ROOT = os.path.abspath(os.environ.get("FINCORE_WORKSPACE", os.path.join(os.path.dirname(__file__), "../../..")))
FINC = ROOT + "/fincore/bin/finc"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "facts")
RAW = os.path.join(OUT, "raw")
REPOS = ["fsolve", "fmir", "fverify", "fcodegen", "zerogo", "fincore/compiler"]
SKIP = ("examples", "testdata", "win-dist", "/std")  # zerogo/std holds Go sources

os.makedirs(RAW, exist_ok=True)

def pkg_dirs():
    ds = set()
    for r in REPOS:
        for dp, _, fs in os.walk(os.path.join(ROOT, r)):
            rel = os.path.relpath(dp, ROOT)
            if any(s in "/" + rel for s in SKIP):
                continue
            if any(f.endswith(".fc") and not f.endswith("_test.fc") for f in fs):
                ds.add(rel)
    return sorted(ds)

def norm_file(f, rundir):
    if f.startswith("std/"):
        return "fincore/" + f
    if f.startswith("/"):
        return os.path.relpath(f, ROOT)
    if f.startswith("./"):
        return os.path.normpath(os.path.join(rundir, f[2:]))
    # zerogo resolves its own packages also by bare path ("goast/...")
    return os.path.normpath(os.path.join(rundir, f))

def pkg_of_file(f):
    return os.path.dirname(f)

def map_import(path, frompkg):
    if path.startswith("github.com/fincore-lang/"):
        return path[len("github.com/fincore-lang/"):]
    if path.startswith("std/"):
        return "fincore/" + path
    if path.startswith("finc/"):
        return "fincore/compiler/" + path[5:]
    if path == "finc":
        return "fincore/compiler"
    if frompkg.startswith("zerogo"):
        return "zerogo/" + path
    return path

# ---------------------------------------------------------------- graph runs
funcs = {}      # key -> dict(pkg, name, file, line, effects, caps)
calls = set()
runs = []
for d in pkg_dirs():
    rawf = os.path.join(RAW, d.replace("/", "__") + ".json")
    p = subprocess.run([FINC, "graph", "--json", "."], cwd=os.path.join(ROOT, d),
                       capture_output=True, text=True, timeout=600)
    open(rawf, "w").write(p.stdout)
    try:
        g = json.loads(p.stdout)
        g["functions"]
    except Exception:
        runs.append((d, "FAIL", (p.stderr + p.stdout)[:160].replace("\n", " ")))
        continue
    runs.append((d, "ok", "%d funcs %d calls" % (len(g["functions"]), len(g["calls"]))))
    idkey = {}
    for fn in g["functions"]:
        f = norm_file(fn["file"], d)
        pkg = pkg_of_file(f)
        short = fn["name"].split(".", 1)[1] if "." in fn["name"] else fn["name"]
        key = pkg + "::" + short
        idkey[fn["id"]] = key
        if key not in funcs:
            funcs[key] = dict(pkg=pkg, name=short, file=f, line=fn["line"],
                              effects=",".join(fn.get("effects", [])),
                              caps=",".join(map(str, fn.get("capabilities", []))))
    for c in g["calls"]:
        a, b = idkey.get(c["from"]), idkey.get(c["to"])
        if a and b:
            calls.add((a, b))

# ---------------------------------------------------------------- function extents
src_cache = {}
def lines_of(f):
    if f not in src_cache:
        src_cache[f] = open(os.path.join(ROOT, f), encoding="utf-8", errors="replace").read().split("\n")
    return src_cache[f]

def strip_line(s):
    # drop strings, chars and // comments for brace counting
    s = re.sub(r'"(\\.|[^"\\])*"', '""', s)
    s = re.sub(r"'(\\.|[^'\\])*'", "''", s)
    s = re.sub(r"`[^`]*`", "``", s)
    i = s.find("//")
    return s if i < 0 else s[:i]

def extent(f, line):
    L = lines_of(f)
    depth, started = 0, False
    i = line - 1
    while i < len(L):
        s = strip_line(L[i])
        for ch in s:
            if ch == "{":
                depth += 1; started = True
            elif ch == "}":
                depth -= 1
        if started and depth <= 0:
            return line, i + 1
        if not started and i > line + 20:
            return line, line
        i += 1
    return line, len(L)

# ---------------------------------------------------------------- region bodies
# finc's graph walker (fincore/compiler/analysis/graph.fc:74-263) has no case for
# syntax.NKRegion, so it never visits the body of `region NAME { ... }`. Calls there are
# recovered here from the source text. calls.tsv marks them source=region.
by_pkg_name = collections.defaultdict(dict)   # pkg -> short name -> key
methods_by_name = collections.defaultdict(list)  # method name -> [(pkg, type, key)]
for k, fn in funcs.items():
    by_pkg_name[fn["pkg"]][fn["name"]] = k
    if "." in fn["name"]:
        t, m = fn["name"].rsplit(".", 1)
        methods_by_name[m].append((fn["pkg"], t, k))

_clause = {}
def pkg_clause(pkg):
    if pkg not in _clause:
        _clause[pkg] = None
        d = os.path.join(ROOT, pkg)
        if os.path.isdir(d):
            for f in sorted(os.listdir(d)):
                if f.endswith(".fc") and not f.endswith("_test.fc"):
                    m = re.search(r"^package\s+(\w+)", open(os.path.join(d, f), errors="replace").read(), re.M)
                    if m: _clause[pkg] = m.group(1); break
    return _clause[pkg]

file_imports = {}
def imports_of_file(f):
    if f in file_imports:
        return file_imports[f]
    txt = "\n".join(lines_of(f))
    al = {}
    m = re.search(r"^import\s*\((.*?)\)", txt, re.S | re.M)
    blk = (m.group(1) if m else "") + "\n" + "\n".join(re.findall(r'^import\s+((?:\w+\s+)?"[^"]+")', txt, re.M))
    for line in blk.split("\n"):
        mm = re.match(r'^\s*(\w+\s+)?"([^"]+)"', line)
        if mm:
            path = mm.group(2)
            tgt = map_import(path, pkg_of_file(f))
            alias = (mm.group(1) or "").strip() or pkg_clause(tgt) or path.rsplit("/", 1)[-1]
            al[alias] = tgt
    file_imports[f] = al
    return al

CALL_RX = re.compile(r"(?<![\w.])([A-Za-z_]\w*)\s*\.\s*([A-Za-z_]\w*)\s*(\[[^\]\n]*\])?\s*\(|(?<![\w.])([A-Za-z_]\w*)\s*(\[[^\]\n]*\])?\s*\(|\.\s*([A-Za-z_]\w*)\s*(\[[^\]\n]*\])?\s*\(")
TYPE_HINT = [
    re.compile(r"(\w+)\s*:?=\s*&?\s*\w+\.Alloc\[\s*(?:(\w+)\.)?(\w+)\s*\]"),
    re.compile(r"\bvar\s+(\w+)\s+\*?(?:const\s+)?\*?(?:(\w+)\.)?([A-Z]\w*)\b"),
    re.compile(r"(\w+)\s*:=\s*&\s*(?:(\w+)\.)?(\w+)\s*\{"),
    re.compile(r"[(,]\s*(\w+)\s+(?:const\s+)?\*?(?:const\s+)?\*?(?:(\w+)\.)?([A-Z]\w*|[a-z]\w*State|Compiler)\b"),
]
KEYWORDS = {"if", "for", "switch", "return", "func", "len", "cap", "copy", "append", "make", "string",
            "u8", "u16", "u32", "u64", "i8", "i16", "i32", "i64", "usize", "isize", "int", "byte", "bool",
            "f32", "f64", "uintptr", "rune", "region", "match", "panic", "assert", "defer"}

def resolve_calls(f_key, text_lines, header):
    fn = funcs[f_key]
    pkg, f = fn["pkg"], fn["file"]
    al = imports_of_file(f)
    # local type hints: variable -> (pkg, Type)
    hints = {}
    for t in [header] + text_lines:
        for rx in TYPE_HINT:
            for m in rx.finditer(t):
                v, q, ty = m.group(1), m.group(2), m.group(3)
                tp = al.get(q, pkg) if q else pkg
                hints[v] = (tp, ty)
    # receiver of a method
    if "." in fn["name"]:
        rm = re.match(r"^func\s*\(\s*(\w+)\s+(?:const\s+)?\*?\s*(\w+)", header)
        if rm:
            hints[rm.group(1)] = (pkg, rm.group(2))
    out = set()
    for t in text_lines:
        for m in CALL_RX.finditer(t):
            if m.group(1):
                a, b = m.group(1), m.group(2)
                if a in al and al[a] in by_pkg_name and b in by_pkg_name[al[a]]:
                    out.add(by_pkg_name[al[a]][b]); continue
                if a in hints:
                    tp, ty = hints[a]
                    k = by_pkg_name.get(tp, {}).get(ty + "." + b)
                    if k:
                        out.add(k); continue
                # unknown receiver type: every method of that name in this package or a direct import
                pk = {pkg} | set(al.values())
                for (mp, mt, k) in methods_by_name.get(b, []):
                    if mp in pk: out.add(k)
            elif m.group(4):
                a = m.group(4)
                if a in KEYWORDS: continue
                k = by_pkg_name.get(pkg, {}).get(a)
                if k: out.add(k)
            elif m.group(6):
                b = m.group(6)
                pk = {pkg} | set(al.values())
                for (mp, mt, k) in methods_by_name.get(b, []):
                    if mp in pk: out.add(k)
    return out

region_edges = set()
region_funcs = {}
for k, fn in funcs.items():
    a, b = extent(fn["file"], fn["line"])
    L = lines_of(fn["file"])
    body = [strip_line(x) for x in L[a - 1:b]]
    # region spans by brace matching
    spans = []
    i = 0
    while i < len(body):
        if re.search(r"\bregion\s+\w+\s*\{", body[i]):
            depth, j, started = 0, i, False
            while j < len(body):
                for ch in body[j]:
                    if ch == "{": depth += 1; started = True
                    elif ch == "}": depth -= 1
                if started and depth <= 0: break
                j += 1
            spans.append((i, j)); i = j + 1
        else:
            i += 1
    if not spans:
        continue
    region_funcs[k] = sum(e - s + 1 for s, e in spans)
    txt = [body[x] for s, e in spans for x in range(s, e + 1)]
    for callee in resolve_calls(k, txt, L[a - 1]):
        if (k, callee) not in calls and callee != k or callee == k:
            region_edges.add((k, callee))

# precision of the same resolver where finc is complete (functions without region blocks)
def resolver_precision(sample_n=400):
    import random
    random.seed(17)
    cand = [k for k in funcs if k not in region_funcs and not funcs[k]["pkg"].startswith("fincore/std")]
    random.shuffle(cand)
    tp = fp = fn_ = 0
    rows = []
    finc_out = collections.defaultdict(set)
    for a_, b_ in calls: finc_out[a_].add(b_)
    for k in cand[:sample_n]:
        fn = funcs[k]
        a, b = extent(fn["file"], fn["line"])
        L = lines_of(fn["file"])
        body = [strip_line(x) for x in L[a:b]]
        mine = resolve_calls(k, body, L[a - 1])
        truth = finc_out[k]
        tp += len(mine & truth); fp += len(mine - truth); fn_ += len(truth - mine)
        for x in sorted(truth - mine): rows.append((k, x, "missed"))
        for x in sorted(mine - truth): rows.append((k, x, "extra"))
    return tp, fp, fn_, rows

prec = resolver_precision()

# ---------------------------------------------------------------- features
FEAT = [
    ("generic_func", re.compile(r"^func\s+(\([^)]*\)\s*)?\w+\s*\[")),
    ("closure", re.compile(r"(:=|=|defer|go)\s*func\s*\(")),
    ("float_literal", re.compile(r"(?<![\w.])\d+\.\d+([eE][-+]?\d+)?(?![\w.])")),
    ("float_type", re.compile(r"\bf(32|64)\b")),
    ("map", re.compile(r"\bmap\[")),
    ("append_builtin", re.compile(r"(?<![\w.])append\(")),
    ("fmt_format", re.compile(r"\.(Fmt|formatTo)\(|\bformatTo\(")),
    ("extern_ffi", re.compile(r"\bextern\b")),
    ("interface", re.compile(r"\binterface\s*\{")),
    ("big_array_1M", re.compile(r"\[(1048576|16777216|1 << 2[0-9])\]")),
]

feat_rows = []
def locate(fn):
    L = lines_of(fn["file"])
    if 0 < fn["line"] <= len(L) and re.match(r"^\s*(extern\b.*)?func\b", L[fn["line"] - 1]):
        return
    name = fn["name"]
    if "." in name:
        t, m = name.rsplit(".", 1)
        rx = re.compile(r"^func\s*\(\s*\w*\s*(const\s+)?\*?\s*(const\s+)?" + re.escape(t) + r"\s*\)\s*" + re.escape(m) + r"\b")
    else:
        rx = re.compile(r"^(extern\s+\S+\s+)?func\s+" + re.escape(name) + r"\b")
    d = os.path.join(ROOT, fn["pkg"])
    for f in sorted(os.listdir(d)):
        if not f.endswith(".fc") or f.endswith("_test.fc"): continue
        rel = os.path.join(fn["pkg"], f)
        for i, line in enumerate(lines_of(rel)):
            if rx.match(line):
                fn["file"], fn["line"] = rel, i + 1
                return
    fn["unlocated"] = True

for k, fn in funcs.items():
    locate(fn)
    a, b = extent(fn["file"], fn["line"])
    if re.match(r"^\s*extern\b", lines_of(fn["file"])[a - 1]) and "{" not in lines_of(fn["file"])[a - 1]:
        b = a
    fn["start"], fn["end"] = a, b
    fn["lines"] = b - a + 1
    body = lines_of(fn["file"])[a - 1:b]
    txt = [strip_line(x) for x in body]
    seen = set()
    for name, rx in FEAT:
        if name == "generic_func":
            if rx.search(body[0]): seen.add(name)
            continue
        if name in ("float_literal",):
            # count only outside strings and comments
            if any(rx.search(t) for t in txt): seen.add(name)
            continue
        scan = txt[1:] if name in ("append_builtin", "closure") else txt   # the header names the method itself
        if any(rx.search(t) for t in scan): seen.add(name)
    if fn["effects"]:
        seen.add("host_effect")
    if "with " in body[0] and re.search(r"\bwith\b", strip_line(body[0])):
        seen.add("effect_signature")
    for s in sorted(seen):
        feat_rows.append((k, s))

# std usage and recursion are derived from calls in the rules (see model.py)

# ---------------------------------------------------------------- packages and imports
def files_of(pkg, test):
    d = os.path.join(ROOT, pkg)
    return sorted(f for f in os.listdir(d) if f.endswith(".fc") and (f.endswith("_test.fc") == test))

def nlines(pkg, fs):
    return sum(len(open(os.path.join(ROOT, pkg, f), errors="replace").read().split("\n")) - 1 for f in fs)

IMP_RX = re.compile(r'^\s*(?:\w+\s+)?"([^"]+)"')
pkgs = set(fn["pkg"] for fn in funcs.values())
pkgs |= set(pkg_dirs())
imports = set()
pkg_rows = []
for p in sorted(pkgs):
    if not os.path.isdir(os.path.join(ROOT, p)):
        continue
    nt, t = files_of(p, False), files_of(p, True)
    nf = sum(1 for fn in funcs.values() if fn["pkg"] == p)
    pkg_rows.append((p.split("/")[0] if not p.startswith("fincore/") else "fincore", p, nlines(p, nt), nlines(p, t), nf))
    for f in nt:
        txt = open(os.path.join(ROOT, p, f), errors="replace").read()
        m = re.search(r"^import\s*\((.*?)\)", txt, re.S | re.M)
        blocks = [m.group(1)] if m else []
        blocks += re.findall(r'^import\s+(?:\w+\s+)?("[^"]+")', txt, re.M)
        for blk in blocks:
            for line in blk.split("\n"):
                mm = IMP_RX.match(line)
                if mm:
                    imports.add((p, map_import(mm.group(1), p)))

# ---------------------------------------------------------------- write
def w(name, rows, header):
    with open(os.path.join(OUT, name), "w") as fh:
        fh.write("#" + "\t".join(header) + "\n")
        for r in sorted(rows):
            fh.write("\t".join(str(x) for x in r) + "\n")

w("package.tsv", pkg_rows, ["repo", "pkg", "lines_non_test", "lines_test", "n_funcs"])
w("imports.tsv", imports, ["pkg", "imported"])
w("func.tsv", [(k, f["pkg"], f["lines"], f["file"], f["start"], f["end"]) for k, f in funcs.items()],
  ["func", "pkg", "lines", "file", "start", "end"])
w("calls.tsv", [(a, b, "finc") for a, b in calls] + [(a, b, "region") for a, b in region_edges - calls],
  ["caller", "callee", "source"])
w("region_funcs.tsv", region_funcs.items(), ["func", "lines_in_region_blocks"])
w("resolver_sample.tsv", prec[3], ["func", "callee", "kind"])
open(os.path.join(OUT, "resolver_precision.txt"), "w").write(
    "sample=400 functions without region blocks (finc graph is complete there)\n"
    "resolver edges confirmed by finc (tp)=%d extra (fp)=%d missed (fn)=%d\n"
    "precision=%.3f recall=%.3f\n" % (prec[0], prec[1], prec[2], prec[0] / max(1, prec[0] + prec[1]), prec[0] / max(1, prec[0] + prec[2])))
w("uses_feature.tsv", feat_rows, ["func", "feature"])
w("runs.tsv", runs, ["dir", "status", "info"])
print("funcs", len(funcs), "calls", len(calls), "pkgs", len(pkg_rows), "imports", len(imports))
for r in runs:
    if r[1] != "ok": print("run", r)
