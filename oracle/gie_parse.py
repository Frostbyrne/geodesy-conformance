#!/usr/bin/env python3
"""Extract reference cases from PROJ's own gie regression files (test/gie/*.gie).

Source: OSGeo/PROJ git, pinned SHA (see PROJ_SHA below / third_party/PROJ-gie.sha).
Semantics mirrored from src/apps/gie.cpp at that SHA:
  * 'operation' resets direction to forward; 'tolerance' persists until changed (default 0.5 mm);
  * tolerance units: km|m|dm|cm|mm|um|nm (default m); 'deg'/'rad' scaled by 111319.4908 m/deg;
  * linear output: 3D Euclidean distance (output units); angular output: geodesic distance (proj_lpz_dist).
Only single operations of the requested methods, without grids, are kept.  'expect failure',
'roundtrip', and 4D/time-dependent tests are skipped.  Each case keeps the gie tolerance.

Usage: python oracle/gie_parse.py <path-to-PROJ-checkout> > cases/gie.jsonl
"""
import sys, os, re, json, math, subprocess

FAMILY = {"tmerc": "TM", "etmerc": "TM", "utm": "UTM", "lcc": "LCC", "merc": "Mercator",
          "webmerc": "PseudoMercator", "stere": "Stereographic", "ups": "PolarStereo",
          "sterea": "ObliqueStereo", "aea": "Albers", "laea": "LAEA", "krovak": "Krovak",
          "omerc": "HOM", "cass": "Cassini", "eqc": "EqC", "cart": "Geocentric",
          "geocent": "Geocentric", "helmert": "Helmert", "molodensky": "Molodensky"}
PIPELINE_ONLY = {"cart", "helmert", "molodensky"}
ELLPS_KEYS = {"ellps", "a", "b", "rf", "f", "R", "es", "e", "R_A", "R_V", "R_a", "R_g", "R_h",
              "R_lat_a", "R_lat_g", "datum", "towgs84", "pm"}
SKIP_KEYS = {"init", "step", "nadgrids", "geoidgrids", "grids", "t_epoch", "dx_dt"}
UNITS = {"km": 1e3, "m": 1.0, "dm": 0.1, "cm": 0.01, "mm": 1e-3, "um": 1e-6, "nm": 1e-9}
GRS80_DEG = 111319.4908

def parse_tol(s):
    m = re.match(r"\s*([-+0-9._eE]+)\s*([a-z]*)", s)
    v = float(m.group(1).replace("_", ""))
    u = m.group(2) or "m"
    if u in UNITS: return v * UNITS[u]
    if u == "deg": return v * GRS80_DEG
    if u == "rad": return v * GRS80_DEG * 57.29577951308232
    return v

def parse_coord(s):
    s = s.split("#")[0]
    try:
        return [float(t.replace("_", "")) for t in s.split()]
    except ValueError:
        return None

def tokens(op):
    out = []
    for t in op.split():
        t = t.lstrip("+")
        if not t: continue
        out.append(t)
    # glue "x = 1" style
    glued, i = [], 0
    while i < len(out):
        if i + 2 < len(out) and out[i + 1] == "=":
            glued.append(out[i] + "=" + out[i + 2]); i += 3
        else:
            glued.append(out[i]); i += 1
    return glued

def directives(path):
    """yield (lineno, keyword, args) inside <gie> ... </gie>, joining continuation lines"""
    inside, cur = False, None
    for no, raw in enumerate(open(path, encoding="utf-8", errors="replace"), 1):
        line = raw.rstrip("\n")
        if re.search(r"<gie(-strict)?>", line): inside = True; continue
        if re.search(r"</gie(-strict)?>", line):
            if cur: yield cur
            inside, cur = False, None; continue
        if not inside: continue
        st = line.strip()
        if not st or st.startswith("#") or st.startswith("---") or st.startswith("==="):
            if cur and (not st or st.startswith("---") or st.startswith("===")):
                yield cur; cur = None
            continue
        m = re.match(r"^([a-z_]+)\b(.*)$", line)
        if m and not line[0].isspace():
            if cur: yield cur
            cur = [no, m.group(1), m.group(2).split("#")[0].strip().rstrip("\\").strip()]
        elif cur:  # continuation line
            cur[2] += " " + st.split("#")[0].strip().rstrip("\\").strip()
    if cur: yield cur

