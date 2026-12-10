# go-spatial/proj v0.3.0 — lineage: proj4-port

Coverage-limited by design: the public `Convert` API supports EPSG:4326 ↔ 3395/3857/4087 only, the core
supports merc/utm/etmerc/aea/eqc (plus a few others) and no datum shifts. UTM: 3250/3251 GeographicLib cases pass.
Deviations: spherical `eqc` (25.3 km; up to 205 km on gie eqc cases), `+R_C` ignored. Both are inherited
PROJ.4 behaviour (PROJ fixed eqc in 9.8.0). The project's last tag is from 2019-era code; nothing new to file.
