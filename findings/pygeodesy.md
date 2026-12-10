# PyGeodesy 26.12.6 — lineage: independent

The harness maps EPSG 4326, 4978, 3857, UTM 326xx/327xx and UPS 32661/32761 onto PyGeodesy APIs; everything else
is REJECT (coverage, not accuracy). Every answered case is within 1 mm (0 OUT_OF_TOLERANCE).

## B9 — `toUtm8(..., strict=False)` raises outside [-80, 84) (CONFIRMED, NEW)
Docstring: "@kwarg strict: If True, restrict lat to UTM ranges". With `strict=False`, any latitude ≥ 84 or < −80
raises `UTMError` / `ValueError`: "band (None), hemipole ('') or zone (31): 'NoneType' object has no attribute 'upper'",
with or without `zone=`. 1,084 ERROR rows: 532 forward rows hit this exception, 552 reverse rows are refused with "outside UTM range [-80, 84)"
(the reverse refusal may be intended; the forward exception is not, since it is an internal AttributeError). Expected for (3°, 84°) zone 31N:
500000.0000, 9328093.8306 (PROJ 9.8.1; GeographicLib 2.5 exact TM agrees in the oracle).
Repro `repro/pygeodesy_toUtm8_strict_false.py`. 26.12.6 is the latest PyPI release. No existing issue found.
