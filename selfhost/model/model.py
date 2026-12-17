#!/usr/bin/env python3
"""Evaluate model.dl over facts/*.tsv and roots.tsv. Writes derived/*.tsv and derived/summary.json.

Run:  python3 extract.py && python3 model.py
Each block is marked with the rule id of model.dl (R1..R14). Souffle is not installed, so the
rules are evaluated here one to one: recursive rules by a worklist fixpoint, aggregates directly.
"""
import os, re, json, collections, heapq

HERE = os.path.dirname(os.path.abspath(__file__))
F = os.path.join(HERE, "facts")
D = os.path.join(HERE, "derived")
os.makedirs(D, exist_ok=True)
AUTHOR_LPH = 1700.0           # lines per hour of one author agent
UNIT_MAX, UNIT_MIN = int(os.environ.get("UNIT_MAX", 2500)), int(os.environ.get("UNIT_MIN", 1000))

def tsv(name):
    rows = []
    for line in open(os.path.join(F, name)):
        if line.startswith("#") or not line.strip():
            continue
        rows.append(line.rstrip("\n").split("\t"))
    return rows

def out(name, rows, header):
    with open(os.path.join(D, name), "w") as fh:
        fh.write("#" + "\t".join(header) + "\n")
        for r in rows:
            fh.write("\t".join(str(x) for x in r) + "\n")

# ------------------------------------------------------------------ EDB
package = {r[1]: dict(repo=r[0], lines=int(r[2]), test=int(r[3]), nf=int(r[4])) for r in tsv("package.tsv")}
func = {r[0]: dict(pkg=r[1], lines=int(r[2]), file=r[3]) for r in tsv("func.tsv")}
calls_src = {(r[0], r[1]): r[2] for r in tsv("calls.tsv")}
succ = collections.defaultdict(set)
for (a, b) in calls_src:
    succ[a].add(b)
feat = collections.defaultdict(set)
for f, x in tsv("uses_feature.tsv"):
    feat[f].add(x)
imports = set(tuple(r) for r in tsv("imports.tsv"))
root = collections.defaultdict(list)
for line in open(os.path.join(HERE, "roots.tsv")):
    if line.startswith("#") or not line.strip():
        continue
    g, f = line.rstrip("\n").split("\t")[:2]
    assert f in func, "root not found: " + f
    root[g].append(f)

def std(p): return p.startswith("fincore/std")
def ours(f): return not std(func[f]["pkg"])

# decl lines = package lines outside functions (types, constants, comments between functions)
func_lines_pkg = collections.Counter()
for k, v in func.items():
    func_lines_pkg[v["pkg"]] += v["lines"]
decl_lines = {p: max(0, package[p]["lines"] - func_lines_pkg[p]) for p in package}

WAVE = {}
for p in ["fsolve/cnf", "fsolve/rup", "fsolve/cdcl", "fsolve/sat", "fsolve/bv", "fmir/blake3", "fmir/softfloat"]: WAVE[p] = 0
for p in ["fmir/ir", "fmir/eval"]: WAVE[p] = 1
for p in ["fmir/highmir", "fmir/store"]: WAVE[p] = 2
WAVE["fverify/highverify"] = 3
for p in ["fcodegen/backend/frame", "fcodegen/opt", "fcodegen/profile", "fcodegen/memplan", "fcodegen/tval",
          "fcodegen/chain", "fcodegen/backend/x64"]: WAVE[p] = 4
WAVE["zerogo"] = 5

# ------------------------------------------------------------------ cuts (cut_callee / cut_edge facts)
GO_FRONT = {"zerogo/gohigh", "zerogo/golower", "zerogo/gotype", "zerogo/goast", "zerogo/golex", "zerogo/gostd"}
GO_MAIN = {"zerogo::Compiler.loadAndCheck", "zerogo::Compiler.printDiags", "zerogo::Compiler.lineOf"}
OTHER_TARGETS = {"fcodegen/backend/riscv64", "fcodegen/backend/rp2040", "fcodegen/backend/avr",
                 "fcodegen/backend/aarch64", "fcodegen/backend/wasm", "fcodegen/backend/wgsl"}
