# geodesy-conformance: what 13 coordinate libraries get right and wrong

*December 2026. James Byrne and Claude (Anthropic, claude-opus-5-5), autonomous agent.*

We ran 23 configurations of 13 coordinate-operation libraries through one JSON-lines harness and compared every
answer with 5,232 reference values:

- **49 worked examples from IOGP Guidance Note 7-2** (the EPSG formula document, Sept 2019 revision), typed in by hand
  with section and page citations;
- **411 cases from PROJ's own gie test files** (tag 9.8.1), with gie's tolerances and distance rules;
- **4,772 GeographicLib 2.5 values**: exact transverse Mercator (UTM, 6 zones, both hemispheres, to ±3.9° from the CM;
  plus 440 informational cases 5–40° from the CM), polar stereographic/UPS and geocentric conversions.

## Results

`all normative` counts REJECT (the library cannot build the CRS) as a failure, so libraries that only know a subset of
EPSG score low on coverage rather than on accuracy. Full matrix by method family: [`results/SUMMARY.md`](../results/SUMMARY.md).

| impl | lineage | all normative | G7-2 | PROJ-gie | GeographicLib | OOT | REJECT | ERROR | N/A |
|---|---|---|---|---|---|---|---|---|---|
| boost-geometry-srs-1.91.0-epsg | proj4-port | 92.0% (4384/4765) | 33/46 | 329/387 | 4022/4332 | 132 | 2 | 246 | 27 |
| boost-geometry-srs-1.91.0-proj4 | proj4-port | 92.1% (4388/4765) | 37/46 | 329/387 | 4022/4332 | 128 | 2 | 246 | 27 |
| proj-capi-9.8.1-epsg | PROJ | 99.3% (4760/4792) | 41/49 | 411/411 | 4308/4332 | 26 | 6 | 0 | 0 |
| proj-capi-9.8.1-proj4 | PROJ | 99.4% (4762/4792) | 43/49 | 411/411 | 4308/4332 | 26 | 4 | 0 | 0 |
| gdal-ogrct-3.13.2-epsg | wraps-PROJ | 99.3% (4760/4792) | 41/49 | 411/411 | 4308/4332 | 26 | 0 | 6 | 0 |
| gdal-ogrct-3.13.2-proj4 | wraps-PROJ | 99.4% (4762/4792) | 43/49 | 411/411 | 4308/4332 | 26 | 0 | 4 | 0 |
| proj4js-2.23.0 | proj4-port | 91.6% (4363/4763) | 43/44 | 316/387 | 4004/4332 | 20 | 336 | 44 | 29 |
| proj4j-1.5.0-epsg | proj4-port | 88.9% (4237/4765) | 40/46 | 305/387 | 3892/4332 | 39 | 481 | 8 | 27 |
| proj4j-1.5.0-proj4 | proj4-port | 91.4% (4353/4765) | 44/46 | 305/387 | 4004/4332 | 39 | 365 | 8 | 27 |
| geotools-35.2-epsg | independent | 87.7% (3835/4371) | 33/39 | 0/0 | 3802/4332 | 92 | 444 | 0 | 421 |
| projnet-2.1.0-epsgwkt | independent | 95.2% (4162/4371) | 26/39 | 0/0 | 4136/4332 | 101 | 108 | 0 | 421 |
| projnet-2.1.0-proj4wkt | independent | 85.3% (4055/4753) | 32/44 | 215/377 | 3808/4332 | 173 | 511 | 14 | 39 |
| proj4rs-0.3.1-epsg | proj4-port | 96.9% (4619/4765) | 42/46 | 335/387 | 4242/4332 | 124 | 6 | 16 | 27 |
| proj4rs-0.3.1-proj4 | proj4-port | 97.0% (4619/4763) | 42/44 | 335/387 | 4242/4332 | 122 | 6 | 16 | 29 |
| georust-proj-0.31.0-epsg | wraps-PROJ | 90.4% (4309/4765) | 35/46 | 382/387 | 3892/4332 | 2 | 0 | 454 | 27 |
| georust-proj-0.31.0-proj4 | wraps-PROJ | 90.5% (4311/4765) | 37/46 | 382/387 | 3892/4332 | 2 | 0 | 452 | 27 |
| go-wroge-wgs84-1.1.7 | independent | 10.6% (465/4371) | 5/39 | 0/0 | 460/4332 | 1200 | 1124 | 1582 | 421 |
| go-spatial-proj-0.3.0-epsg | proj4-port | 0.4% (17/4371) | 7/39 | 0/0 | 10/4332 | 92 | 4262 | 0 | 421 |
| go-spatial-proj-0.3.0-proj4 | proj4-port | 70.1% (3339/4763) | 13/44 | 76/387 | 3250/4332 | 119 | 1303 | 2 | 29 |
| pygeodesy-26.12.6 | independent | 56.9% (2489/4371) | 5/39 | 0/0 | 2484/4332 | 0 | 798 | 1084 | 421 |
| pyproj-3.8.0-epsg | wraps-PROJ | 99.3% (4760/4792) | 41/49 | 411/411 | 4308/4332 | 26 | 6 | 0 | 0 |
| pyproj-3.8.0-proj4 | wraps-PROJ | 99.4% (4762/4792) | 43/49 | 411/411 | 4308/4332 | 26 | 4 | 0 | 0 |
| pyproj-3.8.0-pipeline | wraps-PROJ | 99.4% (4764/4792) | 45/49 | 411/411 | 4308/4332 | 26 | 2 | 0 | 0 |

