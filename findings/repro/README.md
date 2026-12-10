# Minimal reproducers

Each file is self-contained and uses only the library's public API. Expected values come from the cited
source document and from an independent implementation (PROJ 9.8.1 cs2cs, GeographicLib 2.5, or both).

| file | library | finding |
|---|---|---|
| `boost_geocent_dst.cpp` | Boost.Geometry 1.91.0 (develop identical) | `transformation::forward` returns false for every geocentric target although the ECEF output is correct |
| `proj_geocentric_boundcrs.py` | PROJ 9.8.1 | TOWGS84 of a geocentric BoundCRS silently ignored (ballpark), or "Input is not a transformation" |
| `proj_cart_inverse_altitude.py` | PROJ 9.8.1 | `+proj=cart` inverse (Bowring, single step) loses 8 mm at h = 1000 km, ~0.14 m at GNSS altitude |
| `proj4js_aea_lat1_zero.cjs` | proj4js 2.23.0 | `lat_1=0` replaced by `lat_0` (`json.lat1 = json.lat1 || json.lat0`): NaN or a silently different projection |
| `Proj4jStereEquator.java` | Proj4J 1.5.0 | ellipsoidal equatorial `+proj=stere` inverse returns (0,0) for every point |
| `projnet_mercator_2sp.jsonl` | ProjNet 2.1.0 | `Mercator_2SP` ignores `standard_parallel_1` (uses `latitude_of_origin`); run through `harness/js-jvm-dotnet/run-dotnet.sh epsgwkt` |
| `wroge_tm_check.py` | wroge/wgs84 v1.1.7 | TM forward uses e1^2 where e'^2 is required: 1.03 m at 3 deg from the CM |
| `wroge_v2_tm_inverse_check.py`, `wroge_crs_go/` | wroge/crs v0.0.6 (and wroge/wgs84 v2 alpha) | inverse Krueger coefficients h1', h2' have sign errors: 3.5 mm in latitude 3 deg from the CM (`go run .` in `wroge_crs_go/` with a module cache outside the repo) |
| `pygeodesy_toUtm8_strict_false.py` | PyGeodesy 26.12.6 | `toUtm8(strict=False)` raises AttributeError-derived error outside [-80, 84) |