def other_target_fn(f):
    v = func[f]
    if v["pkg"] in OTHER_TARGETS: return True
    if v["pkg"].startswith("fcodegen") and (re.search(r"RV64|Rv64|rv64", f) or v["file"].endswith("/rv64.fc")): return True
    return f == "fcodegen/chain::Work.small"     # rp2040/avr only
def go_fn(f):
    return func[f]["pkg"] in GO_FRONT or f in GO_MAIN
K1_GOALS = ["G_compile", "G_compile_noopt", "G_compile_noplan", "G_verify", "G_tools"]
def cut_callee(g, f):
    if g in K1_GOALS:
        return go_fn(f) or other_target_fn(f)
    if g == "K0_hm_trim":
        return go_fn(f)
    if g == "K0_hm_trim_x64":
        return go_fn(f) or other_target_fn(f)
    if g in ("finc_build_min", "finc_test_min"):
        return func[f]["pkg"] in OTHER_TARGETS or func[f]["pkg"] == "fverify/verify"
    return False
def cut_edge(g, a, b):
    return False      # all cuts used here are callee cuts; kept for the rule shape

cut_rows = sorted(set((g, f) for g in root for f in func if cut_callee(g, f)))
out("cut_callee.tsv", [(g, f) for g, f in cut_rows if g in ("G_verify", "K0_hm_trim", "K0_hm_trim_x64")], ["goal", "func"])

# ------------------------------------------------------------------ R1, R2 needed
def reach(g):
    seen = set()
    work = [f for f in root[g] if not cut_callee(g, f)]
    seen.update(work)
    while work:
        a = work.pop()
        for b in succ[a]:
            if b in seen or cut_callee(g, b) or cut_edge(g, a, b):
                continue
            seen.add(b); work.append(b)
    return seen
needed = {g: reach(g) for g in root}

# crossing edges into a cut (the exact branches K1 drops)
def crossings(g):
    rows = []
    for a in needed[g]:
        for b in succ[a]:
            if cut_callee(g, b):
                rows.append((a, b, calls_src[(a, b)]))
    return sorted(rows)
out("cut_crossings_G_verify.tsv", crossings("G_verify"), ["caller", "cut_callee", "edge_source"])
out("cut_crossings_K0_hm_trim.tsv", crossings("K0_hm_trim"), ["caller", "cut_callee", "edge_source"])
out("cut_crossings_min.tsv", crossings("K0_hm_trim_x64") + crossings("finc_build_min") + crossings("finc_test_min"), ["caller", "cut_callee", "edge_source"])

# ------------------------------------------------------------------ R3 needed lines per goal and package
def pkg_lines(g):
    c = collections.Counter()
    for f in needed[g]:
        c[func[f]["pkg"]] += func[f]["lines"]
    return c
NL = {g: pkg_lines(g) for g in needed}
rows = []
for g in K1_GOALS + ["K0_hm_trim", "finc_build", "finc_test"]:
    for p, n in sorted(NL[g].items()):
        tot = func_lines_pkg[p]
        rows.append((g, p, n, tot, "%.2f" % (n / tot if tot else 0), decl_lines.get(p, 0), package[p]["lines"], package[p]["test"]))
out("needed_lines.tsv", rows, ["goal", "pkg", "needed_func_lines", "all_func_lines", "share", "decl_lines", "pkg_lines_non_test", "pkg_lines_test"])

def est(g, p):
    """estimated lines to write for package p under goal g: needed function lines + all decl lines (inference)"""
    return NL[g][p] + decl_lines.get(p, 0)

# ------------------------------------------------------------------ R4, R9, R10 package layers and critical path
def pdep(g):
    e = collections.defaultdict(set)
    for a in needed[g]:
        for b in succ[a]:
            if b in needed[g] and func[a]["pkg"] != func[b]["pkg"]:
                e[func[a]["pkg"]].add(func[b]["pkg"])
    return e

