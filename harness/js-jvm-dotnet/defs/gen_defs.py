#!/usr/bin/env python3
"""Generate WKT1 definitions for the ProjNet harness (ProjNet reads WKT only).

  epsg_wkt1.json : every EPSG code used in cases/*.jsonl -> `projinfo EPSG:x -o WKT1_GDAL
                   --single-line -q --boundcrs-to-wgs84` (TOWGS84 attached where PROJ's EPSG
                   database has a single Helmert to WGS 84; otherwise no TOWGS84).
  proj4_wkt1.json: every proj4 string used in cases/*.jsonl -> `projinfo "<proj4> +type=crs" -o WKT1_GDAL
                   --single-line -q` (no --boundcrs-to-wgs84: keeps proj4 semantics, i.e. a datum
                   shift only when the string carries +towgs84 / +datum).
Both record the projinfo/PROJ release and the EPSG dataset version from proj.db metadata.
The definitions are machine output of PROJ (the transform math in the harness is ProjNet's).
Usage (repo root): nice -n 19 python3 -I harness/js-jvm-dotnet/defs/gen_defs.py
"""
import glob, json, os, subprocess, sqlite3

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
OUT = os.path.join(ROOT, "harness", "js-jvm-dotnet", "defs")

def projinfo(defn, extra):
    p = subprocess.run(["projinfo", defn, "-o", "WKT1_GDAL", "--single-line", "-q"] + extra,
                       capture_output=True, text=True, timeout=60)
    w = p.stdout.strip()
    if p.returncode != 0 or not w:
        return None, (p.stderr.strip() or "projinfo failed")[:300]
    return w, None

def meta():
    _r = subprocess.run(["projinfo"], capture_output=True, text=True); rel = (_r.stdout + _r.stderr).splitlines()[0].strip()
    m = {"projinfo": rel}
    for d in ["/usr/share/proj/proj.db"]:
        if os.path.exists(d):
            con = sqlite3.connect("file:%s?mode=ro" % d, uri=True)
            for k, v in con.execute("select key, value from metadata where key like 'EPSG.%' or key like 'PROJ.%'"):
                m[k] = v
    return m

def main():
    codes, p4s = set(), set()
    for fn in sorted(glob.glob(os.path.join(ROOT, "cases", "*.jsonl"))):
        for line in open(fn):
            if not line.strip():
                continue
            c = json.loads(line)
            for side in ("src", "dst"):
                s = c.get(side) or {}
                if s.get("epsg"):
                    codes.add(s["epsg"])
                if s.get("proj4"):
                    p4s.add(s["proj4"])
    m = meta()
    e = {"_meta": dict(m, command="projinfo EPSG:x -o WKT1_GDAL --single-line -q --boundcrs-to-wgs84"), "defs": {}, "failed": {}}
    for code in sorted(codes):
        w, err = projinfo(code, ["--boundcrs-to-wgs84"])
        if not w and "Geographic 3D" in (err or ""):
            # WKT1 has no 3D geographic CRS: take the GEOGCS out of PROJ's COMPD_CS (ellipsoidal height as
            # vertical CRS) export.  ProjNet then treats a 3rd ordinate as ellipsoidal height.
            c, err2 = projinfo(code, ["--boundcrs-to-wgs84", "--allow-ellipsoidal-height-as-vertical-crs"])
            if c and c.startswith("COMPD_CS[") and "GEOGCS[" in c:
                i = c.index("GEOGCS["); depth = 0
                for j in range(i, len(c)):
                    depth += c[j] == "["; depth -= c[j] == "]"
                    if depth == 0 and c[j] == "]":
                        break
                w = c[i:j + 1]
                e.setdefault("notes", {})[code] = "3D geographic: GEOGCS taken from COMPD_CS export"
        (e["defs"] if w else e["failed"])[code] = w or err
    p = {"_meta": dict(m, command='projinfo "<proj4> +type=crs" -o WKT1_GDAL --single-line -q'), "defs": {}, "failed": {}}
    for s in sorted(p4s):
        defn = s if "+type=crs" in s else s + " +type=crs"   # otherwise projinfo reads it as an operation
        w, err = projinfo(defn, [])
        (p["defs"] if w else p["failed"])[s] = w or err
    for name, obj in (("epsg_wkt1.json", e), ("proj4_wkt1.json", p)):
        with open(os.path.join(OUT, name), "w") as f:
            json.dump(obj, f, indent=1, sort_keys=True)
        print(name, len(obj["defs"]), "defs,", len(obj["failed"]), "failed")

main()
