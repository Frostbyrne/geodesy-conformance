#!/usr/bin/env python3
"""Reference cases transcribed from the worked examples of IOGP Publication 373-7-2,
Geomatics Guidance Note 7 part 2, "Coordinate Conversions and Transformations including Formulas".

Revision used: "Revised - September 2019" (PDF creation date 2019-09-19), retrieved 2026-12-10 from
https://www.iogp.org/wp-content/uploads/2019/09/373-07-02.pdf (NOT committed; IOGP copyright).
The newest revision listed at epsg.org (ver 75, Nov 2026) is only distributed behind a
registration form (name/company/e-mail) on idms.iogp.org, which this automated project does not fill in.
=> All page/section numbers below refer to the September 2019 revision.

Only numeric example values are recorded (facts), each with section + page.
Tolerance rule (never tighter than the source): one unit in the last published decimal of the
expected output (e.g. 0.01 m when the document prints centimetres; 0.001" when it prints 0.001").
Inverse cases take the published reverse-calculation input (usually the rounded forward output).

Run:  python oracle/g72_cases.py > cases/g72.jsonl
"""
import json, math, sys
from fractions import Fraction as Fr

DOC = "IOGP 373-7-2 (Guidance Note 7-2)"
REV = "September 2019"

def dms(d, m=0, s="0", sign=1):
    """exact decimal degrees from D M S (S as string to avoid float noise)"""
    v = Fr(d) + Fr(m, 60) + Fr(s) / 3600
    return float(sign * v)

def fmt(x):  # decimal degree string for proj4 definitions (17 sig. digits)
    return repr(float(x))

US_FT = 1200 / 3937
CLARKE_LINK = 0.201166195164      # EPSG UoM 9039
CLARKE_FOOT = 0.3047972654        # EPSG UoM 9005

cases = []

def add(cid, method, family, section, page, src, dst, fwd_in, fwd_out, tol_proj, tol_geog,
        inv_in=None, inv_out=None, notes="", out_units_to_m=1.0, pipeline=None, inv_pipeline=None,
        src_kind="geographic", dst_kind="projected", forward=True, inverse=True, tol_h=None):
    """src: geographic dict(epsg, proj4); dst: dict(epsg, proj4); fwd_in lon/lat(/h) in degrees."""
    base = dict(source="G7-2", doc=DOC, revision=REV, section=section, page=page,
                method=method, family=family, category="normative", notes=notes)
    def tol(kind):
        if kind == "geographic":
            t = dict(mode="component", xy=tol_geog, xy_unit="arcsec")
            if tol_h is not None: t.update(z=tol_h, z_unit="m")
            return t
        if kind == "geocentric":
            return dict(mode="component", xy=tol_proj, z=tol_proj, xy_unit="m", z_unit="m")
        return dict(mode="component", xy=tol_proj, xy_unit="crs_unit", unit_to_m=out_units_to_m)
    if forward:
        cases.append(dict(base, id=cid + "/fwd", direction="forward", src=src, dst=dst,
                          pipeline=pipeline, input=fwd_in, expect=fwd_out,
                          src_kind=src_kind, dst_kind=dst_kind, tol=tol(dst_kind)))
    if inverse:
        cases.append(dict(base, id=cid + "/inv", direction="inverse", src=dst, dst=src,
                          pipeline=inv_pipeline, input=inv_in if inv_in is not None else fwd_out,
                          expect=inv_out if inv_out is not None else fwd_in,
                          src_kind=dst_kind, dst_kind=src_kind, tol=tol(src_kind)))

def G(epsg, proj4): return {"epsg": epsg, "proj4": proj4}

# ---------------- 3.1.1.1 Lambert Conic Conformal (2SP) - NAD27 / Texas South Central
add("g72/lcc2sp/texas-sc", "Lambert Conic Conformal (2SP)", "LCC", "3.1.1.1", "19-20",
    G("EPSG:4267", "+proj=longlat +ellps=clrk66 +no_defs"),
    G("EPSG:32040", "+proj=lcc +lat_1=%s +lat_2=%s +lat_0=%s +lon_0=-99 +x_0=%s +y_0=0 +ellps=clrk66 +units=us-ft +no_defs"
      % (fmt(dms(28, 23)), fmt(dms(30, 17)), fmt(dms(27, 50)), repr(2000000 * US_FT))),
    [dms(96, 0, "0", -1), dms(28, 30, "0")], [2963503.91, 254759.80], 0.01, 0.001,
    out_units_to_m=US_FT, notes="output in US survey feet")

