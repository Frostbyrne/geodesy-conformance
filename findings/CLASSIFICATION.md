# Classification of non-PASS results

Run: 2026-12-10, all 23 registered configurations, `driver/run.py --cap 6000`, 5,232 cases
(G7-2 Sept 2019: 49, PROJ gie 9.8.1: 411, GeographicLib 2.5: 4,772). Per-row data: `results/<impl>.jsonl`;
clusters: `python tools/clusters.py <impl>`.

Each cluster is placed in exactly one class:

- **(a) documented / expected limitation**: method not implemented (REJECT or NOT_APPLICABLE), a parameter
  the library says it does not support, legacy PROJ.4 semantics faithfully reproduced, documented accuracy of a
  series formula, 2D-only APIs, axis-order conventions, EPSG subset only.
- **(b) candidate bug**: wrong output for a method the library documents as supported, inconsistent
  inverse/forward, datum shift silently dropped, pole/edge failures, crashes. Every (b) row marked
  **CONFIRMED** has a minimal public-API reproducer in `findings/repro/`, a source-document value and an
  independent implementation in agreement, a latest-release/main check, and a read-only duplicate search.
- **(c) not investigated / low priority**: gie edge-case tests (degenerate parameters, points far outside any
  sensible area) where the impact is small; listed so nothing is hidden.

No harness CRASH or TIMEOUT occurred. WRONG_AXIS: 1 (Boost Krovak `+czech`, class a).

## (b) Candidate bugs

