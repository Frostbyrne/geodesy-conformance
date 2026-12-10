// geodesy-conformance harness: proj4js (npm "proj4", proj4-port lineage). JSON lines in/out.
// Uses proj4 strings (EPSG CRSs are supplied by the case files as proj4 strings), else WKT.
// proj4js geographic order is lon/lat in degrees, i.e. already x=east/lon, y=north/lat.
'use strict';
const proj4 = require('proj4');
const readline = require('readline');
const VERSION = require('proj4/package.json').version;

const cache = new Map();
const rejects = new Map();
const ORDER = ['proj4', 'wkt'];

function str(o, k) { return o && typeof o[k] === 'string' && o[k].length ? o[k] : null; }
function msg(e, n) { const m = String(e && e.message !== undefined ? e.message : e).replace(/\n/g, ' '); return m.slice(0, n); }

function handle(req) {
  if (req.op === 'info') {
    return { impl: `proj4js ${VERSION} (npm proj4; node ${process.version})`, lineage: 'proj4-port', config: 'proj4 strings, else wkt' };
  }
  if (req.op !== 'transform') return { error: 'bad op' };
  const s = req.src || {}, d = req.dst || {};
  let form = null, a, b;
  for (const f of ORDER) if (str(s, f) && str(d, f)) { form = f; a = s[f]; b = d[f]; break; }
  if (!form) return { error: 'unsupported_form' };
  const key = form + '\u0001' + a + '\u0001' + b;
  let t = cache.get(key);
  if (!t) {
    if (!rejects.has(key)) {
      try { t = proj4(a, b); if (!t || typeof t.forward !== 'function') throw new Error('no converter'); cache.set(key, t); }
      catch (e) { rejects.set(key, msg(e, 300)); }
    }
    if (!t) return { error: 'reject:' + rejects.get(key), used: form };
  }
  const out = [];
  for (const p of (req.pts || [])) {
    try {
      const inp = p.length >= 3 ? [p[0], p[1], p[2]] : [p[0], p[1]];
      const r = t.forward(inp);
      const arr = Array.isArray(r) ? r : [r.x, r.y, r.z];
      const res = p.length >= 3 ? [arr[0], arr[1], arr[2]] : [arr[0], arr[1]];
      if (res.some(v => typeof v !== 'number' || !Number.isFinite(v))) out.push('err:non-finite result');
      else out.push(res);
    } catch (e) {
      out.push('err:' + msg(e, 200));
    }
  }
  return { r: out, used: form };
}

const rl = readline.createInterface({ input: process.stdin, terminal: false });
rl.on('line', (line) => {
  line = line.trim();
  if (!line) return;
  let resp;
  try { resp = handle(JSON.parse(line)); }
  catch (e) { resp = { error: 'harness:' + msg(e, 300) }; }
  process.stdout.write(JSON.stringify(resp) + '\n');
});
process.on('uncaughtException', (e) => { process.stderr.write('uncaught: ' + e + '\n'); });