# ---------------- 3.1.1.2 LCC (1SP) - JAD69 / Jamaica National Grid
add("g72/lcc1sp/jamaica", "Lambert Conic Conformal (1SP)", "LCC", "3.1.1.2", "21",
    G("EPSG:4242", "+proj=longlat +ellps=clrk66 +no_defs"),
    G("EPSG:24200", "+proj=lcc +lat_1=18 +lat_0=18 +lon_0=-77 +k_0=1 +x_0=250000 +y_0=150000 +ellps=clrk66 +no_defs"),
    [dms(76, 56, "37.26", -1), dms(17, 55, "55.80")], [255966.58, 142493.51], 0.01, 0.01,
    notes="reverse output printed to 0.01\" (17°55'55.80\"N 76°56'37.26\"W) -> 0.01\" tolerance")

# ---------------- 3.1.1.4 LCC (2SP Belgium) - Belge 1972 / Belge Lambert 72
# proj4 form: the 29.2985" rotation cannot be written in +proj=lcc directly; the classic
# equivalent is lon_0 = lambda_F + a/n.  We record the classic EPSG:31370-style equivalent
# computed from the published constants (a = 29.2985", n from formula) -> flagged 'derived'.
add("g72/lcc2sp-belgium/belge72", "Lambert Conic Conformal (2SP Belgium)", "LCC", "3.1.1.4", "22-23",
    G("EPSG:4313", "+proj=longlat +ellps=intl +no_defs"),
    G("EPSG:31300", None),
    [dms(5, 48, "26.533"), dms(50, 40, "46.461")], [251763.20, 153034.13], 0.01, 0.001,
    notes="example uses rounded FE=150000.01 FN=5400088.44 (EPSG:31300 holds 150000.01256/5400088.4378: "
          "<=3 mm effect, inside 0.01 m tolerance). No exact proj4 form (29.2985\" grid rotation).")

# ---------------- 3.1.2.2 Krovak (North Orientated) - S-JTSK / Krovak East North
# example is referenced to Ferro; Ferro = 17°40'00"W exactly, so we use the Greenwich-based
# EPSG:4156 -> EPSG:5514 pair (lon_0 = 42°30' - 17°40' = 24°50' E of Greenwich).
kro = "+proj=krovak +lat_0=49.5 +lon_0=%s +alpha=%s +k=0.9999 +x_0=0 +y_0=0 +ellps=bessel +no_defs" % (
    fmt(dms(24, 50)), fmt(dms(30, 17, "17.30311")))
add("g72/krovak-north/sjtsk", "Krovak (North Orientated)", "Krovak", "3.1.2.2 (and 3.1.2.1)", "28-30",
    G("EPSG:4156", "+proj=longlat +ellps=bessel +no_defs"), G("EPSG:5514", kro),
    [dms(16, 50, "59.179"), dms(50, 12, "32.442")], [-568991.00, -1050538.64], 0.01, 0.001,
    inv_in=[-568990.995, -1050538.634],
    notes="DOUBTFUL: reverse input printed as (-568990.995, -1050538.634) which differs from the rounded "
          "forward output (-568991.00, -1050538.64) by 5-6 mm; we use the printed reverse input (effect "
          "<0.0002\", inside tolerance). Ferro->Greenwich longitude rotation folded into lon_0.")

# ---------------- 3.2.1 Mercator variant A - Makassar / NEIEZ
add("g72/merc-a/neiez", "Mercator (variant A)", "Mercator", "3.2.1 ex.1", "41",
    G("EPSG:4257", "+proj=longlat +ellps=bessel +no_defs"),
    G("EPSG:3002", "+proj=merc +lon_0=110 +k=0.997 +x_0=3900000 +y_0=900000 +ellps=bessel +no_defs"),
    [dms(120, 0, "0"), dms(3, 0, "0", -1)], [5009726.58, 569150.82], 0.01, 0.001)