| # | library (lineage) | finding | evidence | status | tracker |
|---|---|---|---|---|---|
| B1 | **Boost.Geometry** 1.91.0 (proj4-port) | `srs::transformation::forward()` returns `false` for every transformation whose target is geocentric, although the ECEF output is correct. `pj_transform.hpp` dst-geocentric branch: `if (err == -14) result = false; else BOOST_THROW_EXCEPTION(projection_exception(err));` throws on success (err 0). The source-geocentric branch uses `if (err != 0)`. 225 of Boost's 246 ERRORs. | repro `boost_geocent_dst.cpp`; output equals GeographicLib 2.5 and PROJ 9.8.1 to 0.1 mm; G7-2 4.1.1 p.96 geocentric example also affected | CONFIRMED; `pj_transform.hpp` on `develop` is byte-identical to 1.91.0 (last change 2024-10-30), so 1.93.0.beta1 has it too | NEW (searched "geocent", "pj_transform", "srs transformation geocentric") |
| B2 | **PROJ** 9.8.1 (PROJ; inherited by pyproj, GDAL, georust/proj) | The TOWGS84 of a BoundCRS whose source is a **geocentric** CRS is ignored. To a geographic WGS 84 target PROJ picks "Ballpark geographic offset" (no shift, ~11 m horizontal / 3.2 m vertical error, silently); to `+proj=geocent +towgs84=0,0,0` it returns a no-op; to EPSG:4978 / `+datum=WGS84` geocent it fails ("Input is not a transformation", cs2cs `* * inf`). The same TOWGS84 on a geographic BoundCRS is applied correctly. | repro `proj_geocentric_boundcrs.py`; G7-2 4.2.3 p.108 (position vector WGS 72→WGS 84) value reproduced by the explicit Helmert pipeline and by proj4rs 0.3.1 (independent code path) | CONFIRMED on 9.8.1; 9.9.0/9.9.1 release notes list no related fix (9.9.x not built here) | NEW (searched "geocent towgs84", "Invalid nature of source and/or targetCRS", "geocentric BoundCRS"; #3262 added geocentric BoundCRS *support* in 2022, #2265 earlier fix) |
| B3 | **PROJ** 9.8.1 (PROJ) | `+proj=cart` inverse (geocentric→geodetic) uses one Bowring step: error 0.1 mm at h=100 km, **5.8 mm horizontal / 7.9 mm height at h=1000 km, 0.14 m / 78 mm at h=20,000 km** (GNSS orbit). 24 GeographicLib cases fail (all h=1000 km). Same order of error in ProjNet. Iterative ports (proj4js, Proj4J, proj4rs) pass. | repro `proj_cart_inverse_altitude.py` (exact closed-form forward → PROJ inverse); GeographicLib 2.5 `Geocentric::Reverse` exact to 1e-9 m | CONFIRMED; `master` cart.cpp unchanged (comment already says "could probably use some TLC ... Fukushima") | NEW as an accuracy report (no issue found for "cart altitude", "Bowring", "geocentric high altitude"); low severity, terrestrial use unaffected |
| B4 | **proj4js** 2.23.0 (proj4-port) | `lat_1=0` is treated as missing: `lib/Proj.js` `json.lat1 = json.lat1 \|\| json.lat0`. Without `lat_0` → NaN (gie aea 19 cases, PROJ test values); with `lat_0` set → `lat_1` silently becomes `lat_0` (aea/lcc/eqdc wrong by 9–37 km). | repro `proj4js_aea_lat1_zero.cjs`; PROJ builtins.gie L20 value and PROJ 9.8.1 cs2cs; continuity check `lat_1=1e-12` gives the PROJ value | CONFIRMED on 2.23.0 = latest release; line unchanged on `main` | NEW (searched "aea lat_1=0", "albers NaN", "lat1 lat0") |
| B5 | **Proj4J** 1.5.0 (proj4-port) | Ellipsoidal **equatorial** `+proj=stere` (lat_0=0) inverse returns (0,0) for every input; forward is correct, so round trips fail. Likely cause: `sinphi0/cosphi0` are not initialised for the ellipsoidal EQUATOR mode, so `tp = 2*atan2(rho*cosphi0, akm1) = 0`. | repro `Proj4jStereEquator.java`; PROJ builtins.gie L6712–6718; PROJ 9.8.1 cs2cs (2000000,-1000000)→(17.927005501, -8.807361890) | CONFIRMED on 1.5.0 = latest release; `master` source has the same structure (not built) | NEW (#58 is a different, closed forward issue; open PR #140 covers *spherical* azimuthal inverses only) |
| B6 | **ProjNet** 2.1.0 (independent) | `Mercator_2SP` takes its standard parallel from `latitude_of_origin` and ignores `standard_parallel_1` (the OGC/GDAL/ESRI WKT1 parameter): EPSG:3388 is wrong by 1,778 km (k0 = 1 instead of cos 42°-based). Changing only the parameter name gives the G7-2 value exactly. | repro `projnet_mercator_2sp.jsonl` (run through the harness); G7-2 3.2.1 ex.2 pp.41–42: (165704.29, 5171848.07); PROJ 9.8.1 and GeoTools 35.2 agree | CONFIRMED on 2.1.0 (latest release); `Mercator.cs` on default branch unchanged | NEW (searched "Mercator_2SP", "standard_parallel_1 mercator", "mercator") |
| B7 | **wroge/wgs84** v1.1.7 (independent) | TM forward/inverse use `sph.ei2()` = e1² (footpoint parameter) where Snyder's formulas need e'² = e²/(1−e²): 1.03 m at 3° from the CM on the equator, 0.50 m at 30°N. Separate from the known integer-division bug (#30), and it is the cause of the "~10 cm residual" #30 attributes to series truncation. | repro `wroge_tm_check.py` (re-implementation of `system.go`, swapping only e'² reproduces PROJ to 0.1 mm); PROJ 9.8.1 and GeographicLib 2.5 | CONFIRMED (harness output matches the re-implementation to 1e-4 m) | KNOWN-adjacent: #30 (open) covers the inverse integer division only; this is NEW; maintainer points to wroge/crs as successor |
| B8 | **wroge/crs** v0.0.6 (independent; successor of wroge/wgs84, also in wgs84 v2 alpha) | Inverse Krüger coefficients have sign errors: `h1i … + (1/360)n⁴` (should be −), `h2i … − (1/15)n³ + (437/1440)n⁴` (should be + and −). Latitude error 3.5 mm at 3° from the CM. | `wroge_crs_go/` (public `crs.Transform(32631, 4326)`), `wroge_v2_tm_inverse_check.py`; G7-2 3.5.3.1 / Karney (2011) eq. 36; PROJ 9.8.1 | CONFIRMED on v0.0.6 (latest tag) | NEW (no issues in wroge/crs) |
| B9 | **PyGeodesy** 26.12.6 (independent) | `toUtm8(lat, lon, strict=False)` raises `UTMError`/`ValueError` "band (None) … 'NoneType' object has no attribute 'upper'" for any latitude outside [-80, 84), with or without `zone=`, contrary to its docstring ("strict: If True, restrict lat to UTM ranges"). 1,084 ERRORs. | repro `pygeodesy_toUtm8_strict_false.py`; PROJ 9.8.1 gives 500000.0000 9328093.8306 for (3, 84) zone 31 | CONFIRMED on 26.12.6 = latest PyPI | NEW (searched "toUtm8 strict", "UTMError band None", "upper NoneType") |
| B10 | **Boost.Geometry** 1.91.0 | south-polar ellipsoidal LAEA with `+ellps=GRS80` returns y = 0.134 m at the pole (cancellation in `qp + q`); north pole exact; WGS84 not affected at the points tried | gie L3572 | PLAUSIBLE, low impact; not drafted | not searched |

## Bugs shared by several proj4-port libraries (reported once, at the origin)

| pattern | affected here | common origin | status |
|---|---|---|---|
| `+proj=eqc` / EPSG:4087 computed with the spherical formula on an ellipsoid (25.3 km at 55°) | Boost (both forms), proj4rs, go-spatial; GeoTools (independent, logs a warning) | PROJ.4 `eqc` was spherical-only; PROJ itself fixed it in **9.8.0** (#4656, closing #4654/#4655). Not a new bug to report upstream; the ports can port #4656. proj4js and Proj4J (GeographicLib arcs) already pass. | (a) KNOWN at origin |
| `+R_C` silently ignored (gie L4352 merc, 11 km) | Boost, proj4rs, proj4js, go-spatial (Proj4J rejects it cleanly) | PROJ.4-era parameter handling ignores unknown parameters | (a) unsupported parameter, silent |
| Krovak inverse 2.2 cm at the gie test point (lat 59.8°, far outside the Czech area) | proj4rs, proj4js, Proj4J (identical to 1e-8 m) | shared PROJ.4/proj4js Krovak inverse iteration; G7-2 Krovak (inside the area) passes everywhere | (c) |
| Cassini inverse 12.9 mm 200 km from the CM (gie L936) | Boost, Proj4J, ProjNet-proj4wkt | Snyder series inverse; PROJ now refines iteratively (9.6.0 #4386) | (a) series accuracy |
| `sterea` at the pole non-finite (gie L6899, lat_0 = −90) | all proj4 ports and ProjNet | PROJ.4 `sterea` | (c) degenerate aspect |
| spherical tmerc beyond 90° from the CM (gie L7154, L7206) | Boost, proj4rs (reject), proj4js | legacy spherical tmerc | (c) |

## (a) Documented limitations (by library)

| library | limitation | rows |
|---|---|---|
| PROJ / pyproj / GDAL / georust | Lambert Conic Conformal (2SP Belgium), EPSG method 9803, mapped to plain `lcc` ("FIXME" in `parammappings.cpp`, still on `master`): 745 m on the G7-2 Belge 1972 example | 2 |
| PROJ / pyproj / GDAL | Polar Stereographic variant C (EPSG:2985) not instantiable (proj4 form with derived `y_0` passes) | 2 |
| GDAL | same PROJ-unsupported operations show as per-point ERROR ("No inverse operation") instead of REJECT, because OGRCreateCoordinateTransformation accepts them | 4–6 |
| georust/proj 0.31 | `Coord` is 2D: no heights, no geocentric CRSs (now reported as ERROR, incl. 1 "missing z") | 452–454 |
| Boost.Geometry | no pipelines / Helmert-only / Molodensky operations (N/A); Krovak `+czech` axis order (WRONG_AXIS); EPSG table lacks 31300 | 27+1+2 |
| proj4js | no `ups`; no 3D datum handling (height passes through a 2D datum shift, as in `cs2cs` with 2D CRSs) | 336+1 |
| Proj4J | no `ups`, `+algo`, `+no_rot`, `+R_C`, hyperbolic Cassini; EPSG table has no 3D codes (4978/4979); `+ellps=sphere` radius differs from PROJ's 6370997 (0.5 m on gie spherical LCC; `+R=6370997` matches PROJ exactly); `+a` alone does not mean a sphere as in PROJ (`+a=6400000 +b=6400000` matches PROJ; gie eqc/omerc with `+a=6400000`) — proj4-string semantics differences, verified with the harness | 481 / 365 |
| GeoTools 35.2 | EPSG:4979→4978 `OperationNotFoundException` — KNOWN **GEOT-4834** (open since 2014, "findMathTransform() fails on all geocentric to ellipsoidal"); Polar Stereographic variant C not implemented; EquidistantCylindrical spherical-only (logged warning) | 444 + 92 |
| ProjNet 2.1.0 | no Equirectangular, Stereographic, LCC 1SP, Polar Stereographic C; EPSG:3857 exported by PROJ as `Mercator_1SP` + `EXTENSION["PROJ4"]` is read as ellipsoidal Mercator (42.6 km at 85°): a WKT1 interchange issue, not ProjNet maths; WKT1 without TOWGS84 gives no datum shift; geocentric inverse error at 1000 km like PROJ (6.9 mm) | 108–511 |
| proj4rs 0.3.1 | `+algo` rejected; tmerc beyond limits errors | 22 |
| go-spatial/proj 0.3.0 | public `Convert` API covers 4326↔3395/3857/4087 only; core supports merc/utm/etmerc/aea/eqc only; no datum shifts | 4262 / 1303 |
| wroge/wgs84 1.1.7 | ~110 EPSG codes only; "coordinate is out of bounds" outside the area of use | 1124 + 1582 |
| PyGeodesy | no proj strings, EPSG subset mapped by the harness only | 798 |

## (c) Not investigated further

proj4js omerc with `lat_1/lat_2` but no `lon_1/lon_2` (gie L5226, NaN; PROJ accepts), proj4js LCC at the pole
(gie L3806), Proj4J two-point omerc and spherical aea with `lat_1=0` inverse (gie L76–82), Boost omerc
(gie L5282, degenerate two-point form), ProjNet proj4wkt LAEA/Krovak/TM gie edge cases (definitions converted
by projinfo; several are polar/equatorial aspects ProjNet does not distinguish), Mercator at
lat = 90 − 1e-14 (gie L4278; PROJ itself returns a huge but finite value).
