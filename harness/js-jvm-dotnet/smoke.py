#!/usr/bin/env python3
"""Smoke test for every impl registered in harness/js-jvm-dotnet/impls.json.
Run from the repo root:  nice -n 19 .venv/bin/python -I harness/js-jvm-dotnet/smoke.py [name ...]
Compares against pyproj (PROJ) as a sanity reference only (not the oracle)."""
import json, os, subprocess, sys, math

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.join(ROOT, "harness", "js-jvm-dotnet")

P4 = {
    "EPSG:4326": "+proj=longlat +datum=WGS84 +no_defs",
    "EPSG:32631": "+proj=utm +zone=31 +datum=WGS84 +units=m +no_defs",
    "EPSG:3857": "+proj=merc +a=6378137 +b=6378137 +lat_ts=0 +lon_0=0 +x_0=0 +y_0=0 +k=1 +units=m +nadgrids=@null +wktext +no_defs",
    "EPSG:3031": "+proj=stere +lat_0=-90 +lat_ts=-71 +lon_0=0 +x_0=0 +y_0=0 +datum=WGS84 +units=m +no_defs",
}
CASES = [("EPSG:4326", "EPSG:32631", [[3, 51], [2.9, 84]]),
         ("EPSG:4326", "EPSG:3857", [[179.999, 85]]),
         ("EPSG:4326", "EPSG:3031", [[0, -89.9]])]

def ref(s, d, pts):
    try:
        from pyproj import Transformer
        t = Transformer.from_crs(s, d, always_xy=True)
        return [list(t.transform(*p)) for p in pts]
    except Exception as e:
        return "pyproj unavailable: %s" % e

def main():
    impls = json.load(open(os.path.join(HERE, "impls.json")))
    want = set(sys.argv[1:])
    for im in impls:
        if want and im["name"] not in want:
            continue
        p = subprocess.Popen(im["cmd"], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        def ask(o):
            p.stdin.write(json.dumps(o) + "\n"); p.stdin.flush()
            return json.loads(p.stdout.readline())
        print("==", im["name"], json.dumps(ask({"op": "info"})))
        for s, d, pts in CASES:
            req = {"op": "transform", "src": {"epsg": s, "proj4": P4[s], "wkt": None},
                   "dst": {"epsg": d, "proj4": P4[d], "wkt": None}, "pipeline": None, "pts": pts}
            r = ask(req)
            rf = ref(s, d, pts)
            print("  %s -> %s  %s" % (s, d, json.dumps(r)))
            if isinstance(rf, list) and "r" in r:
                for g, e in zip(r["r"], rf):
                    if isinstance(g, list):
                        print("     diff vs pyproj: dx=%.3e dy=%.3e m" % (g[0] - e[0], g[1] - e[1]))
        print("  bad-json ->", ask({"op": "transform", "src": {"epsg": "EPSG:999999", "proj4": "+proj=nonsense"},
                                     "dst": {"epsg": "EPSG:4326", "proj4": P4["EPSG:4326"]}, "pts": [[0, 0]]}))
        p.stdin.close(); p.wait(timeout=60)

main()
