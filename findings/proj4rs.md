# proj4rs 0.3.1 (+ crs-definitions 0.6.0) — lineage: proj4-port (Rust port of proj4js)

G7-2 42/46 (epsg) 42/44 (proj4), gie 335/387, GeographicLib 4242/4332. No crash.
No proj4rs-specific candidate bug. Deviations are inherited legacy semantics:
- spherical `eqc` on ellipsoids, 25.3 km (PROJ fixed in 9.8.0, #4656); 90 GeographicLib arcs + G7-2 EPSG:4087 + 20 gie. (a)
- `+R_C` ignored (11 km); `+algo` rejected; Krovak inverse 2.2 cm outside the area (same numbers as proj4js/Proj4J). (a)/(c)
- `sterea` at the pole non-finite; spherical tmerc beyond limits returns `LatOrLongExceedLimit`. (c)
It passes the G7-2 position-vector Helmert example through `+towgs84`, which PROJ 9.8.1 does not (PROJ B2).