# ---------------- Mercator variant B - Pulkovo 1942 / Caspian Sea Mercator
add("g72/merc-b/caspian", "Mercator (variant B)", "Mercator", "3.2.1 ex.2", "41-42",
    G("EPSG:4284", "+proj=longlat +ellps=krass +no_defs"),
    G("EPSG:3388", "+proj=merc +lat_ts=42 +lon_0=51 +x_0=0 +y_0=0 +ellps=krass +no_defs"),
    [dms(53, 0, "0"), dms(53, 0, "0")], [165704.29, 5171848.07], 0.01, 0.001,
    notes="document prints Northing first; recorded here as x=E, y=N")

# ---------------- Mercator variant C (no EPSG CRS; p.42)
a_k, f_k = 6378245.0, 1 / 298.3
e_k = math.sqrt(2 * f_k - f_k * f_k)
phiF = math.radians(42.0)
k0 = math.cos(phiF) / math.sqrt(1 - e_k**2 * math.sin(phiF)**2)
M = a_k * k0 * math.log(math.tan(math.pi / 4 + phiF / 2) * ((1 - e_k * math.sin(phiF)) / (1 + e_k * math.sin(phiF)))**(e_k / 2))
add("g72/merc-c/caspian-falseorigin", "Mercator (variant C)", "Mercator", "3.2.1 ex.3", "42",
    G(None, "+proj=longlat +ellps=krass +no_defs"),
    G(None, "+proj=merc +lat_ts=42 +lon_0=51 +x_0=0 +y_0=%r +ellps=krass +no_defs" % (-M)),
    [dms(53, 0, "0"), dms(53, 0, "0")], [165704.29, 1351950.22], 0.01, 0.001,
    notes="no EPSG CRS in example; proj4 form is DERIVED: y_0 = NF - M with M computed in closed form "
          "(%.4f; document prints M = 3819897.85)" % M)

# ---------------- 3.2.1.2 Popular Visualisation Pseudo-Mercator
add("g72/webmerc/3857", "Popular Visualisation Pseudo-Mercator", "PseudoMercator", "3.2.1.2", "45",
    G("EPSG:4326", "+proj=longlat +datum=WGS84 +no_defs"),
    G("EPSG:3857", "+proj=merc +a=6378137 +b=6378137 +lat_ts=0 +lon_0=0 +x_0=0 +y_0=0 +k=1 +units=m +nadgrids=@null +wktext +no_defs"),
    [dms(100, 20, "0", -1), dms(24, 22, "54.433")], [-11169055.58, 2800000.00], 0.01, 0.001,
    inv_in=[-11169055.58, 2810000.00], inv_out=[dms(100, 20, "0", -1), dms(24, 27, "48.889")],
    notes="reverse example is a different point (10 km north); its forward pair is tabulated on p.45")
add("g72/webmerc/3857-b", "Popular Visualisation Pseudo-Mercator", "PseudoMercator", "3.2.1.2 table", "45",
    G("EPSG:4326", "+proj=longlat +datum=WGS84 +no_defs"),
    G("EPSG:3857", "+proj=merc +a=6378137 +b=6378137 +lat_ts=0 +lon_0=0 +x_0=0 +y_0=0 +k=1 +units=m +nadgrids=@null +wktext +no_defs"),
    [dms(100, 20, "0", -1), dms(24, 27, "48.889")], [-11169055.58, 2810000.00], 0.01, 0.001, inverse=False)
# World Mercator comparison table (p.45): EPSG:3395 = Mercator variant A on WGS 84
for tag, lat, N in (("a", dms(24, 27, "48.889"), 2792311.49), ("b", dms(24, 22, "54.433"), 2782367.06)):
    add("g72/merc-a/3395-" + tag, "Mercator (variant A)", "Mercator", "3.2.1.2 table", "45",
        G("EPSG:4326", "+proj=longlat +datum=WGS84 +no_defs"),
        G("EPSG:3395", "+proj=merc +lon_0=0 +k=1 +x_0=0 +y_0=0 +datum=WGS84 +no_defs"),
        [dms(100, 20, "0", -1), lat], [-11169055.58, N], 0.01, 0.001)

