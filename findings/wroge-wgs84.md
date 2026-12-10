# wroge/wgs84 v1.1.7 and wroge/crs v0.0.6 — lineage: independent

Coverage: ~110 EPSG codes; points outside the area of use return "coordinate is out of bounds" (1582 rows, by design).

## B7 — v1.1.7 TM uses e1² instead of e'² (CONFIRMED, NEW; KNOWN-adjacent #30)
`system.go` (`transverseMercator.FromLonLat`/`ToLonLat`, Snyder's USGS series) uses `sph.ei2()` for C = e'² cos²φ
and the 58/330/9/252 e'² terms, but `ei2()` is e1², e1 = (1−√(1−e²))/(1+√(1−e²)) (the footpoint-latitude parameter).
Result: forward 1.03 m at 3° from the CM on the equator (EPSG:32631, (6, 0): 833977.5273 vs PROJ 833978.5569),
0.50 m at 30°N; G7-2 British National Grid (3.2.3.1 pp. 54–55) 7 cm. Re-implementing `system.go` in Python and
swapping only e'² reproduces PROJ to 0.1 mm (`repro/wroge_tm_check.py`).
Issue #30 (open, 2026-09-16) reports the `3/2` integer-division exponent in the inverse and attributes the
remaining ~10 cm to series truncation; that remainder is this bug. Venue: a comment on #30.
The maintainer's reply on #30 points to wroge/crs as the successor.

## B8 — wroge/crs v0.0.6 (and wroge/wgs84 v2 alpha) inverse Krüger coefficient signs (CONFIRMED, NEW)
`tmerc.go`: `h1i := n/2 − (2/3)n² + (37/96)n³ + (1/360)n⁴` and `h2i := (1/48)n² − (1/15)n³ + (437/1440)n⁴`.
G7-2 sec. 3.5.3.1 and Karney (2011) eq. 36 give h1' = … − (1/360)n⁴ and h2' = (1/48)n² + (1/15)n³ − (437/1440)n⁴.
`crs.Transform(32631, 4326)` on the PROJ forward of (6°, 30°) returns latitude 30.000000032 (3.5 mm); with the
corrected coefficients the result is exact (`repro/wroge_crs_go/`, `repro/wroge_v2_tm_inverse_check.py`).
Forward coefficients are correct. wroge/crs has no issues yet.
