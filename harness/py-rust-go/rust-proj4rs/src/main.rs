//! geodesy-conformance harness: proj4rs (pure-Rust port of proj4js).  JSON lines in/out.
//! argv: --prefer epsg|proj4   (epsg = proj4rs' crs-definitions EPSG->proj4 table, falling back to
//! the supplied proj4 strings; proj4 = supplied proj4 strings only).
//! proj4rs follows proj4js conventions: geographic coordinates are radians on the API, so this
//! harness converts degrees <-> radians for latlong CRSs.  x = easting/longitude always.
use proj4rs::proj::Proj;
use proj4rs::transform::{transform, Transform, TransformClosure};
use serde_json::{json, Value};
use std::collections::HashMap;
use std::io::{BufRead, Write};
use std::panic::{catch_unwind, AssertUnwindSafe};

struct P(f64, f64, f64);
impl Transform for P {
    fn transform_coordinates<F: TransformClosure>(&mut self, f: &mut F) -> proj4rs::errors::Result<()> {
        f(self.0, self.1, self.2).map(|(x, y, z)| {
            self.0 = x;
            self.1 = y;
            self.2 = z;
        })
    }
}

fn s(v: &Value, k: &str) -> Option<String> {
    v.get(k).and_then(|x| x.as_str()).map(|x| x.to_string())
}

/// accepts both the object form {"epsg":..,"proj4":..} and a bare string
fn forms(v: &Value) -> (Option<String>, Option<String>) {
    if let Some(st) = v.as_str() {
        if st.to_ascii_uppercase().starts_with("EPSG:") { return (Some(st.to_string()), None); }
        return (None, Some(st.to_string()));
    }
    (s(v, "epsg"), s(v, "proj4"))
}

fn build(form: &str, d: &str) -> Result<Proj, String> {
    let r = catch_unwind(|| {
        if form == "epsg" {
            let code = d.splitn(2, ':').nth(1).unwrap_or("");
            let c: u16 = code.trim().parse().map_err(|_| format!("bad epsg code {}", d))?;
            Proj::from_epsg_code(c).map_err(|e| format!("{:?}", e))
        } else {
            Proj::from_proj_string(d).map_err(|e| format!("{:?}", e))
        }
    });
    match r { Ok(x) => x, Err(_) => Err("panic in Proj init".into()) }
}

fn main() {
    std::panic::set_hook(Box::new(|_| {}));
    let args: Vec<String> = std::env::args().collect();
    let mut prefer = "epsg".to_string();
    for i in 0..args.len() {
        if args[i] == "--prefer" && i + 1 < args.len() { prefer = args[i + 1].clone(); }
    }
    let mut cache: HashMap<(String, String), Result<Proj, String>> = HashMap::new();
    let stdin = std::io::stdin();
    let mut out = std::io::stdout();
    for line in stdin.lock().lines() {
        let line = match line { Ok(l) => l, Err(_) => break };
        if line.trim().is_empty() { continue; }
        let resp = catch_unwind(AssertUnwindSafe(|| handle(&line, &prefer, &mut cache)))
            .unwrap_or_else(|_| json!({"error": "harness:panic"}));
        let _ = writeln!(out, "{}", resp);
        let _ = out.flush();
    }
}

fn get<'a>(cache: &'a mut HashMap<(String, String), Result<Proj, String>>, form: &str, d: &str) -> &'a Result<Proj, String> {
    cache.entry((form.to_string(), d.to_string())).or_insert_with(|| build(form, d))
}

fn handle(line: &str, prefer: &str, cache: &mut HashMap<(String, String), Result<Proj, String>>) -> Value {
    let req: Value = match serde_json::from_str(line) { Ok(v) => v, Err(e) => return json!({"error": format!("harness:bad json {}", e)}) };
    match req.get("op").and_then(|x| x.as_str()) {
        Some("info") => return json!({"impl": "proj4rs 0.3.1 (crs-definitions 0.6)", "lineage": "proj4-port",
                                      "proj_version": null, "config": format!("prefer={}", prefer)}),
        Some("transform") => {}
        _ => return json!({"error": "bad op"}),
    }
    let (se, sp) = forms(req.get("src").unwrap_or(&Value::Null));
    let (de, dp) = forms(req.get("dst").unwrap_or(&Value::Null));
    // candidate (form, src, dst) in preference order; EPSG falls back to proj4 if the table lacks a code
    let mut cands: Vec<(&str, String, String)> = vec![];
    if prefer == "epsg" { if let (Some(a), Some(b)) = (&se, &de) { cands.push(("epsg", a.clone(), b.clone())); } }
    if let (Some(a), Some(b)) = (&sp, &dp) { cands.push(("proj4", a.clone(), b.clone())); }
    if cands.is_empty() { return json!({"error": "unsupported_form"}); }
    let mut chosen: Option<(&str, String, String)> = None;
    let mut last_err = String::new();
    for (f, a, b) in cands.iter() {
        let ea = get(cache, f, a).as_ref().err().cloned();
        let eb = get(cache, f, b).as_ref().err().cloned();
        match (ea, eb) {
            (None, None) => { chosen = Some((f, a.clone(), b.clone())); break; }
            (x, y) => { last_err = format!("{}: {}", f, x.or(y).unwrap()); }
        }
    }
    let (form, a, b) = match chosen { Some(c) => c, None => {
        let used = cands.last().unwrap().0;
        return json!({"error": format!("reject:{}", last_err), "used": used}); } };
    let src = get(cache, form, &a).as_ref().unwrap() as *const Proj;
    let dst = get(cache, form, &b).as_ref().unwrap() as *const Proj;
    // SAFETY: cache entries are not mutated/removed while these refs are used
    let (src, dst) = unsafe { (&*src, &*dst) };
    let src_ll = src.is_latlong();
    let dst_ll = dst.is_latlong();
    let pts = req.get("pts").and_then(|x| x.as_array()).cloned().unwrap_or_default();
    let mut r: Vec<Value> = Vec::with_capacity(pts.len());
    for p in pts.iter() {
        let c: Vec<f64> = p.as_array().map(|a| a.iter().filter_map(|v| v.as_f64()).collect()).unwrap_or_default();
        if c.len() < 2 { r.push(json!("err:bad point")); continue; }
        let has_z = c.len() >= 3;
        let mut pt = P(c[0], c[1], if has_z { c[2] } else { 0.0 });
        if src_ll { pt.0 = pt.0.to_radians(); pt.1 = pt.1.to_radians(); }
        let res = catch_unwind(AssertUnwindSafe(|| transform(src, dst, &mut pt)));
        match res {
            Err(_) => r.push(json!("err:panic")),
            Ok(Err(e)) => r.push(json!(format!("err:{:?}", e))),
            Ok(Ok(())) => {
                if dst_ll { pt.0 = pt.0.to_degrees(); pt.1 = pt.1.to_degrees(); }
                if !(pt.0.is_finite() && pt.1.is_finite() && pt.2.is_finite()) {
                    r.push(json!("err:non-finite result"));
                } else if has_z { r.push(json!([pt.0, pt.1, pt.2])); } else { r.push(json!([pt.0, pt.1])); }
            }
        }
    }
    json!({"r": r, "used": form})
}