# ---------------- 3.2.2 Cassini-Soldner - Trinidad 1903 / Trinidad Grid
a_cl = 20926348 * CLARKE_FOOT
b_cl = 20855233 * CLARKE_FOOT
add("g72/cass/trinidad", "Cassini-Soldner", "Cassini", "3.2.2", "46-47",
    G("EPSG:4302", "+proj=longlat +a=%r +b=%r +no_defs" % (a_cl, b_cl)),
    G("EPSG:30200", "+proj=cass +lat_0=%s +lon_0=%s +x_0=%r +y_0=%r +a=%r +b=%r +to_meter=%r +no_defs"
      % (fmt(dms(10, 26, "30")), fmt(dms(61, 20, "0", -1)), 430000 * CLARKE_LINK, 325000 * CLARKE_LINK,
         a_cl, b_cl, CLARKE_LINK)),
    [dms(62, 0, "0", -1), dms(10, 0, "0")], [66644.94, 82536.22], 0.01, 0.001,
    out_units_to_m=CLARKE_LINK, notes="output in Clarke's links (EPSG UoM 9039)")

# ---------------- 3.2.3.1 Transverse Mercator - OSGB 1936 / British National Grid
add("g72/tmerc/bng", "Transverse Mercator", "TM", "3.2.3.1", "54-55",
    G("EPSG:4277", "+proj=longlat +ellps=airy +no_defs"),
    G("EPSG:27700", "+proj=tmerc +lat_0=49 +lon_0=-2 +k=0.9996012717 +x_0=400000 +y_0=-100000 +ellps=airy +no_defs"),
    [dms(0, 30, "0"), dms(50, 30, "0")], [577274.99, 69740.50], 0.01, 0.001)

# ---------------- 3.2.4.1 Hotine Oblique Mercator variant B - Timbalai 1948 / RSO Borneo (m)
add("g72/omerc-b/borneo", "Hotine Oblique Mercator (variant B)", "HOM", "3.2.4.1", "62-63",
    G("EPSG:4298", "+proj=longlat +a=6377298.556 +rf=300.8017 +no_defs"),
    G("EPSG:29873", "+proj=omerc +lat_0=4 +lonc=115 +alpha=%s +gamma=%s +k=0.99984 +x_0=590476.87 +y_0=442857.65 +a=6377298.556 +rf=300.8017 +no_defs"
      % (fmt(dms(53, 18, "56.9537")), fmt(dms(53, 7, "48.3685")))),
    [dms(115, 48, "19.8196"), dms(5, 23, "14.1129")], [679245.73, 596562.78], 0.01, 0.001,
    inv_out=[dms(115, 48, "19.820"), dms(5, 23, "14.113")],
    notes="forward input printed to 0.0001\", reverse output to 0.001\" (rounded values used as inverse expectation)")

# ---------------- 3.2.5 Equidistant Cylindrical - WGS 84 / World Equidistant Cylindrical
add("g72/eqc/4087", "Equidistant Cylindrical", "EqC", "3.2.5", "67-68",
    G("EPSG:4326", "+proj=longlat +datum=WGS84 +no_defs"),
    G("EPSG:4087", "+proj=eqc +lat_ts=0 +lat_0=0 +lon_0=0 +x_0=0 +y_0=0 +datum=WGS84 +no_defs"),
    [dms(10, 0, "0"), dms(55, 0, "0")], [1113194.91, 6097230.31], 0.01, 0.001)

# ---------------- 3.3.1.1 Oblique Stereographic - Amersfoort / RD New
add("g72/sterea/rdnew", "Oblique Stereographic", "ObliqueStereo", "3.3.1.1", "72",
    G("EPSG:4289", "+proj=longlat +ellps=bessel +no_defs"),
    G("EPSG:28992", "+proj=sterea +lat_0=%s +lon_0=%s +k=0.9999079 +x_0=155000 +y_0=463000 +ellps=bessel +no_defs"
      % (fmt(dms(52, 9, "22.178")), fmt(dms(5, 23, "15.500")))),
    [dms(6, 0, "0"), dms(53, 0, "0")], [196105.283, 557057.739], 0.001, 0.001,
    inv_in=[196105.28, 557057.74], notes="forward printed to mm; reverse input printed rounded to cm")

# ---------------- 3.3.1.2 Polar Stereographic A - WGS 84 / UPS North
add("g72/stere-a/upsn", "Polar Stereographic (variant A)", "PolarStereo", "3.3.1.2", "75",
    G("EPSG:4326", "+proj=longlat +datum=WGS84 +no_defs"),
    G("EPSG:32661", "+proj=stere +lat_0=90 +lon_0=0 +k=0.994 +x_0=2000000 +y_0=2000000 +datum=WGS84 +no_defs"),
    [dms(44, 0, "0"), dms(73, 0, "0")], [3320416.75, 632668.43], 0.01, 0.001,
    notes="EPSG:32661 axes are (N,E) south-along-180E/90E; harness must normalise to x=E,y=N")

