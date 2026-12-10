"""PROJ: the TOWGS84 of a BoundCRS whose source is a *geocentric* CRS is ignored.
Operations to a geographic WGS 84 target fall back to a 'Ballpark geographic offset' (no shift);
to a geocentric target the result is either a no-op or 'Input is not a transformation' / cs2cs '* * inf'.
Run: python -I proj_geocentric_boundcrs.py      (tested pyproj 3.8.0 / PROJ 9.8.1)
Reference: IOGP 373-7-2 (Sept 2019) sec. 4.2.3 p. 108, Position Vector example, WGS 72 -> WGS 84:
  (3657660.66, 255768.55, 5201382.11) -> (3657660.78, 255778.43, 5201387.75)."""
import pyproj
from pyproj import Transformer
print("pyproj", pyproj.__version__, "PROJ", pyproj.proj_version_str)
X = (3657660.66, 255768.55, 5201382.11)
SRC = "+proj=geocent +ellps=WGS72 +towgs84=0,0,4.5,0,0,0.554,0.219 +type=crs"
# 1) explicit Helmert pipeline = the G7-2 answer (this is what the BoundCRS describes)
ref = Transformer.from_pipeline("+proj=helmert +x=0 +y=0 +z=4.5 +rx=0 +ry=0 +rz=0.554 +s=0.219 +convention=position_vector")
print("pipeline (expected)        :", ref.transform(*X))
# 2) same thing as CRS-to-CRS
for dst in ["+proj=geocent +ellps=WGS84 +towgs84=0,0,0 +type=crs", "EPSG:4978", "EPSG:4979"]:
    try:
        t = Transformer.from_crs(SRC, dst, always_xy=True)
        print("%-26s:" % dst[:26], t.transform(*X), "|", t.description)
    except Exception as e:
        print("%-26s: %s: %s" % (dst[:26], type(e).__name__, e))
# Contrast: the same TOWGS84 on a geographic BoundCRS is applied ("Transformation from unknown to WGS84").
