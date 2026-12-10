# georust/proj 0.31.0 (proj-sys 0.27.0, system PROJ 9.8.1) — lineage: wraps-PROJ

0.31.0 is pinned because 0.32 / proj-sys 0.28 require PROJ >= 9.9. The `Coord` trait is 2D: heights are not
transformed and geocentric CRSs cannot be used (452–454 ERROR rows, including one "missing z" caught by the driver's
new check). Everything else matches PROJ, including the LCC 2SP Belgium deviation. Documented limitation; nothing to file.
