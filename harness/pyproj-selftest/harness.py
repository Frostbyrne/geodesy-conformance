#!/usr/bin/env python3
"""geodesy-conformance harness: pyproj (PROJ).  JSON lines in/out, one library configuration per process.

argv: --prefer epsg|proj4|pipeline   (default epsg: use EPSG codes when both src and dst have them,
       else proj4 strings, else wkt, else the explicit pipeline)
Request : {"op":"transform","src":{"epsg":..,"proj4":..,"wkt":..},"dst":{...},
           "pipeline":"<PROJ pipeline or null>","pipeline_dir":"forward|inverse","pts":[[x,y(,z)],...]}
Response: {"r":[[x,y(,z)] | "err:<msg>",...],"used":"epsg|proj4|wkt|pipeline"}
          or {"error":"reject:<msg>","used":..} when the CRS/operation cannot be instantiated,
          or {"error":"unsupported_form"} when no usable definition is supplied.
Axis order is normalised with always_xy=True (x=easting/longitude, y=northing/latitude, degrees).
"""
import sys, json, math, argparse, warnings
warnings.filterwarnings("ignore")
import pyproj
from pyproj import Transformer, CRS

ap = argparse.ArgumentParser()
ap.add_argument("--prefer", default="epsg", choices=["epsg", "proj4", "pipeline"])
args = ap.parse_args()

_cache = {}

def pick(req):
    s, d = req.get("src") or {}, req.get("dst") or {}
    order = {"epsg": ["epsg", "proj4", "wkt", "pipeline"],
             "proj4": ["proj4", "wkt", "epsg", "pipeline"],
             "pipeline": ["pipeline", "epsg", "proj4", "wkt"]}[args.prefer]
    for form in order:
        if form == "pipeline":
            if req.get("pipeline"):
                return form, req["pipeline"], req.get("pipeline_dir", "forward")
        elif s.get(form) and d.get(form):
            return form, s[form], d[form]
    return None, None, None

def crs3(defn, want3d):
    c = CRS.from_user_input(defn)
    # a proj4 '+proj=longlat' string is 2D in PROJ; when heights are supplied, promote to 3D so that
    # ellipsoidal heights are transformed instead of passed through unchanged.
    if want3d and c.is_geographic and len(c.axis_info) == 2:
        c = c.to_3d()
    return c

def get_transformer(form, a, b, want3d=False):
    key = (form, a, b, want3d)
    if key not in _cache:
        if form == "pipeline":
            _cache[key] = Transformer.from_pipeline(a)
        else:
            _cache[key] = Transformer.from_crs(crs3(a, want3d), crs3(b, want3d), always_xy=True)
    return _cache[key]

def handle(req):
    op = req.get("op")
    if op == "info":
        return {"impl": "pyproj %s (PROJ %s)" % (pyproj.__version__, pyproj.proj_version_str),
                "lineage": "wraps-PROJ", "proj_version": pyproj.proj_version_str,
                "config": "prefer=" + args.prefer}
    if op != "transform":
        return {"error": "bad op"}
    form, a, b = pick(req)
    if form is None:
        return {"error": "unsupported_form"}
    try:
        t = get_transformer(form, a, b, any(len(p) >= 3 for p in req.get("pts", [])))
    except Exception as e:
        return {"error": "reject:%s" % str(e)[:300], "used": form}
    direction = "FORWARD"
    if form == "pipeline" and b == "inverse":
        direction = "INVERSE"
    out = []
    for p in req.get("pts", []):
        try:
            if len(p) >= 3:
                r = t.transform(p[0], p[1], p[2], direction=direction, errcheck=True)
            else:
                r = t.transform(p[0], p[1], direction=direction, errcheck=True)
            if not all(math.isfinite(v) for v in r):
                out.append("err:non-finite result")
            else:
                out.append([float(v) for v in r])
        except Exception as e:
            out.append("err:%s" % str(e)[:200])
    return {"r": out, "used": form}

for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    try:
        resp = handle(json.loads(line))
    except Exception as e:  # never crash
        resp = {"error": "harness:%s" % str(e)[:300]}
    sys.stdout.write(json.dumps(resp) + "\n")
    sys.stdout.flush()
