"""PyGeodesy: toUtm8(..., strict=False) raises for latitudes outside [-80, 84) instead of lifting the
restriction as documented ("@kwarg strict: If True, restrict lat to UTM ranges").
Run: python -I pygeodesy_toUtm8_strict_false.py     (tested PyGeodesy 26.12.6 = latest on PyPI, 2026-12-10)
Expected (PROJ 9.8.1 / GeographicLib 2.5 TransverseMercatorExact, zone 31N, lon 3):
  lat 84.0 -> E 500000.0000, N 9328093.8306 (cs2cs +proj=utm +zone=31 +datum=WGS84)."""
import pygeodesy
from pygeodesy import toUtm8
print("PyGeodesy", pygeodesy.version)
for lat in (83.9, 84.0, 84.5, -80.5):
    for kw in ({"strict": False}, {"strict": False, "zone": 31}):
        try:
            print(lat, kw, "->", toUtm8(lat, 3.0, **kw).toStr())
        except Exception as e:
            print(lat, kw, "->", type(e).__name__ + ":", str(e)[:120])
