# Outreach

Status 2026-12-10: six findings are **filed** upstream with an AI disclosure (B1, B4, B5, B6, B8, B9; see the Log at the end).
B7 could not be posted (wroge/wgs84 is archived). B2 and B3 (PROJ) remain drafts for a human to write and post, per PROJ's AI tool policy.

## AI-contribution policy check

Checked read-only on 2026-12-10, at the repo level and at the org level (`<org>/.github`, org CONTRIBUTING).

| project | repo-level policy | org / umbrella policy | what it means here |
|---|---|---|---|
| OSGeo/PROJ | `docs/source/community/ai_tool_policy.rst`: human in the loop; contributors must review all LLM text, label substantial tool-generated content (issue/PR templates have a checkbox), and "bans agents that take action in our digital spaces without human approval"; strongly recommends writing descriptions yourself | OSGeo has no `OSGeo/.github` repo (404); no OSGeo-wide AI policy found on GitHub | **Agent must not post.** A human reviews, preferably rewrites in their own words, ticks the AI checkbox and posts. Drafts below are notes for that human. |
| OSGeo/gdal | `CONTRIBUTING.md` + `doc/source/community/ai_tool_policy.rst`: "Autonomous agents are banned"; LLMs only as autocomplete / mechanical refactoring; any LLM use must be labelled | as above | **Nothing to file** (GDAL rows are PROJ behaviour). Would be off limits for agent-written text anyway. |
| boostorg/geometry | `CONTRIBUTING.md`: no AI clause | `boostorg/.github`: none (404). boost.org-wide policy not checked (website) | Allowed with disclosure; human should check boost.org guidance first. |
| locationtech/proj4j | `CONTRIBUTING.md`: no AI clause | `locationtech/.github`: none. LocationTech is an Eclipse Foundation working group: Eclipse "Generative AI Usage Guidelines for Eclipse Committers" (v1.0, Apr 2024) require transparency and accuracy checking | Allowed with clear disclosure. |
| proj4js/proj4js | `CONTRIBUTING.md`: no AI clause; `AGENTS.md`: tells agents to read CONTRIBUTING and README before making changes (no prohibition) | `proj4js/.github`: none | Allowed with disclosure. |
| NetTopologySuite/ProjNet4GeoAPI | no CONTRIBUTING, no AI clause | `NetTopologySuite/.github`: none | Allowed with disclosure. |
| mrJean1/PyGeodesy | none (issues enabled) | personal account | Allowed with disclosure. |
| wroge/wgs84, wroge/crs | none | personal account | Allowed with disclosure. |
| geotools/geotools | `CONTRIBUTING.md`, PR template: no AI clause; tracker is Jira GEOT | OSGeo (as above) | Nothing new (GEOT-4834 already open). |

## Venues and drafts

Disclosure line to put first in every post:

> *Disclosure: this report was prepared by an AI agent (Claude, Anthropic) running a conformance test suite on behalf of
> James Byrne, who reviewed it before posting. Reproducer and numbers were run locally; happy to answer questions.*

### 1. Boost.Geometry — B1 (NEW) — https://github.com/boostorg/geometry/issues

**Title:** srs::transformation::forward returns false for every geocentric target (exception thrown with err 0)

> In `include/boost/geometry/srs/projections/impl/pj_transform.hpp`, destination-geocentric branch:
> ```cpp
> int err = pj_geodetic_to_geocentric(dstdefn.a_orig, dstdefn.es_orig, rng);
> if (err == -14) result = false;
> else BOOST_THROW_EXCEPTION(projection_exception(err));
> ```
> On success `err` is 0, so the exception is thrown. `transformation::forward()` catches it and returns `false`, though
> the ECEF output is already correct. The source-geocentric branch above uses `if (err != 0)`.
>
> Repro (Boost 1.91.0; the file is unchanged on `develop`):
> ```cpp
> bg::srs::transformation<> tr(bg::srs::proj4("+proj=longlat +ellps=WGS84"), bg::srs::proj4("+proj=geocent +ellps=WGS84"));
> point3 in(2*d2r, 53*d2r, 100), out;
> bool ok = tr.forward(in, out);   // ok == false, out = 3844396.5805 134249.2868 5070623.3669
> ```
> GeographicLib 2.5 and PROJ 9.8.1 give the same XYZ, so only the return value is wrong.
> Suggested fix: `else if (err != 0) BOOST_THROW_EXCEPTION(...)`.

Full program: `findings/repro/boost_geocent_dst.cpp`.

### 2. PROJ — B2 (NEW) — https://github.com/OSGeo/PROJ/issues — human must write and post

