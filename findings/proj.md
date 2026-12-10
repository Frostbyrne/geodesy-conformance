# PROJ 9.8.1 (C API, direct) — lineage: PROJ

Configurations: `proj-capi-9.8.1-epsg`, `proj-capi-9.8.1-proj4` (harness/cpp). Results are identical to pyproj 3.8.0
(same PROJ) and to GDAL 3.13.2 except where GDAL turns build-time rejects into per-point errors.

| source | epsg | proj4 |
|---|---|---|
| PROJ-gie | 411/411 | 411/411 |
| G7-2 | 41/49 | 43/49 |
| GeographicLib | 4308/4332 | 4308/4332 |

## Candidate bugs

### B2 — TOWGS84 of a geocentric BoundCRS is ignored (CONFIRMED, NEW)
`+proj=geocent +ellps=WGS72 +towgs84=0,0,4.5,0,0,0.554,0.219 +type=crs` (or its WKT2 BOUNDCRS export):
- to EPSG:4979: PROJ picks "Conversion ... + Ballpark geographic offset", returns (4.000000014, 55.000000014, 0.0002);
  correct (Helmert then geodetic): (4.000154, 55.000025, 3.218). About 11 m horizontally, silently.
- to `+proj=geocent +ellps=WGS84 +towgs84=0,0,0 +type=crs`: "Ballpark geocentric translation", output = input.
- to EPSG:4978 or `+proj=geocent +datum=WGS84`: "Input is not a transformation" (cs2cs prints `* * inf`).
- The same TOWGS84 on a geographic BoundCRS is applied correctly.

Reference: IOGP 373-7-2, Sept 2019, sec. 4.2.3, p. 108 (position vector example): (3657660.66, 255768.55, 5201382.11) →
(3657660.78, 255778.43, 5201387.75). PROJ's own explicit `+proj=helmert ... +convention=position_vector` gives
(3657660.774, 255778.430, 5201387.749); proj4rs 0.3.1 (independent implementation of the proj4 string) passes the case.
Repro: `repro/proj_geocentric_boundcrs.py`. Duplicates searched: "geocent towgs84", "Invalid nature of source and/or targetCRS",
"geocentric BoundCRS" — related but not the same: #3262 (2022, geocentric BoundCRS support), #2265, #1026.
9.9.0/9.9.1 not built here; their release notes contain no related entry.

### B3 — `+proj=cart` inverse accuracy at high altitude (CONFIRMED, NEW, low severity)
`geodetic()` in `src/conversions/cart.cpp` uses one Bowring (1976) step. Error vs exact: 0.1 mm at h = 100 km,
5.8 mm (horizontal) / 7.9 mm (height) at h = 1,000 km, 135 mm / 78 mm at h = 20,000 km (GNSS orbit, lat 30°).
GeographicLib 2.5 `Geocentric::Reverse` is exact to 1e-9 m on the same inputs; the iterative proj4-ports pass.
The source comment already notes the method "could probably use some TLC from a newer and faster algorithm (Fukushima 2006)".
Repro: `repro/proj_cart_inverse_altitude.py`. No existing issue found ("cart altitude", "Bowring", "geocentric high altitude").

## Documented limitations
- EPSG method 9803 (LCC 2SP Belgium) mapped to plain `lcc` — `parammappings.cpp` "FIXME" comment, still on `master`.
  745.5 m on G7-2 3.1.1.4 pp. 22–23 (Belge 1972, EPSG:31300). The oracle's own implementation of the G7-2 formula
  reproduces the printed value within 2 mm. Related closed issues: #1580, #1781, #4170 (31370, a different method).
- Polar Stereographic variant C (EPSG:2985) not instantiable.
- Pipeline-only G7-2 cases (coordinate-frame Helmert, abridged Molodensky) pass via pipelines.
