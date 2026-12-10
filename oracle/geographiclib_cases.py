#!/usr/bin/env python3
"""Independent high-accuracy reference cases from GeographicLib.

* C++ GeographicLib v2.5 (git b0719910, built locally into third_party/, used through oracle/glref):
    - TransverseMercatorExact (Lee 1976 / Karney 2011 exact TM, extendp) for UTM,
    - PolarStereographic (closed form) for UPS and polar stereographic variant B,
    - Geocentric for geographic <-> geocentric.
* Python geographiclib 2.1 (pip, pinned) Geodesic.WGS84 for geodesic-derived checks
  (meridian arc => EqC northing and UTM northing on the central meridian).
Tolerances: 1 mm (geodesic distance for geographic output, Euclidean for projected/geocentric)
for TM within +-4 deg of the central meridian and for all other families; TM points further than
4 deg from the CM are tagged category=extended-range (informational, still 1 mm reported).
Usage: python oracle/geographiclib_cases.py > cases/geographiclib.jsonl
"""
import sys, os, json, math, subprocess
from geographiclib.geodesic import Geodesic

HERE = os.path.dirname(os.path.abspath(__file__))
A, F = 6378137.0, 1 / 298.257223563
FSTR = repr(F)
glp = subprocess.Popen([os.path.join(HERE, "glref")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

def gl(cmd):
    glp.stdin.write(cmd + "\n"); glp.stdin.flush()
    out = glp.stdout.readline().split()
    if out[0] == "ERR": raise RuntimeError(" ".join(out))
    return [float(v) for v in out]

def wrap(lon):
    return (lon + 180.0) % 360.0 - 180.0 if not -180.0 <= lon <= 180.0 else lon

cases = []
SRCDOC = {"GeographicLib-C++": ("GeographicLib C++ v2.5 (git b0719910da478da8e8885f52a580ac3a754a4b65)",),
          "GeographicLib-geodesic": ("geographiclib (Python) 2.1, Geodesic.WGS84",)}

def add(cid, src_name, cls, method, family, category, src, dst, inp, exp, src_kind, dst_kind, notes=""):
    for direction, s, d, i, e, sk, dk in (("forward", src, dst, inp, exp, src_kind, dst_kind),
                                          ("inverse", dst, src, exp, inp, dst_kind, src_kind)):
        cases.append(dict(source=src_name, doc=SRCDOC[src_name][0], revision="pinned", section=cls, page="",
                          method=method, family=family, category=category,
                          id="%s/%s" % (cid, "fwd" if direction == "forward" else "inv"),
                          direction=direction, src=s, dst=d, pipeline=None, input=i, expect=e,
                          src_kind=sk, dst_kind=dk,
                          tol=dict(mode="distance", value=0.001, unit="m"), notes=notes))

W84 = {"epsg": "EPSG:4326", "proj4": "+proj=longlat +datum=WGS84 +no_defs"}

# ---------------- UTM via TransverseMercatorExact ----------------
lats_n = [0.0, 0.5, 10.0, 30.0, 45.0, 60.0, 72.0, 80.0, 84.0, 86.0, 88.0, 89.5]
dls = [-3.9, -3.0, -2.0, -1.0, -0.5, 0.0, 0.5, 1.0, 2.0, 3.0, 3.9]
for zone in (1, 2, 17, 31, 33, 60):
    cm = -183 + 6 * zone
    for south in (False, True):
        epsg = "EPSG:%d" % ((32700 if south else 32600) + zone)
        p4 = "+proj=utm +zone=%d%s +datum=WGS84 +units=m +no_defs" % (zone, " +south" if south else "")
        dst = {"epsg": epsg, "proj4": p4}
        FN = 10000000.0 if south else 0.0
        for la in lats_n:
            lat = -la if south else la
            for dl in dls:
                lon = wrap(cm + dl)
                x, y = gl("tm %r %s 0.9996 %r %r %r" % (A, FSTR, float(cm), lat, lon))
                note = "antimeridian" if abs(abs(cm + dl) - 180) < 4.0 and abs(cm + dl) >= 179.0 else ""
                if abs(lat) > 84: note = (note + " polar(|lat|>84)").strip()
                add("gl/utm/z%d%s/lat%g/dl%g" % (zone, "S" if south else "N", lat, dl), "GeographicLib-C++",
                    "TransverseMercatorExact", "Transverse Mercator (UTM)", "UTM", "normative", W84, dst,
                    [lon, lat], [x + 500000.0, y + FN], "geographic", "projected", note)
        # exactly +-180 inputs
        if zone in (1, 60):
            for lon in (180.0, -180.0):
                for la in (0.0, 30.0, 60.0):
                    lat = -la if south else la
                    x, y = gl("tm %r %s 0.9996 %r %r %r" % (A, FSTR, float(cm), lat, lon))
                    add("gl/utm/z%d%s/lat%g/lon%g" % (zone, "S" if south else "N", lat, lon), "GeographicLib-C++",
                        "TransverseMercatorExact", "Transverse Mercator (UTM)", "UTM", "normative", W84, dst,
                        [lon, lat], [x + 500000.0, y + FN], "geographic", "projected", "antimeridian lon=%g" % lon)
# extended range: 5..40 deg from CM (series TM implementations are expected to degrade)
for zone in (1, 31):
    cm = -183 + 6 * zone
    for south in (False, True):
        dst = {"epsg": "EPSG:%d" % ((32700 if south else 32600) + zone),
               "proj4": "+proj=utm +zone=%d%s +datum=WGS84 +units=m +no_defs" % (zone, " +south" if south else "")}
        FN = 10000000.0 if south else 0.0
        for la in (0.0, 10.0, 30.0, 50.0, 70.0):
            lat = -la if south else la
            for dl in (5.0, 8.0, 10.0, 15.0, 20.0, 25.0, 30.0, 35.0, 40.0, -40.0, -20.0):
                lon = wrap(cm + dl)
                x, y = gl("tm %r %s 0.9996 %r %r %r" % (A, FSTR, float(cm), lat, lon))
                add("gl/utm-ext/z%d%s/lat%g/dl%g" % (zone, "S" if south else "N", lat, dl), "GeographicLib-C++",
                    "TransverseMercatorExact", "Transverse Mercator (UTM)", "UTM", "extended-range", W84, dst,
                    [lon, lat], [x + 500000.0, y + FN], "geographic", "projected",
                    "extended-range: %g deg from CM (informational)" % dl)

# ---------------- UPS / polar stereographic variant A ----------------
for south in (False, True):
    dst = {"epsg": "EPSG:32761" if south else "EPSG:32661",
           "proj4": "+proj=ups%s +datum=WGS84 +units=m +no_defs" % (" +south" if south else "")}
    for la in (60.0, 70.0, 80.0, 84.0, 86.0, 88.0, 89.0, 89.9, 89.999, 90.0):
        lat = -la if south else la
        for lon in (-180.0, -135.0, -90.0, -45.0, 0.0, 30.0, 90.0, 179.5, 180.0):
            if la == 90.0 and lon != 0.0: continue
            x, y = gl("ps %r %s 0.994 %s %r %r" % (A, FSTR, "S" if south else "N", lat, lon))
            add("gl/ups/%s/lat%g/lon%g" % ("S" if south else "N", lat, lon), "GeographicLib-C++",
                "PolarStereographic", "Polar Stereographic (variant A)", "PolarStereo", "normative", W84, dst,
                [lon, lat], [x + 2e6, y + 2e6], "geographic", "projected",
                "pole: longitude undefined on inverse (geodesic-distance tolerance)" if la == 90.0 else "")

# ---------------- Polar stereographic variant B ----------------
for code, lat_ts, lon0, hemi, FE, FN, lats in (
        ("EPSG:3031", -71.0, 0.0, "S", 0.0, 0.0, (-60.0, -70.0, -71.0, -80.0, -89.0, -89.99)),
        ("EPSG:3413", 70.0, -45.0, "N", 0.0, 0.0, (60.0, 70.0, 75.0, 85.0, 89.0, 89.99)),
        ("EPSG:3032", -71.0, 70.0, "S", 6e6, 6e6, (-60.0, -75.0, -85.0, -89.9))):
    lat_0 = -90 if hemi == "S" else 90
    dst = {"epsg": code, "proj4": "+proj=stere +lat_0=%d +lat_ts=%r +lon_0=%r +k=1 +x_0=%r +y_0=%r +datum=WGS84 +units=m +no_defs"
           % (lat_0, lat_ts, lon0, FE, FN)}
    for lat in lats:
        for lon in (-180.0, -120.0, -45.0, 0.0, 60.0, 135.0, 180.0):
            x, y = gl("psb %r %s %r %r %s %r %r" % (A, FSTR, lat_ts, lon0, hemi, lat, lon))
            add("gl/stere-b/%s/lat%g/lon%g" % (code, lat, lon), "GeographicLib-C++", "PolarStereographic(SetScale)",
                "Polar Stereographic (variant B)", "PolarStereo", "normative", W84, dst,
                [lon, lat], [x + FE, y + FN], "geographic", "projected")

# ---------------- geographic <-> geocentric ----------------
G3 = {"epsg": "EPSG:4979", "proj4": "+proj=longlat +datum=WGS84 +no_defs"}
GC = {"epsg": "EPSG:4978", "proj4": "+proj=geocent +datum=WGS84 +units=m +no_defs"}
for lat in (-90.0, -60.0, -30.0, 0.0, 1e-9, 45.0, 53.8, 89.999, 90.0):
    for lon in (-180.0, -90.0, 0.0, 2.13, 120.0, 180.0):
        if abs(lat) == 90.0 and lon != 0.0: continue
        for h in (-1000.0, 0.0, 73.0, 10000.0, 1e6):
            X, Y, Z = gl("cart %r %s %r %r %r" % (A, FSTR, lat, lon, h))
            add("gl/geocentric/lat%g/lon%g/h%g" % (lat, lon, h), "GeographicLib-C++", "Geocentric",
                "Geographic/geocentric conversions", "Geocentric", "normative", G3, GC,
                [lon, lat, h], [X, Y, Z], "geographic", "geocentric")

# ---------------- geodesic-derived checks (meridian arc) ----------------
g = Geodesic.WGS84
EQC = {"epsg": "EPSG:4087", "proj4": "+proj=eqc +lat_ts=0 +lat_0=0 +lon_0=0 +x_0=0 +y_0=0 +datum=WGS84 +units=m +no_defs"}
for lat in (-89.9, -60.0, -30.0, -1.0, 0.0, 5.0, 30.0, 55.0, 75.0, 89.9):
    for lon in (-179.0, -10.0, 0.0, 10.0, 179.0):
        s = g.Inverse(0.0, lon, lat, lon)["s12"] * (1 if lat >= 0 else -1)
        add("gl/eqc-arc/lat%g/lon%g" % (lat, lon), "GeographicLib-geodesic", "Geodesic.Inverse (meridian arc)",
            "Equidistant Cylindrical", "EqC", "normative", W84, EQC,
            [lon, lat], [A * math.radians(lon), s], "geographic", "projected",
            "N = meridian arc length (geodesic), E = a*lambda")
for zone in (31, 1):
    cm = -183 + 6 * zone
    dst = {"epsg": "EPSG:%d" % (32600 + zone), "proj4": "+proj=utm +zone=%d +datum=WGS84 +units=m +no_defs" % zone}
    for lat in (0.0, 15.0, 45.0, 70.0, 84.0, 89.0):
        s = g.Inverse(0.0, cm, lat, cm)["s12"]
        add("gl/utm-cm-arc/z%d/lat%g" % (zone, lat), "GeographicLib-geodesic", "Geodesic.Inverse (meridian arc)",
            "Transverse Mercator (UTM)", "UTM", "normative", W84, dst, [float(cm), lat], [500000.0, 0.9996 * s],
            "geographic", "projected", "on CM: N = k0 * meridian arc length")

glp.stdin.close(); glp.wait()
for c in cases:
    print(json.dumps(c))
print("geographiclib cases:", len(cases), file=sys.stderr)
