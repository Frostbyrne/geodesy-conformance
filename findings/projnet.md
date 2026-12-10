# ProjNet 2.1.0 (NetTopologySuite) — lineage: independent

Two configurations, both feeding WKT1 produced by PROJ projinfo 9.8.1 (EPSG v12.029).

## B6 — `Mercator_2SP` ignores `standard_parallel_1` (CONFIRMED, NEW)
`Mercator.cs`: when no `scale_factor` is present (2SP), `_k0 = cos(lat_origin)/sqrt(1 − e² sin²(lat_origin))`, where
`lat_origin` is read from `latitude_of_origin` (MapProjection.cs). WKT1 (OGC 01-009, GDAL, ESRI) names that parameter
`standard_parallel_1`, so for real definitions k0 = 1. EPSG:3388 (Pulkovo 1942 / Caspian Sea Mercator), G7-2 3.2.1
example 2, pp. 41–42: (53°E, 53°N) → expected (165704.29, 5171848.07); ProjNet (222642.75, 6948971.94), 1,778 km off.
The same WKT with the parameter renamed to `latitude_of_origin` gives (165704.293, 5171848.073). PROJ 9.8.1 and
GeoTools 35.2 give the G7-2 value. Repro `repro/projnet_mercator_2sp.jsonl` (harness requests with inline WKT).
Also affects the proj4wkt configuration (G7-2 Mercator B and C). No existing issue found.

## Documented / interchange limitations
- EPSG:3857 via PROJ's WKT1_GDAL (`Mercator_1SP` + `EXTENSION["PROJ4", ...]`): ProjNet ignores EXTENSION and projects on
  the ellipsoid, 42.6 km at 85°N. `PROJECTION["Popular_Visualisation_Pseudo_Mercator"]` gives the exact value. Interchange issue, not maths.
- WKT1 without TOWGS84 → no datum shift and no error (EPSG:4277→4326 ~25 m); unsupported: Equirectangular,
  Stereographic, LCC 1SP, Polar Stereographic C, Belgium LCC.
- Geocentric → geodetic at h = 1000 km: 6.9 mm (similar to PROJ B3). Low priority, not drafted.
- proj4wkt gie edge cases (LAEA/Krovak/TM polar/equatorial aspects): (c).