def tarjan(nodes, edges):
    idx, low, on, st, res = {}, {}, set(), [], []
    counter = [0]
    import sys
    sys.setrecursionlimit(100000)
    def sc(v):
        idx[v] = low[v] = counter[0]; counter[0] += 1; st.append(v); on.add(v)
        for w in sorted(edges.get(v, ())):
            if w not in nodes: continue
            if w not in idx:
                sc(w); low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], idx[w])
        if low[v] == idx[v]:
            comp = []
            while True:
                w = st.pop(); on.discard(w); comp.append(w)
                if w == v: break
            res.append(comp)
    for v in sorted(nodes):
        if v not in idx: sc(v)
    return res       # reverse topological order (callees first)

summary = {}
layer_rows, cp_rows = [], []
for g in K1_GOALS:
    E = pdep(g)
    P = set(NL[g])
    comps = tarjan(P, E)
    cyc = [c for c in comps if len(c) > 1]
    layer, cp, cpnext = {}, {}, {}
    for c in comps:            # callees first
        p = c[0]
        deps = [q for q in E.get(p, ()) if q in P]
        layer[p] = 1 + max([layer[q] for q in deps], default=-1)
        best = max(deps, key=lambda q: cp[q], default=None)
        cp[p] = est(g, p) + (cp[best] if best else 0)
        cpnext[p] = best
    for p in sorted(P, key=lambda p: (layer[p], p)):
        layer_rows.append((g, p, layer[p], est(g, p), "std" if std(p) else ""))
    top = max(P, key=lambda p: cp[p])
    path, x = [], top
    while x:
        path.append(x); x = cpnext[x]
    summary[g] = dict(pkgs=len(P), funcs=len(needed[g]),
                      func_lines=sum(NL[g].values()),
                      est_lines=sum(est(g, p) for p in P),
                      est_lines_ours=sum(est(g, p) for p in P if not std(p)),
                      layers=1 + max(layer.values()), pkg_cycles=cyc,
                      critical_path_pkgs=path, critical_path_lines=cp[top])
out("layer.tsv", layer_rows, ["goal", "pkg", "layer", "est_lines", "note"])

# ------------------------------------------------------------------ R11, R12, R13 features, std, recursion
LACKS = ["generic_func", "closure", "map", "append_builtin", "fmt_format", "extern_ffi", "interface",
         "host_effect", "big_array_1M", "float_literal"]
feat_rows, std_rows, rec_rows = [], [], []
for g in K1_GOALS:
    agg = collections.defaultdict(lambda: [0, 0, set()])
    for f in needed[g]:
        for x in feat[f] & set(LACKS):
            a = agg[x]; a[0] += 1; a[1] += func[f]["lines"]; a[2].add(func[f]["pkg"])
    for x in LACKS:
        a = agg[x]
        feat_rows.append((g, x, a[0], a[1], ",".join(sorted(a[2]))))
    sp = collections.defaultdict(lambda: [set(), set()])
    for f in needed[g]:
        if std(func[f]["pkg"]):
            continue
        for b in succ[f]:
            if b in needed[g] and std(func[b]["pkg"]):
                sp[func[b]["pkg"]][0].add(b); sp[func[b]["pkg"]][1].add(f)
    for p, (s, c) in sorted(sp.items()):
        std_rows.append((g, p, len(s), NL[g][p], len(c), ",".join(sorted(x.split("::")[1] for x in s))[:300]))
    nodes = needed[g]
    comps = tarjan(nodes, {a: succ[a] for a in nodes})
    for c in comps:
        if len(c) > 1 or c[0] in succ[c[0]]:
            rec_rows.append((g, len(c), sum(func[f]["lines"] for f in c), ",".join(sorted(c))[:400]))
    summary[g]["recursive_groups"] = sum(1 for r in rec_rows if r[0] == g)
    summary[g]["recursive_groups_gt8"] = sum(1 for r in rec_rows if r[0] == g and r[1] > 8)
    summary[g]["recursive_funcs"] = sum(r[1] for r in rec_rows if r[0] == g)
