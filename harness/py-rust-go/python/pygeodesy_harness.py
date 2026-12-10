#!/usr/bin/env python3
"""geodesy-conformance harness: PyGeodesy (pure Python, independent of PROJ; Karney/Krueger based).
JSON lines in/out, one configuration per process.  PyGeodesy has no proj-string or general EPSG
parser, so this harness maps a fixed set of EPSG codes onto PyGeodesy's own APIs:
  EPSG:4326                     WGS 84 geographic (lon, lat[, h] degrees)
  EPSG:4978                     WGS 84 geocentric (pygeodesy.ecef.EcefKarney)
  EPSG:32601-32660/32701-32760  UTM north/south, zone forced to the CRS zone (toUtm8(..., zone=, strict=False))
  EPSG:32661 / EPSG:32761       UPS north/south (toUps8 / Ups.toLatLon)
  EPSG:3857                     Web Mercator (pygeodesy.webmercator)
All other CRSs / proj4 strings are rejected (reject) or not applicable (unsupported_form).
Every transform goes through WGS 84 geographic; there is no datum transformation.
Axis order: x = easting/longitude, y = northing/latitude.
"""
import sys, json, math, warnings
warnings.filterwarnings("ignore")
import pygeodesy
from pygeodesy import toUtm8, toUps8, Utm, Ups
from pygeodesy import webmercator as wm
from pygeodesy.ecef import EcefKarney
from pygeodesy.datums import Datums

_ECEF = EcefKarney(Datums.WGS84)


class Reject(Exception):
    pass


def kind(code):
    if code == 4326:
        return ("geog",)
    if code == 4978:
        return ("geocent",)
    if code == 3857:
        return ("wm",)
    if 32601 <= code <= 32660:
        return ("utm", code - 32600, "N")
    if 32701 <= code <= 32760:
        return ("utm", code - 32700, "S")
    if code == 32661:
        return ("ups", "N")
    if code == 32761:
        return ("ups", "S")
    raise Reject("EPSG:%d not mapped to a PyGeodesy API" % code)


def to_geog(k, x, y, z):
    """CRS -> (lon, lat, h)"""
    t = k[0]
    if t == "geog":
        return x, y, z
    if t == "geocent":
        r = _ECEF.reverse(x, y, z)
        return r.lon, r.lat, r.height
    if t == "wm":
        ll = wm.Wm(x, y).latlon2()
        return ll.lon, ll.lat, z
    if t == "utm":
        ll = Utm(k[1], k[2], x, y, datum=Datums.WGS84).toLatLon(LatLon=None, unfalse=True)
        return ll.lon, ll.lat, z
    if t == "ups":
        ll = Ups(0, k[1], x, y, datum=Datums.WGS84).toLatLon(LatLon=None, unfalse=True)
        return ll.lon, ll.lat, z
    raise Reject(t)


def from_geog(k, lon, lat, h):
    t = k[0]
    if t == "geog":
        return lon, lat, h
    if t == "geocent":
        r = _ECEF.forward(lat, lon, h)
        return r.x, r.y, r.z
    if t == "wm":
        w = wm.toWm(lat, lon)
        return w.x, w.y, h
    if t == "utm":
        u = toUtm8(lat, lon, datum=Datums.WGS84, zone=k[1], strict=False)
        if u.hemisphere != k[2]:   # the hemisphere is fixed by the CRS (false northing 0 or 10,000 km)
            n = u.northing + (10000000.0 if k[2] == "S" else -10000000.0)
            return u.easting, n, h
        return u.easting, u.northing, h
    if t == "ups":
        u = toUps8(lat, lon, datum=Datums.WGS84, pole=k[1], strict=False)
        return u.easting, u.northing, h
    raise Reject(t)


def handle(req):
    op = req.get("op")
    if op == "info":
        return {"impl": "PyGeodesy %s (pure Python)" % pygeodesy.version, "lineage": "independent",
                "proj_version": None, "config": "epsg-subset"}
    if op != "transform":
        return {"error": "bad op"}
    s, d = req.get("src"), req.get("dst")
    se = s if isinstance(s, str) else (s or {}).get("epsg")
    de = d if isinstance(d, str) else (d or {}).get("epsg")
    if not (se and de and str(se).upper().startswith("EPSG:") and str(de).upper().startswith("EPSG:")):
        return {"error": "unsupported_form"}
    try:
        ks, kd = kind(int(se.split(":")[1])), kind(int(de.split(":")[1]))
    except (Reject, ValueError) as e:
        return {"error": "reject:%s" % e, "used": "epsg"}
    out = []
    for p in req.get("pts", []):
        try:
            z = p[2] if len(p) >= 3 else 0.0
            lon, lat, h = to_geog(ks, float(p[0]), float(p[1]), z)
            r = from_geog(kd, lon, lat, h)
            r = [float(v) for v in r]
            if not all(math.isfinite(v) for v in r):
                out.append("err:non-finite result")
            else:
                out.append(r if len(p) >= 3 else r[:2])
        except Exception as e:
            out.append("err:%s" % str(e)[:200])
    return {"r": out, "used": "epsg"}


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
