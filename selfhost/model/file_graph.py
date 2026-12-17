#!/usr/bin/env python3
"""File-level graph inside the big packages: are the files of one package independent enough to be written in parallel?"""
import collections, sys
sys.argv = [sys.argv[0]]
HERE = __file__.rsplit("/", 1)[0]
_src = open(HERE + "/model.py").read()
exec(_src.split("# ------------------------------------------------------------------ R3 needed lines")[0])
_t = _src.index("def tarjan("); exec(_src[_t:_src.index("summary = {}")])
g = "G_verify"
for P in ["fmir/highmir", "fverify/highverify", "fcodegen/backend/x64", "fcodegen/tval", "fmir/ir"]:
    fl = collections.Counter(); E = collections.defaultdict(set)
    for f in needed[g]:
        if func[f]["pkg"] != P: continue
        fl[func[f]["file"]] += func[f]["lines"]
        for b in succ[f]:
            if b in needed[g] and func[b]["pkg"] == P and func[b]["file"] != func[f]["file"]:
                E[func[f]["file"]].add(func[b]["file"])
    comps = tarjan(set(fl), E)
    print("==", P, "files", len(fl), "file SCCs", len(comps), "largest SCC lines", max(sum(fl[x] for x in c) for c in comps))
    for c in comps:
        if len(c) > 1: print("   cycle:", sum(fl[x] for x in c), sorted(x.rsplit("/", 1)[1] for x in c))
    lay = {}; cp = {}
    for c in comps:
        deps = set(d for x in c for d in E[x] if d not in c)
        lay[tuple(c)] = 1 + max([lay[k] for k in lay if set(k) & deps], default=0)
        cp[tuple(c)] = sum(fl[x] for x in c) + max([cp[k] for k in cp if set(k) & deps], default=0)
    print("   file-level layers", max(lay.values()), "file-level critical path lines", max(cp.values()))