# ---------------- Polar Stereographic B - WGS 84 / Australian Antarctic Polar Stereographic
add("g72/stere-b/aat", "Polar Stereographic (variant B)", "PolarStereo", "3.3.1.2", "76",
    G("EPSG:4326", "+proj=longlat +datum=WGS84 +no_defs"),
    G("EPSG:3032", "+proj=stere +lat_0=-90 +lat_ts=-71 +lon_0=70 +x_0=6000000 +y_0=6000000 +datum=WGS84 +no_defs"),
    [dms(120, 0, "0"), dms(75, 0, "0", -1)], [7255380.79, 7053389.56], 0.01, 0.001)

# ---------------- Polar Stereographic C - Petrels 1972 / Terre Adelie Polar Stereographic
a_i, f_i = 6378388.0, 1 / 297.0
e_i = math.sqrt(2 * f_i - f_i * f_i)
pF = math.radians(-67.0)
rhoF = a_i * math.cos(pF) / math.sqrt(1 - e_i**2 * math.sin(pF)**2)
add("g72/stere-c/petrels", "Polar Stereographic (variant C)", "PolarStereo", "3.3.1.2", "78",
    G("EPSG:4636", "+proj=longlat +ellps=intl +no_defs"),
    G("EPSG:2985", "+proj=stere +lat_0=-90 +lat_ts=-67 +lon_0=140 +x_0=300000 +y_0=%r +ellps=intl +no_defs" % (200000 - rhoF)),
    [dms(140, 4, "17.040"), dms(66, 36, "18.820", -1)], [303169.52, 244055.72], 0.01, 0.001,
    inv_in=[303169.522, 244055.721],
    notes="proj4 form DERIVED: y_0 = NF - rhoF, rhoF = a*mF closed form (%.4f; document prints 2499363.488). "
          "Reverse input printed to mm (303169.522, 244055.721)." % rhoF)

# ---------------- 3.3.2 Lambert Azimuthal Equal Area - ETRS89 / ETRS-LAEA
add("g72/laea/etrs", "Lambert Azimuthal Equal Area", "LAEA", "3.3.2", "79",
    G("EPSG:4258", "+proj=longlat +ellps=GRS80 +no_defs"),
    G("EPSG:3035", "+proj=laea +lat_0=52 +lon_0=10 +x_0=4321000 +y_0=3210000 +ellps=GRS80 +no_defs"),
    [dms(5, 0, "0"), dms(50, 0, "0")], [3962799.45, 2999718.85], 0.01, 0.001)

# ---------------- 4.1.1 Geographic/Geocentric conversions - WGS 84
# published direction: geocentric -> geographic (reverse formulas). forward direction derived.
geog3 = G("EPSG:4979", "+proj=longlat +datum=WGS84 +no_defs")
geoc = G("EPSG:4978", "+proj=geocent +datum=WGS84 +units=m +no_defs")
llh = [dms(2, 7, "46.380"), dms(53, 48, "33.820"), 73.0]
xyz = [3771793.968, 140253.342, 5124304.349]
add("g72/geocentric/northsea", "Geographic/geocentric conversions", "Geocentric", "4.1.1", "96",
    geoc, geog3, xyz, llh, None, 0.001, tol_h=0.1, src_kind="geocentric", dst_kind="geographic",
    inverse=False, notes="published direction geocentric->geographic; h printed to 0.1 m")
add("g72/geocentric/northsea-derived", "Geographic/geocentric conversions", "Geocentric", "4.1.1", "96",
    geog3, geoc, llh, xyz, 0.1, None, src_kind="geographic", dst_kind="geocentric", inverse=False,
    notes="DERIVED direction (geographic->geocentric) from the printed pair; tolerance 0.1 m because "
          "the printed h (73.0 m) and angles (0.001\" ~ 3 cm) are rounded")