out("blocked_by_feature.tsv", feat_rows, ["goal", "feature", "n_funcs", "lines_of_those_funcs", "pkgs"])
out("uses_std.tsv", std_rows, ["goal", "std_pkg", "n_std_funcs", "std_func_lines", "n_callers", "std_funcs"])
out("recursive.tsv", rec_rows, ["goal", "group_size", "lines", "funcs"])
fb = collections.defaultdict(list)
for g, f in [(g, f) for g in K1_GOALS for f in needed[g]]:
    for x in feat[f] & set(LACKS):
        fb[(g, x)].append(f)
out("blocked_funcs.tsv", sorted((g, x, f, func[f]["lines"]) for (g, x), fs in fb.items() for f in fs),
    ["goal", "feature", "func", "lines"])

# ------------------------------------------------------------------ R5..R8 alive, dead, only_via, blocking edges
ALIVE = ["K0_full", "K0_hm_strict", "K0_hm_trim", "K0_hm_trim_x64", "finc_full", "finc_build", "finc_test"]
SCEN = {"literal": ["K0_full", "finc_full"],
        "strict": ["K0_hm_strict", "finc_build", "finc_test"],
        "trim": ["K0_hm_trim", "finc_build", "finc_test"],
        "trim_x64": ["K0_hm_trim_x64", "finc_build", "finc_test"],
        "trim_x64_notest": ["K0_hm_trim_x64", "finc_build"],
        "min": ["K0_hm_trim_x64", "finc_build_min", "finc_test_min"]}
alive_any = {s: set().union(*[needed[a] for a in m]) for s, m in SCEN.items()}
OURS_PKGS = sorted(p for p in package if not std(p))
dead_rows = []
for s in SCEN:
    for p in OURS_PKGS:
        fs = [f for f in func if func[f]["pkg"] == p]
        live = [f for f in fs if f in alive_any[s]]
        dl = sum(func[f]["lines"] for f in fs if f not in alive_any[s])
        dead_rows.append((s, p, "dead" if not live else "live", len(fs) - len(live), dl, package[p]["lines"], package[p]["test"]))
out("dead.tsv", dead_rows, ["scenario", "pkg", "pkg_state", "dead_funcs", "dead_func_lines", "pkg_lines_non_test", "pkg_lines_test"])

def cls(f):
    if f in needed["K0_hm_trim"]: return "K0_hm_trim"
    if f in needed["finc_build"]: return "finc_build"
    if f in needed["finc_test"]: return "finc_test_only"
    if f in needed["K0_hm_strict"]: return "only_via_go_branches_of_runHighBuild"
    k, fi = f in needed["K0_full"], f in needed["finc_full"]
    if k and fi: return "only_old_go_path_or_finc_optional"
    if k: return "only_old_go_path_of_K0"
    if fi: return "only_finc_optional_commands"
    return "unreachable_today"
cnt = collections.defaultdict(lambda: [0, 0])
for f in func:
    if not ours(f): continue
    c = cls(f); key = (func[f]["pkg"], c)
    cnt[key][0] += 1; cnt[key][1] += func[f]["lines"]
out("only_via.tsv", sorted((p, c, n, l) for (p, c), (n, l) in cnt.items()), ["pkg", "class", "n_funcs", "func_lines"])
tot_cls = collections.Counter()
for (p, c), (n, l) in cnt.items(): tot_cls[c] += l
summary["only_via_totals"] = dict(tot_cls)

def blocking(s, p):
    rows = []
    for a in alive_any[s]:
        if func[a]["pkg"] == p: continue
        for b in succ[a]:
            if func[b]["pkg"] == p and b in alive_any[s]:
                rows.append((s, p, a, b, calls_src[(a, b)]))
    return sorted(rows)
