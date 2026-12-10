# Boost.Geometry srs 1.91.0 (header-only) — lineage: proj4-port

| source | epsg | proj4 |
|---|---|---|
| G7-2 | 33/46 | 37/46 |
| PROJ-gie | 329/387 | 329/387 |
| GeographicLib | 4022/4332 | 4022/4332 |

## B1 — transformation to a geocentric CRS always reports failure (CONFIRMED, NEW)
`include/boost/geometry/srs/projections/impl/pj_transform.hpp`, destination-geocentric branch:
```cpp
int err = pj_geodetic_to_geocentric( dstdefn.a_orig, dstdefn.es_orig, rng );
if( err == -14 )
    result = false;
else
    BOOST_THROW_EXCEPTION( projection_exception(err) );   // thrown with err == 0 on success
```
The source-geocentric branch a few lines above uses `if( err != 0 ) BOOST_THROW_EXCEPTION(...)`.
`transformation::forward()` catches the exception and returns `false`, but the correct ECEF coordinates have
already been written. Repro `repro/boost_geocent_dst.cpp` (longlat WGS84 → geocent WGS84, (2°, 53°, 100 m)):
Boost prints `forward() returned false; out = 3844396.5805 134249.2868 5070623.3669`; GeographicLib 2.5 and PROJ 9.8.1
give the same numbers. Affects 225 of 246 Boost ERROR rows (all GeographicLib geodetic→ECEF, gie geocent, G7-2 4.1.1
p. 96 geocentric and the geocentric-domain Helmert cases). `develop` is byte-identical (last change 2024-10-30).
No existing issue (searched "geocent", "pj_transform", "srs transformation geocentric").
Suggested fix: `if (err == -14) result = false; else if (err != 0) BOOST_THROW_EXCEPTION(...)`.

## Other
- Spherical `eqc` on ellipsoids (25.3 km at 55°): inherited PROJ.4 semantics; PROJ fixed in 9.8.0 (#4656). (a)
- `+R_C` silently ignored (gie L4352, 11 km). (a)
- Krovak `+czech`: x/y swapped relative to PROJ (WRONG_AXIS). (a)
- Cassini inverse 12.9 mm at 200 km from the CM (Snyder series). (a)
- South-polar LAEA on GRS80: y = 0.134 m at the pole (gie L3572); plausible cancellation in `qp + q`; low impact, not drafted (B10).
- Krovak gie L3328 non-finite, sterea at the pole, Mercator at 90 − 1e-14, spherical tmerc beyond 90°: (c).