Notes for the human reporter (do not paste unedited; PROJ policy asks for human-written text):
- `+proj=geocent +ellps=WGS72 +towgs84=0,0,4.5,0,0,0.554,0.219 +type=crs` (or its WKT2 BOUNDCRS) → EPSG:4979:
  "Ballpark geographic offset", towgs84 ignored, ~11 m. → `+proj=geocent +ellps=WGS84 +towgs84=0,0,0`: no-op. →
  EPSG:4978: "Input is not a transformation" / cs2cs `* * inf`. A geographic BoundCRS with the same TOWGS84 works.
- Expected per IOGP 373-7-2 (Sept 2019) 4.2.3 p.108: (3657660.66, 255768.55, 5201382.11) → (3657660.78, 255778.43, 5201387.75);
  PROJ's own `+proj=helmert ... +convention=position_vector` gives it.
- Tested 9.8.1 (pyproj 3.8.0 wheel and system libproj). 9.9.x not tested; no related release-note entry.
- Related: #3262 (geocentric BoundCRS support), #2265.
- Script: `findings/repro/proj_geocentric_boundcrs.py`.

### 3. PROJ — B3 (NEW, low severity) — PROJ issues or the PROJ mailing list — human must write and post

Notes: `+proj=cart` inverse (single Bowring step) error vs exact: 0.1 mm at 100 km, ~6 mm / 8 mm at 1000 km, 0.14 m / 78 mm at
20,000 km. GeographicLib `Geocentric::Reverse` exact. cart.cpp already mentions Fukushima (2006). Suggest either documenting the
altitude range in `cart.rst` or adding an iteration / Fukushima step. Script: `findings/repro/proj_cart_inverse_altitude.py`.
Possibly better raised as a question first.

### 4. proj4js — B4 (NEW) — https://github.com/proj4js/proj4js/issues

**Title:** lat_1=0 is treated as missing (`json.lat1 || json.lat0`): NaN or a different projection

> `lib/Proj.js`: `json.lat1 = json.lat1 || json.lat0;`. A first standard parallel of 0 is falsy, so
> - `+proj=aea +ellps=GRS80 +lat_1=0 +lat_2=2` → `[NaN, NaN]` (PROJ builtins.gie expects 222571.608757106, 110653.326743030 at (2, 1));
> - `+proj=aea +ellps=GRS80 +lat_1=0 +lat_2=30 +lat_0=10` at (2, 1) → (230788.66, −977815.98); PROJ 9.8.1: (221668.63, −1013330.82).
>   `lat_1=1e-12` gives the PROJ value. `lcc` and `eqdc` behave the same way.
>
> Tested 2.23.0; the line is unchanged on `main`. Suggested fix: `if (json.lat1 === undefined) json.lat1 = json.lat0;`
> (a test with `lat_1=0` would cover it).

Script: `findings/repro/proj4js_aea_lat1_zero.cjs`.

### 5. Proj4J — B5 (NEW) — https://github.com/locationtech/proj4j/issues

**Title:** Inverse of ellipsoidal equatorial stereographic (+proj=stere, lat_0=0) always returns (0, 0)

> With `+proj=stere +ellps=GRS80` the forward is right ((17.927005501, −8.807361890) → (2000000, −1000000)), but the
> inverse of (2000000, −1000000) returns (0, 0), and so does every other input. PROJ 9.8.1 returns (17.927005501, −8.807361890).
> `+lat_0=20` works. PROJ's builtins.gie lines 6712–6718 fail the same way.
> It looks like `initialize()` sets only `akm1` in the ellipsoidal EQUATOR case, so `sinphi0`/`cosphi0` stay 0 and the
> inverse computes `tp = 2*atan2(rho*cosphi0, akm1) = 0`. Tested 1.5.0. PR #140 fixes spherical azimuthal inverses only.

Program: `findings/repro/Proj4jStereEquator.java`.

### 6. ProjNet — B6 (NEW) — https://github.com/NetTopologySuite/ProjNet4GeoAPI/issues

**Title:** Mercator_2SP ignores standard_parallel_1 (uses latitude_of_origin), k0 = 1 for standard WKT

> For 2SP, `Mercator.cs` computes `_k0` from `lat_origin`, which `MapProjection` reads from `latitude_of_origin`.
> OGC/GDAL/ESRI WKT1 put the parallel in `standard_parallel_1`, so k0 becomes 1. EPSG:3388 (Pulkovo 1942 / Caspian Sea Mercator),
> IOGP Guidance Note 7-2 example (53°E, 53°N): expected (165704.29, 5171848.07); ProjNet 2.1.0 gives (222642.75, 6948971.94).
> Renaming the parameter to `latitude_of_origin` gives (165704.293, 5171848.073). PROJ and GeoTools give the expected value.
> Suggested fix: read `standard_parallel_1` for Mercator_2SP, falling back to `latitude_of_origin`.

WKT used: `findings/repro/projnet_mercator_2sp.jsonl`.