NEAR = ["fverify/verify", "zerogo/golower", "zerogo/gohigh", "zerogo/gotype", "zerogo/goast", "zerogo/golex", "zerogo/gopool",
        "fsolve/chc", "fsolve/crown", "fsolve/bv", "fsolve/sat", "fcodegen/backend/riscv64", "fcodegen/backend/aarch64",
        "fcodegen/backend/wasm", "fcodegen/backend/wgsl", "fcodegen/backend/rp2040", "fcodegen/backend/avr", "fmir/eval",
        "fmir/store", "fincore/compiler/mir", "fmir/blake3"]
brow = []
for s in ["strict", "trim", "trim_x64", "min"]:
    for p in NEAR:
        brow += blocking(s, p)
out("blocking_edges.tsv", brow, ["scenario", "pkg", "caller", "callee", "edge_source"])

# ------------------------------------------------------------------ units and schedule
def fn_level_cp(g):
    """lower bound: longest call chain weighted by lines, one function = one unit"""
    nodes = needed[g]
    comps = tarjan(nodes, {a: succ[a] for a in nodes})
    co = {f: i for i, c in enumerate(comps) for f in c}
    cp = {}
    for i, c in enumerate(comps):
        l = sum(func[f]["lines"] for f in c)
        cp[i] = l + max([cp[co[b]] for f in c for b in succ[f] if b in co and co[b] != i], default=0)
    big = max(comps, key=lambda c: sum(func[f]["lines"] for f in c))
    return max(cp.values()), len(big), sum(func[f]["lines"] for f in big)

