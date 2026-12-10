#!/usr/bin/env python3
"""Group non-PASS rows of results/<impl>.jsonl into clusters (source, family, method, status, msg head).
Usage: python tools/clusters.py [impl ...]"""
import json, sys, glob, os, re, collections, math
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
names = sys.argv[1:] or sorted(os.path.basename(f)[:-6] for f in glob.glob(os.path.join(ROOT, "results", "*.jsonl")))
for n in names:
    cl = collections.OrderedDict()
    for l in open(os.path.join(ROOT, "results", n + ".jsonl")):
        r = json.loads(l)
        if r["status"] in ("EXTENDED_RANGE_INFO",): continue
        msg = re.sub(r"[-0-9.eE]{4,}", "#", (r.get("msg") or ""))[:70]
        k = (r["source"], r["family"], r["method"][:28], r["status"], msg)
        e = cl.setdefault(k, {"n": 0, "max": 0.0, "ex": r["id"]})
        e["n"] += 1
        em = r.get("err_m")
        if isinstance(em, float) and math.isfinite(em) and em > e["max"]: e["max"], e["ex"] = em, r["id"]
    print("=====", n)
    for k, e in sorted(cl.items(), key=lambda kv: (kv[0][3], kv[0][1])):
        print("  %-14s %-8s %-14s %-28s n=%-5d max=%-10.4g ex=%s %s" % (k[3], k[0][:8], k[1], k[2], e["n"], e["max"], e["ex"], k[4]))
