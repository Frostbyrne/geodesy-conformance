# proj4js 2.23.0 — lineage: proj4-port

G7-2 43/44, gie 316/387, GeographicLib 4004/4332 (328 rejects are `+proj=ups`, which proj4js lacks).

## B4 — `lat_1=0` treated as missing (CONFIRMED, NEW)
`lib/Proj.js` line 66: `json.lat1 = json.lat1 || json.lat0; // Lambert_Conformal_Conic_1SP, for example, needs this`.
A standard parallel of exactly 0 is falsy, so:
- without `lat_0`: `lat1` becomes `undefined` → `[NaN, NaN]` (all 19 gie `aea +lat_1=0 +lat_2=2` cases; PROJ test value 222571.608757106, 110653.326743030);
- with `lat_0`: `lat_1` silently becomes `lat_0`. `+proj=aea +ellps=GRS80 +lat_1=0 +lat_2=30 +lat_0=10` at (2, 1):
  proj4js (230788.66, −977815.98), PROJ 9.8.1 (221668.63, −1013330.82); `lat_1=1e-12` in proj4js gives the PROJ value.
  `lcc` and `eqdc` are affected the same way.
Repro `repro/proj4js_aea_lat1_zero.cjs`. Same line on `main`. Suggested fix: `if (json.lat1 === undefined) json.lat1 = json.lat0;`.

## Other
- No `ups`; height passes through a 2D datum shift (as in PROJ with 2D CRSs). (a)
- `+R_C` ignored; Krovak inverse 2.2 cm outside the Czech area; omerc with `lat_1/lat_2` only → NaN (gie L5226); LCC at the pole; spherical tmerc beyond 90°. (a)/(c)
- Passes ellipsoidal `eqc` and all geocentric cases.