def units_band(g):
    """units by depth level: functions of one depth never call each other, so a level of a package
    can be split into parallel units; consecutive small levels are merged into one unit."""
    nodes = needed[g]
    comps = tarjan(nodes, {a: succ[a] for a in nodes})
    comp_of = {f: i for i, c in enumerate(comps) for f in c}
    depth = {}
    for i, c in enumerate(comps):
        depth[i] = max([depth[comp_of[b]] + 1 for f in c for b in succ[f] if b in comp_of and comp_of[b] != i], default=0)
    bypkg = collections.defaultdict(lambda: collections.defaultdict(list))
    for i, c in enumerate(comps):
        bypkg[func[c[0]]["pkg"]][depth[i]].append(i)
    units = []
    for p in sorted(bypkg):
        tot_f = sum(func[f]["lines"] for d in bypkg[p] for i in bypkg[p][d] for f in comps[i])
        scale = (tot_f + decl_lines.get(p, 0)) / tot_f if tot_f else 1.0
        L = lambda i: sum(func[f]["lines"] for f in comps[i]) * scale
        cur, cur_l, k = [], 0.0, 0
        def emit(cs, l):
            nonlocal k
            units.append(dict(id="%s#%d" % (p, k), pkg=p, comps=cs, lines=l)); k += 1
        for d in sorted(bypkg[p]):
            lv = sorted(bypkg[p][d], key=lambda i: -L(i))
            lv_l = sum(L(i) for i in lv)
            if lv_l >= UNIT_MIN:
                if cur: emit(cur, cur_l); cur, cur_l = [], 0.0
                parts = max(1, int(-(-lv_l // UNIT_MAX)))
                bins = [[[], 0.0] for _ in range(parts)]
                for i in lv:
                    b = min(bins, key=lambda x: x[1]); b[0].append(i); b[1] += L(i)
                for cs, l in bins:
                    if cs: emit(cs, l)
            else:
                if cur and cur_l + lv_l > UNIT_MAX: emit(cur, cur_l); cur, cur_l = [], 0.0
                cur += lv; cur_l += lv_l
        if cur: emit(cur, cur_l)
    uof = {i: ui for ui, u in enumerate(units) for i in u["comps"]}
    deps = collections.defaultdict(set)
    for f in nodes:
        for b in succ[f]:
            if b in nodes and uof[comp_of[b]] != uof[comp_of[f]]: deps[uof[comp_of[f]]].add(uof[comp_of[b]])
    return units, deps

def units_for(g):
    nodes = needed[g]
    comps = tarjan(nodes, {a: succ[a] for a in nodes})       # callees first
    comp_of = {f: i for i, c in enumerate(comps) for f in c}
    depth = {}
    for i, c in enumerate(comps):
        d = 0
        for f in c:
            for b in succ[f]:
                j = comp_of.get(b)
                if j is not None and j != i: d = max(d, depth[j] + 1)
        depth[i] = d
    bypkg = collections.defaultdict(list)
    for i, c in enumerate(comps):
        bypkg[func[c[0]]["pkg"]].append(i)
    units, unit_of = [], {}
    for p, cl in sorted(bypkg.items()):
        cl.sort(key=lambda i: (depth[i], i))
        tot_f = sum(func[f]["lines"] for i in cl for f in comps[i])
        scale = (tot_f + decl_lines.get(p, 0)) / tot_f if tot_f else 1.0
        cur, cur_l, k = [], 0.0, 0
        def flush():
            nonlocal cur, cur_l, k
            if cur:
                units.append(dict(id="%s#%d" % (p, k), pkg=p, comps=cur, lines=cur_l)); k += 1
                cur, cur_l = [], 0.0
        for i in cl:
            l = sum(func[f]["lines"] for f in comps[i]) * scale
            if cur and cur_l + l > UNIT_MAX: flush()
            cur.append(i); cur_l += l
        flush()
        # merge a small trailing unit into the previous one of the same package
        if k >= 2 and units[-1]["lines"] < UNIT_MIN / 2 and units[-2]["lines"] + units[-1]["lines"] <= UNIT_MAX * 1.2:
            last = units.pop(); units[-1]["comps"] += last["comps"]; units[-1]["lines"] += last["lines"]
    for ui, u in enumerate(units):
        for i in u["comps"]:
            for f in comps[i]: unit_of[f] = ui
    deps = collections.defaultdict(set)
    for f in nodes:
        for b in succ[f]:
            if b in nodes and unit_of[b] != unit_of[f]: deps[unit_of[f]].add(unit_of[b])
    return units, deps

def schedule(units, deps, workers, barrier=None, log=None):
    """list scheduling, priority = longest remaining path (hours). barrier: unit -> wave number."""
    n = len(units)
    h = [u["lines"] / AUTHOR_LPH for u in units]
    rdeps = collections.defaultdict(set)
    for a, bs in deps.items():
        for b in bs: rdeps[b].add(a)
    order = topo(n, deps)
    tail = [0.0] * n
    for u in reversed(order):        # dependents after u
        tail[u] = h[u] + max([tail[v] for v in rdeps[u]], default=0.0)
    finish = [None] * n
    remaining = set(range(n))
    t, free = 0.0, workers
    running = []
    waves_done = collections.Counter()
    wave_total = collections.Counter(barrier[u] for u in range(n)) if barrier else None
    def wave_open(u):
        if not barrier: return True
        return all(waves_done[w] == wave_total[w] for w in wave_total if w < barrier[u])
    peak = 0
    while remaining or running:
        ready = [u for u in remaining if all(finish[d] is not None and finish[d] <= t + 1e-9 for d in deps[u]) and wave_open(u)]
        ready.sort(key=lambda u: (-tail[u], u))
        while free > 0 and ready:
            u = ready.pop(0); remaining.discard(u)
            heapq.heappush(running, (t + h[u], u)); free -= 1
        peak = max(peak, len(running))
        if not running: break
        t, u = heapq.heappop(running); finish[u] = t; free += 1
        if log is not None: log.append((u, t - h[u], t))
        if barrier: waves_done[barrier[u]] += 1
        while running and running[0][0] <= t + 1e-9:
            _, v = heapq.heappop(running); finish[v] = t; free += 1
            if log is not None: log.append((v, t - h[v], t))
            if barrier: waves_done[barrier[v]] += 1
    return max(x for x in finish if x is not None), peak, tail

def topo(n, deps):
    indeg = {u: 0 for u in range(n)}
    rd = collections.defaultdict(set)
    for a, bs in deps.items():
        for b in bs: rd[b].add(a); indeg[a] += 1
    q = [u for u in range(n) if indeg[u] == 0]; o = []
    while q:
        u = q.pop(); o.append(u)
        for v in rd[u]:
            indeg[v] -= 1
            if indeg[v] == 0: q.append(v)
    assert len(o) == n, "unit graph has a cycle"
    return o

unit_rows, sched = [], {}
for g, mode in [(g, mo) for g in K1_GOALS for mo in ("depth", "band")]:
    U, Dp = units_for(g) if mode == "depth" else units_band(g)
    n = len(U)
    order = topo(n, Dp)
    h = [u["lines"] / AUTHOR_LPH for u in U]
    stage, cpl = [0] * n, [0.0] * n
    for u in order:
        stage[u] = 1 + max([stage[d] for d in Dp[u]], default=0)
        cpl[u] = h[u] + max([cpl[d] for d in Dp[u]], default=0.0)
    width = collections.Counter(stage)
    res = {}
    for w in (1, 3, 6, 1000):
        mk, peak, _ = schedule(U, Dp, w)
        res[w] = (round(mk, 1), peak)
    barrier = {u: WAVE.get(U[i]["pkg"], 5 if not U[i]["pkg"].startswith("fincore/std") else 5) for i, u in enumerate(range(n))}
    resw = {}
    for w in (3, 6, 1000):
        mk, peak, _ = schedule(U, Dp, w, barrier)
        resw[w] = (round(mk, 1), peak)
    lb = fn_level_cp(g)
    ALPHA = 0.25   # assumed share of a unit's time that must wait for its dependencies (test and fix)
    acc = [0.0] * n
    for u in order:
        acc[u] = ALPHA * h[u] + max([acc[d] for d in Dp[u]], default=0.0)
    relaxed = {w: round(max(sum(h) / w, max(acc) + min(h)), 1) for w in (3, 6)}
    sched[g + ":" + mode] = dict(fn_level_cp_hours=round(lb[0] / AUTHOR_LPH, 1), largest_scc=lb[1:], units=n, stages=max(stage), relaxed_makespan_alpha025=relaxed, total_hours=round(sum(h), 1),
                    critical_path_hours=round(max(cpl), 1), makespan=res, makespan_waves=resw,
                    stage_width=dict(sorted(width.items())))
    cpath, x = [], max(range(n), key=lambda u: cpl[u])
    while x is not None:
        cpath.append(U[x]["id"])
        x = max(Dp[x], key=lambda d: cpl[d], default=None)
    sched[g + ":" + mode]["critical_units"] = list(reversed(cpath))
    for w in (3, 6):
        lg = []
        schedule(U, Dp, w, log=lg)
        out("schedule_%s_%s_%d.tsv" % (g, mode, w), sorted((round(s_, 2), round(e_, 2), U[u]["id"], int(round(U[u]["lines"])), stage[u],
            ",".join(sorted(U[d]["id"] for d in Dp[u]))) for u, s_, e_ in lg), ["start_h", "end_h", "unit", "est_lines", "stage", "depends_on"])
    if g in ("G_verify", "G_compile"):
        nodes_ = needed[g]
        comps_ = tarjan(nodes_, {a: succ[a] for a in nodes_})
        out("unit_members_%s_%s.tsv" % (g, mode), sorted((u["id"], f, func[f]["lines"], func[f]["file"]) for u in U for i in u["comps"] for f in comps_[i]),
            ["unit", "func", "lines", "file"])
    for i, u in enumerate(U):
        unit_rows.append((g + ":" + mode, u["id"], int(round(u["lines"])), round(h[i], 2), stage[i],
                          ",".join(sorted(U[d]["id"] for d in Dp[i])), WAVE.get(u["pkg"], "-")))
out("units.tsv", unit_rows, ["goal", "unit", "est_lines", "hours", "stage", "depends_on", "old_wave"])
summary["schedule"] = sched

# ------------------------------------------------------------------ waves vs computed
wave_rows = []
for g in ["G_compile", "G_verify", "G_tools"]:
    E = pdep(g)
    P = set(NL[g])
    for p in sorted(set(WAVE) | P):
        w = WAVE.get(p, "-")
        if p in P:
            bad = [q for q in E.get(p, ()) if q in WAVE and w != "-" and WAVE[q] >= w]
            wave_rows.append((g, p, w, "needed", est(g, p), ",".join(sorted(bad))))
        else:
            wave_rows.append((g, p, w, "NOT needed", 0, ""))
out("waves_vs_model.tsv", wave_rows, ["goal", "pkg", "old_wave", "state", "est_lines", "deps_in_same_or_later_wave"])

# ------------------------------------------------------------------ R14 deletable_after
del_rows = []
for p in OURS_PKGS:
    st = {s: next(r[2] for r in dead_rows if r[0] == s and r[1] == p) for s in SCEN}
    if st["literal"] == "dead": when = "now (dead today)"
    elif st["strict"] == "dead": when = "now, after deleting other commands at the dispatch level"
    elif st["trim"] == "dead": when = "now, after deleting the Go branches of runHighBuild"
    elif st["trim_x64"] == "dead": when = "now, after also deleting the non-x64 targets from K0"
    elif st["min"] == "dead": when = "now, after also deleting verify.RunAll and non-amd64 backends from finc build"
    else: when = "fixed point of G_verify (K0 and finc retire)"
    del_rows.append((p, when, package[p]["lines"], package[p]["test"]))
out("deletable_after.tsv", del_rows, ["pkg", "earliest", "lines_non_test", "lines_test"])


# ------------------------------------------------------------------ witness paths (why a package is needed)
def witness(g, pkg):
    from collections import deque
    prev = {}
    q = deque()
    for r in root[g]:
        if r in needed[g]: prev[r] = None; q.append(r)
    while q:
        a = q.popleft()
        if func[a]["pkg"] == pkg:
            path = []
            while a: path.append(a); a = prev[a]
            return list(reversed(path))
        for b in sorted(succ[a]):
            if b in needed[g] and b not in prev:
                prev[b] = a; q.append(b)
    return []
wrows = []
for g in ["G_compile", "G_verify"]:
    for p in sorted(NL[g]):
        wrows.append((g, p, " -> ".join(witness(g, p))))
for s_, a_ in [("trim", "K0_hm_trim"), ("finc", "finc_build")]:
    for p in ["fverify/verify", "fsolve/chc", "fsolve/crown", "fcodegen/backend/aarch64", "fcodegen/backend/riscv64", "fcodegen/backend/wgsl", "fcodegen/backend/wasm"]:
        if p in NL.get(a_, {}) or any(func[f]["pkg"] == p for f in needed[a_]):
            wrows.append((a_, p, " -> ".join(witness(a_, p))))
out("witness.tsv", wrows, ["goal", "pkg", "shortest_call_path_from_a_root"])

summary["func_count"] = len(func)
summary["call_edges"] = len(calls_src)
summary["region_edges"] = sum(1 for v in calls_src.values() if v == "region")
json.dump(summary, open(os.path.join(D, "summary.json"), "w"), indent=1, default=list)
for g in K1_GOALS:
    s = summary[g]
    print(g, "pkgs", s["pkgs"], "funcs", s["funcs"], "func_lines", s["func_lines"], "est", s["est_lines"],
          "ours", s["est_lines_ours"], "layers", s["layers"], "cp_lines", s["critical_path_lines"], "rec", s["recursive_groups"], s["recursive_groups_gt8"])
    print("   ", sched[g + ":depth"]); print("   ", sched[g + ":band"])
print(summary["only_via_totals"])