def main():
    root = sys.argv[1]
    sha = subprocess.check_output(["git", "-C", root, "rev-parse", "HEAD"], text=True).strip()
    files = sys.argv[2:] or ["builtins.gie", "more_builtins.gie"]
    n = 0; skipped = {}
    for fn in files:
        path = os.path.join(root, "test", "gie", fn)
        tol = 5e-4; direction = "forward"; op = None; opline = 0; keep = False; acc = None; acc_line = 0
        for no, kw, args in directives(path):
            if kw == "operation":
                op, opline, direction, acc = args, no, "forward", None
                toks = tokens(op)
                keys = {t.split("=")[0] for t in toks}
                pname = next((t.split("=")[1] for t in toks if t.startswith("proj=")), None)
                keep = (pname in FAMILY and not (keys & SKIP_KEYS) and "pipeline" not in toks
                        and not any(t.startswith("proj=") for t in toks[1:]))
                if pname == "helmert" and keys & {"dx", "dy", "dz", "drx", "dry", "drz", "ds", "theta", "t_obs"}:
                    keep = False  # time-dependent / 2D helmert: out of scope
                if not keep:
                    skipped[pname] = skipped.get(pname, 0) + 1
                cur_toks, cur_p = toks, pname
            elif kw == "tolerance":
                tol = parse_tol(args)
            elif kw == "direction":
                direction = "inverse" if args.strip()[:1].lower() in "ir" else "forward"
            elif kw == "accept":
                acc, acc_line = parse_coord(args), no
            elif kw == "expect":
                if not keep or acc is None or args.strip().startswith("failure"):
                    continue
                exp = parse_coord(args)
                if exp is None: continue
                if any(math.isnan(v) for v in acc + exp): continue  # NaN propagation tests: out of scope
                p = cur_p
                three_d = p in ("cart", "geocent", "helmert", "molodensky")
                if not three_d and (len(acc) > 2 and any(v != 0 for v in acc[2:]) ):
                    pass  # z passes through projections; keep 2D
                if len(acc) == 4 and acc[3] != 0 and p == "helmert":
                    continue
                dim = 3 if three_d else 2
                a_in = (acc + [0.0] * 4)[:dim]; e_out = (exp + [0.0] * 4)[:dim]
                # angular side: projections take lon/lat degrees on the forward side
                geog_in = (direction == "forward") != (p in ("cart", "geocent") and False)
                if p in ("cart", "geocent"):
                    src_kind, dst_kind = ("geographic", "geocentric") if direction == "forward" else ("geocentric", "geographic")
                elif p == "helmert":
                    src_kind = dst_kind = "geocentric"
                elif p == "molodensky":
                    src_kind = dst_kind = "geographic"
                else:
                    src_kind, dst_kind = ("geographic", "projected") if direction == "forward" else ("projected", "geographic")
                ell = [t for t in cur_toks if t.split("=")[0] in ELLPS_KEYS and not t.startswith("pm=")]
                if not any(t.split("=")[0] in ("ellps", "a", "R", "datum") for t in ell):
                    ell = ["ellps=GRS80"]
                # gie feeds Greenwich longitudes even when the operation has +pm, so the geographic
                # CRS carries no +pm; operations without an ellipsoid get PROJ's default (GRS80) explicitly.
                op_toks = list(cur_toks)
                if not any(t.split("=")[0] in ("ellps", "a", "R", "datum") for t in op_toks):
                    op_toks.append("ellps=GRS80")
                crs_op = None if p in PIPELINE_ONLY else " ".join("+" + t for t in op_toks) + " +no_defs"
                geog = None if p in PIPELINE_ONLY else " ".join("+" + t for t in ["proj=longlat"] + ell) + " +no_defs"
                if p in ("cart",):
                    crs_op = None
                if p == "geocent":
                    crs_op = " ".join("+" + t for t in cur_toks) + " +no_defs"
                if any("/" in t for t in op_toks):
                    crs_op = geog = None  # e.g. +to_meter=2.0/0.2: accepted by operations, not by CRS strings
                src_def, dst_def = (geog, crs_op) if direction == "forward" else (crs_op, geog)
                n += 1
                case = dict(source="PROJ-gie", doc="PROJ test/gie/" + fn, revision="git " + sha,
                            section="operation at line %d" % opline, page="line %d" % acc_line,
                            method="+proj=" + p, family=FAMILY[p], category="normative",
                            id="gie/%s/L%d" % (fn.replace(".gie", ""), acc_line),
                            direction=direction, src={"epsg": None, "proj4": src_def},
                            dst={"epsg": None, "proj4": dst_def},
                            pipeline=" ".join("+" + t for t in cur_toks), pipeline_dir=direction,
                            input=a_in, expect=e_out, src_kind=src_kind, dst_kind=dst_kind,
                            tol=dict(mode="distance", value=tol, unit="m (output linear unit; geodesic m for angular output)"),
                            notes="gie operation: " + op)
                print(json.dumps(case))
                acc = None
    print("gie cases: %d (sha %s); skipped operations by proj: %s" % (n, sha, json.dumps(skipped)), file=sys.stderr)

main()
