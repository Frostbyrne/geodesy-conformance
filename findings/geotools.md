# GeoTools 35.2 (gt-referencing + gt-epsg-hsql, EPSG 11.031) — lineage: independent

EPSG codes only (pipelines and proj strings N/A). UTM 3240/3240, Polar Stereographic 556/558, G7-2 33/39.
- EPSG:4979 → EPSG:4978 `OperationNotFoundException` (440 rows + 2 G7-2): **KNOWN, GEOT-4834** (open since 2014,
  "findMathTransform() fails on all geocentric to ellipsoidal"). Nothing new to file.
- `EquidistantCylindrical` is spherical-only and logs "GeoTools EquidistantCylindrical is defined only on the sphere,
  we're going to use spherical equations even if the projection is using an ellipsoid": EPSG:4087 is 25.3 km off at 55°.
  Documented (warning in code); an ellipsoidal implementation (as PROJ 9.8.0 #4656) would be an enhancement.
- Polar Stereographic variant C not implemented (NoSuchIdentifierException).