# ---------------- 4.2.3 Helmert 7-parameter, Position Vector + Coordinate Frame (p.110-111)
pv = "+proj=helmert +x=0 +y=0 +z=4.5 +rx=0 +ry=0 +rz=0.554 +s=0.219 +convention=position_vector"
cf = "+proj=helmert +x=0 +y=0 +z=4.5 +rx=0 +ry=0 +rz=-0.554 +s=0.219 +convention=coordinate_frame"
w72c = G(None, "+proj=geocent +ellps=WGS72 +towgs84=0,0,4.5,0,0,0.554,0.219 +units=m +no_defs")
w84c = G(None, "+proj=geocent +datum=WGS84 +units=m +no_defs")
hin, hout = [3657660.66, 255768.55, 5201382.11], [3657660.78, 255778.43, 5201387.75]
add("g72/helmert-pv/wgs72", "Position Vector transformation (geocentric domain)", "Helmert", "4.2.3", "108",
    w72c, w84c, hin, hout, 0.01, None, src_kind="geocentric", dst_kind="geocentric",
    pipeline=pv, inv_pipeline=pv + " +inv",
    notes="EPSG transformation 1238 (WGS 72 to WGS 84). No unambiguous EPSG CRS pair (PROJ offers two "
          "WGS72->WGS84 candidates), so epsg is null; CRS form uses +towgs84 (position-vector convention). "
          "Inverse expectation = published input (G7-2 documents reversibility by sign change; "
          "approximation error << 0.01 m here).")
add("g72/helmert-cf/wgs72", "Coordinate Frame rotation (geocentric domain)", "Helmert", "4.2.3", "109",
    G(None, None), G(None, None), hin, hout, 0.01, None, src_kind="geocentric", dst_kind="geocentric",
    pipeline=cf, inv_pipeline=cf + " +inv",
    notes="pipeline-only (coordinate-frame convention cannot be expressed in a proj4 CRS string)")

# ---------------- 4.2.4 Geocentric translations
add("g72/geocentric-translation/northsea", "Geocentric translations (geocentric domain)", "Helmert", "4.2.4", "110",
    G(None, "+proj=geocent +datum=WGS84 +units=m +no_defs"),
    G(None, "+proj=geocent +ellps=intl +towgs84=-84.87,-96.49,-116.95 +units=m +no_defs"),
    [3771793.97, 140253.34, 5124304.35], [3771878.84, 140349.83, 5124421.30], 0.01, None,
    src_kind="geocentric", dst_kind="geocentric",
    pipeline="+proj=helmert +x=84.87 +y=96.49 +z=116.95", inv_pipeline="+proj=helmert +x=84.87 +y=96.49 +z=116.95 +inv")

# ---------------- 4.3.2 Abridged Molodensky and the concatenated geocentric comparison
llh_in = [dms(2, 7, "46.38"), dms(53, 48, "33.82"), 73.0]
df = 1 / 297.0 - 1 / 298.257223563
add("g72/molodensky-abridged/northsea", "Abridged Molodensky", "Molodensky", "4.3.2", "118",
    G(None, None), G(None, None), llh_in, [dms(2, 7, "51.477"), dms(53, 48, "36.563"), 28.091], None, 0.001,
    tol_h=0.001, src_kind="geographic", dst_kind="geographic",
    pipeline="+proj=molodensky +ellps=WGS84 +dx=84.87 +dy=96.49 +dz=116.95 +da=251 +df=%r +abridged" % df,
    inverse=False, notes="pipeline-only; df computed from the two ellipsoids (document prints 1.41927E-05)")
add("g72/geocentric-concat/northsea", "Geographic/geocentric + geocentric translations", "Helmert", "4.3.2 (comparison)", "118",
    G(None, "+proj=longlat +datum=WGS84 +no_defs"),
    G(None, "+proj=longlat +ellps=intl +towgs84=-84.87,-96.49,-116.95 +no_defs"),
    llh_in, [dms(2, 7, "51.477"), dms(53, 48, "36.565"), 28.02], None, 0.001, tol_h=0.01,
    src_kind="geographic", dst_kind="geographic", inverse=False,
    pipeline="+proj=pipeline +step +proj=unitconvert +xy_in=deg +xy_out=rad +step +proj=cart +ellps=WGS84 "
             "+step +proj=helmert +x=84.87 +y=96.49 +z=116.95 +step +inv +proj=cart +ellps=intl "
             "+step +proj=unitconvert +xy_in=rad +xy_out=deg")

if __name__ == "__main__":
    for c in cases:
        print(json.dumps(c))
    print("g72 cases:", len(cases), file=sys.stderr)