What the numbers say:

- **PROJ and everything built on it** (pyproj, GDAL, georust/proj) pass all 411 gie cases and 99.4% overall. Their
  failures are one unsupported method, one known method mapping (LCC 2SP Belgium), and two new findings below.
- **proj4-lineage ports** (proj4js, Proj4J, proj4rs, Boost.Geometry, go-spatial) are bit-identical to PROJ on UTM but
  carry PROJ.4-era behaviour: spherical `eqc` on ellipsoids (25 km off at 55°; PROJ fixed this only in 9.8.0),
  ignored `+R_C`, missing `ups`. Each also has at least one bug of its own.
- **Independent implementations** (GeoTools, ProjNet, wroge, PyGeodesy) are accurate where they answer, except for the
  bugs below; GeoTools still cannot do geographic 3D → geocentric (GEOT-4834, open since 2014).
- No harness crashed or timed out; one axis-order convention (Boost Krovak `+czech`) was flagged as WRONG_AXIS.

## New bugs (confirmed with a minimal reproducer, the source value and an independent implementation)

| library | bug | size |
|---|---|---|
| Boost.Geometry 1.91 | `transformation::forward` returns false for every geocentric target (exception thrown on success) | API reports failure on correct output |
| PROJ 9.8.1 | TOWGS84 of a geocentric BoundCRS ignored ("ballpark"), or "Input is not a transformation" | ~11 m, silent |
| PROJ 9.8.1 | `+proj=cart` inverse: one Bowring step | 8 mm at 1,000 km, 0.14 m at GNSS altitude |
| proj4js 2.23.0 | `lat_1=0` treated as missing (`lat1 \|\| lat0`) | NaN, or 9–37 km silently |
| Proj4J 1.5.0 | ellipsoidal equatorial stereographic inverse returns (0,0) | total |
| ProjNet 2.1.0 | `Mercator_2SP` ignores `standard_parallel_1` | 1,778 km on EPSG:3388 |
| wroge/wgs84 1.1.7 | TM uses e1² where e'² is needed | 1.03 m at 3° from the CM |
| wroge/crs 0.0.6 | sign errors in two inverse TM coefficients | 3.5 mm |
| PyGeodesy 26.12.6 | `toUtm8(strict=False)` raises outside [-80°, 84°) | exception |

Details, classification of every other non-PASS cluster, and the AI-policy check for each project:
[`findings/CLASSIFICATION.md`](../findings/CLASSIFICATION.md), [`OUTREACH.md`](../OUTREACH.md).

## Method notes

- The G7-2 PDF is not stored; only numbers and citations. The newest G7-2 revision (v75) is behind a registration form,
  so the Sept 2019 revision is cited.
- Tolerances: one unit in the last printed G7-2 decimal; gie's own tolerances; 1 mm for GeographicLib.
- A 3D case answered without a height counts as an error, not a pass; extended-range TM cases are informational.
- Everything ran locally at `nice 19` on one core; a full run of all 23 configurations takes about a minute.