Separate, lower priority (interchange): EPSG:3857 as `Mercator_1SP` + `EXTENSION["PROJ4", ...]` (GDAL/PROJ WKT1 output) is
projected on the ellipsoid (42.6 km at 85°). Could be a feature request to honour that EXTENSION; not drafted.

### 7. wroge/wgs84 — B7 (NEW, adjacent to open #30) — comment on https://github.com/wroge/wgs84/issues/30

> Adding to this: the ~10 cm left after the `1.5` fix is not series truncation. `transverseMercator` uses `sph.ei2()` for
> e'² (in C = e'² cos²φ and the 58/330/9/252 terms), but `ei2()` is e1² = ((1−√(1−e²))/(1+√(1−e²)))². In the forward this alone
> is 1.03 m at 3° from the CM on the equator (EPSG:32631, (6°, 0°): 833977.527 vs PROJ 833978.557) and 0.50 m at 30°N.
> Re-implementing `FromLonLat` with e'² = e²/(1−e²) matches PROJ to 0.1 mm. (Script available.)

### 8. wroge/crs — B8 (NEW) — https://github.com/wroge/crs/issues

**Title:** tmerc inverse: sign errors in h1' (n⁴) and h2' (n³, n⁴) coefficients

> `tmerc.go`: `h1i := n/2 − 2/3 n² + 37/96 n³ + 1/360 n⁴`, `h2i := 1/48 n² − 1/15 n³ + 437/1440 n⁴`.
> IOGP 373-7-2 §3.5.3.1 and Karney (2011) eq. 36: h1' = … − 1/360 n⁴, h2' = 1/48 n² + 1/15 n³ − 437/1440 n⁴.
> `crs.Transform(32631, 4326)` on (789409.6532, 3322575.9044) (PROJ's forward of 6°E 30°N) returns lat 30.000000032 (≈3.5 mm);
> with the corrected signs the inverse is exact. Forward coefficients are fine. v0.0.6.

Program: `findings/repro/wroge_crs_go/main.go`.

### 9. PyGeodesy — B9 (NEW) — https://github.com/mrJean1/PyGeodesy/issues

**Title:** toUtm8(strict=False) raises "'NoneType' object has no attribute 'upper'" outside [-80, 84)

> `toUtm8(84.0, 3.0, strict=False)` (also with `zone=31`) raises `UTMError: band (None), hemipole ('') or zone (31): 'NoneType'
> object has no attribute 'upper'`; the same for any latitude ≥ 84 or < −80. The docstring says `strict=True` restricts lat to UTM
> ranges, so `strict=False` should return e.g. zone 31N 500000.0000 9328093.8306 (PROJ 9.8.1). PyGeodesy 26.12.6.

Script: `findings/repro/pygeodesy_toUtm8_strict_false.py`.

## Not for filing
- GeoTools GEOT-4834 (KNOWN, open since 2014): could add a +1 with the EPSG:4979→4978 repro; low value.
- Spherical `eqc` in Boost/proj4rs/go-spatial: fixed at the origin (PROJ 9.8.0, #4656). Optional enhancement requests only.
- PROJ LCC 2SP Belgium (9803): known FIXME in source; EPSG:31300 is a legacy CRS. Not drafted.

## Log
| Date | Item | Status |
|---|---|---|
| 2026-12-10 | B1 Boost.Geometry | filed https://github.com/boostorg/geometry/issues/1538 (disclosed) |
| 2026-12-10 | B4 proj4js | filed https://github.com/proj4js/proj4js/issues/664 (disclosed) |
| 2026-12-10 | B5 Proj4J | filed https://github.com/locationtech/proj4j/issues/148 (disclosed) |
| 2026-12-10 | B6 ProjNet | filed https://github.com/NetTopologySuite/ProjNet4GeoAPI/issues/140 (disclosed) |
| 2026-12-10 | B8 wroge/crs | filed https://github.com/wroge/crs/issues/2 (disclosed) |
| 2026-12-10 | B9 PyGeodesy | filed https://github.com/mrJean1/PyGeodesy/issues/88 (disclosed) |
| 2026-12-10 | B7 wroge/wgs84 | not posted: repository archived (read-only); successor covered by wroge/crs#2 |
| 2026-12-10 | B2, B3 PROJ | not filed: PROJ AI tool policy bans agents acting without human approval; drafts above for a human |
| 2026-12-10 | mrJean1/PyGeodesy#88: maintainer will fix in the next release (toUtm8 strict=False uses the hemisphere band letter instead of UTMError) | fix planned |
| 2026-12-10 | mrJean1/PyGeodesy#88 | Maintainer acknowledged: the next release makes toUtm8(..., strict=False) use the hemisphere as band letter instead of raising UTMError. No reply needed; verify after release. |
