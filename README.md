# geodesy-conformance: cross-library coordinate transformation conformance

**Results:** [`results/SUMMARY.md`](results/SUMMARY.md) (23 configurations of 13 libraries) ·
**Findings:** [`findings/CLASSIFICATION.md`](findings/CLASSIFICATION.md), per-library notes in `findings/`, reproducers in
`findings/repro/` · **Write-up:** [`docs/index.md`](docs/index.md) · **Outreach (6 filed, 2 human-only drafts):** [`OUTREACH.md`](OUTREACH.md)

A conformance lab for coordinate-operation libraries. It runs each library through a
JSON-lines harness against reference cases from three sources:

| source | what | tolerance |
|---|---|---|
| **G7-2** (`cases/g72.jsonl`) | Worked examples from IOGP 373-7-2 (Guidance Note 7-2), September 2019 revision. The values were typed in by hand in `oracle/g72_cases.py`, with section and page for each. | One unit in the last printed decimal (for example 0.01 m, or 0.001" per lat/lon component) |
| **PROJ-gie** (`cases/gie.jsonl`) | `operation/accept/expect/tolerance` blocks from PROJ `test/gie/builtins.gie` and `more_builtins.gie`, pinned to tag 9.8.1 (`f08fa86c`) | The gie tolerance, with gie semantics: 3D Euclidean distance for linear output, geodesic distance for angular output |
| **GeographicLib** (`cases/geographiclib.jsonl`) | C++ GeographicLib v2.5 (`TransverseMercatorExact`, `PolarStereographic`, `Geocentric`, via `oracle/glref`) and Python geographiclib 2.1 (meridian-arc checks) | 1 mm. TM points more than 4° from the CM are `extended-range` and informational only |

The G7-2 PDF is never stored here (IOGP copyright); only numeric values and citations are kept.
The newest revision (v75, Nov 2026) sits behind a registration form, so the September 2019
revision (the latest that can be downloaded directly) is the one cited.

## Layout
```
cases/*.jsonl            reference cases (regenerate with oracle/build_oracle.sh)
oracle/g72_cases.py      G7-2 transcription (citations + derivation notes)
oracle/gie_parse.py      gie -> cases (mirrors gie.cpp semantics)
oracle/geographiclib_cases.py, oracle/glref.cpp   GeographicLib reference generator
oracle/build_oracle.sh   pinned rebuild of everything above (nice 19, 1 core)
harness/<lib>/{impls.json,build.sh,harness*}      one dir per library
harness/pyproj-selftest/known_deviations.json     investigated self-test non-PASS results
driver/run.py            runs all registered impls -> results/
tools/clusters.py        groups non-PASS rows per impl into clusters (for triage)
findings/                CLASSIFICATION.md, <library>.md, repro/ (minimal public-API reproducers)
results/<impl>.jsonl (non-PASS rows, capped), <impl>.summary.json, SUMMARY.md
```

## Harness protocol (JSON lines; flush after every line; must never crash)
```
{"op":"info"} -> {"impl":"<lib + exact version>","lineage":"PROJ|proj4-port|independent|wraps-PROJ","proj_version":"..."}
{"op":"transform","src":{"epsg":"EPSG:4277","proj4":"+proj=longlat ...","wkt":null},
 "dst":{...},"pipeline":"<PROJ pipeline string or null>","pipeline_dir":"forward|inverse",
 "pts":[[x,y(,z)],...]}            (up to 5000 points)
 -> {"r":[[x,y(,z)] | "err:<msg>", ...],"used":"epsg|proj4|wkt|pipeline"}
 -> {"error":"reject:<msg>"}       the library refuses to build the CRS or operation  => REJECT
 -> {"error":"unsupported_form"}   no form this harness can use is supplied           => NOT_APPLICABLE
```
Use EPSG codes when both sides have them, then proj4 strings, then the explicit pipeline. Always
use x = easting/longitude, y = northing/latitude, angles in degrees (for example pyproj
`always_xy=True`). When points carry heights, a 2D geographic CRS must be promoted to 3D so
that heights are transformed. Pipeline-only cases (abridged Molodensky, coordinate-frame
Helmert, gie Helmert/cart) count as NOT_APPLICABLE for libraries without pipeline support.

`impls.json` entries: `{"name":..., "cmd":[...relative to repo root...], "pinned":{...}}`.

## Commands
```
nice -n 19 oracle/build_oracle.sh                 # rebuild oracle inputs + cases
nice -n 19 .venv/bin/python driver/run.py --cap 6000   # all impls; --impl NAME.. --cases 'g72*.jsonl' --cap N --timeout S
nice -n 19 .venv/bin/python driver/run.py --md-only    # rebuild results/SUMMARY.md from results/*.summary.json
.venv/bin/python tools/clusters.py <impl>              # failure clusters
```

## Categories
PASS, OUT_OF_TOLERANCE (`err_m`: metres; geodesic distance for geographic output),
WRONG_AXIS (passes once x/y are swapped; re-checked with a fresh single-point request; counts
as an API/harness problem, not an accuracy result), REJECT, ERROR, CRASH, TIMEOUT,
NOT_APPLICABLE, EXTENDED_RANGE_INFO (`within_tol` recorded).

Driver rules added in the integration round: a 3D case answered with a 2D result is ERROR ("missing z"), never a
height pass; extended-range cases are always EXTENDED_RANGE_INFO (the harness status is kept in `ext_status`), so
REJECT/ERROR on informational cases does not count against a library.

## Libraries tested (2026-12-10)

| harness dir | configurations | lineage |
|---|---|---|
| `harness/cpp` | PROJ C API 9.8.1, GDAL 3.13.2 OGRCT, Boost.Geometry srs 1.91.0 (each `--prefer epsg/proj4`) | PROJ / wraps-PROJ / proj4-port |
| `harness/pyproj-selftest` | pyproj 3.8.0 (epsg, proj4, pipeline) | wraps-PROJ |
| `harness/py-rust-go` | proj4rs 0.3.1, georust/proj 0.31.0, wroge/wgs84 1.1.7, go-spatial/proj 0.3.0, PyGeodesy 26.12.6 | mixed |
| `harness/js-jvm-dotnet` | proj4js 2.23.0, Proj4J 1.5.0, GeoTools 35.2, ProjNet 2.1.0 | proj4-port / independent |

Build each with `nice -n 19 harness/<dir>/build.sh`. Downloaded toolchains and caches (`vendor/`, `bin/`, `build/`,
`obj/`, `node_modules/`, `.venv/`, `third_party/`) are not part of the repository.

## Headline findings

Nine confirmed, previously unreported bugs (details and reproducers in `findings/`):
Boost.Geometry (geocentric targets report failure), PROJ (TOWGS84 of a geocentric BoundCRS ignored; `cart` inverse
accuracy at satellite altitudes), proj4js (`lat_1=0` treated as missing), Proj4J (equatorial ellipsoidal stereographic
inverse returns 0,0), ProjNet (`Mercator_2SP` ignores `standard_parallel_1`), wroge/wgs84 (e1² used for e'² in TM),
wroge/crs (inverse TM coefficient signs), PyGeodesy (`toUtm8(strict=False)` raises). Known: GeoTools GEOT-4834,
wroge/wgs84 #30, PROJ's LCC 2SP Belgium FIXME, legacy spherical `eqc` (fixed in PROJ 9.8.0).

## Licence and citation
Code: MIT (`LICENSE`). Numeric test values are cited facts from IOGP 373-7-2, PROJ's gie files (MIT) and
GeographicLib (MIT); no copyrighted document is stored. Citation metadata: `CITATION.cff`.

Authors: James Byrne; Claude (Anthropic, claude-opus-5-5), autonomous agent. Most of this repository, including the
findings and drafts, was produced by the AI agent.
