// proj4js: a standard parallel of 0 (lat_1=0) is replaced by lat_0 (Proj.js: `json.lat1 = json.lat1 || json.lat0`).
// Run: node proj4js_aea_lat1_zero.cjs /path/to/node_modules/proj4      (tested proj4 2.23.0 = latest release)
const proj4 = require(process.argv[2] || 'proj4');
const ll = '+proj=longlat +ellps=GRS80';
const show = (s) => console.log(s.padEnd(56), JSON.stringify(proj4(ll, s, [2, 1])));
// 1) PROJ test suite case builtins.gie (aea, lat_1=0, lat_2=2): expected 222571.608757106 110653.326743030
show('+proj=aea +ellps=GRS80 +lat_1=0 +lat_2=2');            // -> [NaN, NaN] (lat1 becomes undefined)
// 2) with lat_0 set, lat_1=0 silently becomes lat_1=lat_0=10: wrong by ~37 km
show('+proj=aea +ellps=GRS80 +lat_1=0 +lat_2=30 +lat_0=10');  // proj4js 230788.66 -977815.98
show('+proj=aea +ellps=GRS80 +lat_1=1e-12 +lat_2=30 +lat_0=10'); // 221668.63 -1013330.82 (continuous limit)
// PROJ 9.8.1 cs2cs: 221668.628898 -1013330.816678 ; same pattern for +proj=lcc and +proj=eqdc
show('+proj=lcc +ellps=GRS80 +lat_1=0 +lat_2=30 +lat_0=10');  // PROJ: 221627.137147 -975147.543568
