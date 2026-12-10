# Proj4J 1.5.0 (LocationTech) — lineage: proj4-port

| source | epsg | proj4 |
|---|---|---|
| G7-2 | 40/46 | 44/46 |
| PROJ-gie | 305/387 | 305/387 |
| GeographicLib | 3892/4332 | 4004/4332 |

## B5 — ellipsoidal equatorial stereographic inverse returns (0,0) (CONFIRMED, NEW)
`+proj=stere +ellps=GRS80` (lat_0 = 0): forward (17.927005501, −8.807361890) → (2000000, −1000000) is right, but the
inverse of (2000000, −1000000) returns (0, 0); the same for every input. PROJ 9.8.1: (17.927005501, −8.807361890).
With `+lat_0=20` the inverse is right. Likely cause: in `StereographicAzimuthalProjection.initialize()` the ellipsoidal
EQUATOR case sets only `akm1`, leaving `sinphi0 = cosphi0 = 0`; the inverse then computes `tp = 2*atan2(rho*cosphi0, akm1) = 0`.
Repro `repro/Proj4jStereEquator.java` (public CRSFactory / CoordinateTransformFactory API). gie L6712–6718 (4 rows).
Related but different: #58 (closed, forward near the equator); open PR #140 fixes *spherical* azimuthal inverses only.

## proj4-string semantics differences (a)
- `+ellps=sphere` is not PROJ's 6370997 m sphere (0.5 m on gie spherical LCC; `+R=6370997` matches PROJ exactly).
- `+a=...` alone is not a sphere (PROJ semantics); `+a=6400000 +b=6400000` matches PROJ (gie eqc/omerc rows).
- Unsupported: `ups`, `+algo`, `+no_rot`, `+R_C`, hyperbolic Cassini — rejected cleanly. EPSG table has no 4978/4979.
- Krovak inverse 2.2 cm outside the area, Cassini series 12.9 mm. (a)/(c)
