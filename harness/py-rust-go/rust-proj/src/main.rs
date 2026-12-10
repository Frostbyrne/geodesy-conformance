//! geodesy-conformance harness: georust `proj` crate 0.31.0 (safe bindings to the system PROJ C library).
//! argv: --prefer epsg|proj4.  Uses Proj::new_known_crs (proj_create_crs_to_crs +
//! proj_normalize_for_visualization => x = easting/longitude, degrees) and Proj::convert.
//! NOTE: the crate's Coord trait is 2D only (x, y), so heights are not transformed; for 3D input points
//! the harness returns the 2D result [x, y] (documented limitation of the binding, not of PROJ).
//! When either CRS is geocentric (proj4 "+proj=geocent" or EPSG:4978) a 2D call cannot be meaningful,
//! so such requests get a per-point "err:2D-only API" instead of a silently wrong answer.
use proj::Proj;
use serde_json::{json, Value};
use std::collections::HashMap;
use std::io::{BufRead, Write};
use std::panic::{catch_unwind, AssertUnwindSafe};

fn forms(v: &Value) -> (Option<String>, Option<String>) {
    if let Some(st) = v.as_str() {
        if st.to_ascii_uppercase().starts_with("EPSG:") { return (Some(st.to_string()), None); }
        return (None, Some(st.to_string()));
    }
    let g = |k: &str| v.get(k).and_then(|x| x.as_str()).map(|x| x.to_string());
    (g("epsg"), g("proj4"))
}

fn proj_version() -> String {
    unsafe {
        let info = proj_sys::proj_info();
        std::ffi::CStr::from_ptr(info.version).to_string_lossy().into_owned()
    }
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

fn handle(line: &str, prefer: &str, cache: &mut HashMap<(String, String), Result<Proj, String>>) -> Value {
    let req: Value = match serde_json::from_str(line) { Ok(v) => v, Err(e) => return json!({"error": format!("harness:bad json {}", e)}) };
    match req.get("op").and_then(|x| x.as_str()) {
        Some("info") => return json!({"impl": format!("georust proj 0.31.0 / proj-sys 0.27.0 (PROJ {})", proj_version()),
                                      "lineage": "wraps-PROJ", "proj_version": proj_version(),
                                      "config": format!("prefer={}", prefer)}),
        Some("transform") => {}
        _ => return json!({"error": "bad op"}),
    }
    let (se, sp) = forms(req.get("src").unwrap_or(&Value::Null));
    let (de, dp) = forms(req.get("dst").unwrap_or(&Value::Null));
    let order: [(&str, &Option<String>, &Option<String>); 2] = if prefer == "proj4" {
        [("proj4", &sp, &dp), ("epsg", &se, &de)]
    } else {
        [("epsg", &se, &de), ("proj4", &sp, &dp)]
    };
    let pick = order.iter().find(|(_, a, b)| a.is_some() && b.is_some());
    let (form, a, b) = match pick {
        Some((f, a, b)) => (*f, (*a).clone().unwrap(), (*b).clone().unwrap()),
        None => return json!({"error": "unsupported_form"}),
    };
    let t = cache.entry((a.clone(), b.clone())).or_insert_with(|| {
        match catch_unwind(|| Proj::new_known_crs(&a, &b, None)) {
            Ok(Ok(p)) => Ok(p),
            Ok(Err(e)) => Err(e.to_string()),
            Err(_) => Err("panic in Proj::new_known_crs".into()),
        }
    });
    let t = match t { Ok(t) => t, Err(e) => return json!({"error": format!("reject:{}", e), "used": form}) };
    let geocent = |e: &Option<String>, p: &Option<String>| {
        p.as_deref().map_or(false, |x| x.contains("proj=geocent")) || e.as_deref() == Some("EPSG:4978")
    };
    let geoc = geocent(&se, &sp) || geocent(&de, &dp);
    let pts = req.get("pts").and_then(|x| x.as_array()).cloned().unwrap_or_default();
    let mut r: Vec<Value> = Vec::with_capacity(pts.len());
    for p in pts.iter() {
        let c: Vec<f64> = p.as_array().map(|a| a.iter().filter_map(|v| v.as_f64()).collect()).unwrap_or_default();
        if c.len() < 2 { r.push(json!("err:bad point")); continue; }
        if geoc { r.push(json!("err:2D-only API (proj crate Coord has no z); geocentric CRS needs 3D")); continue; }
        match catch_unwind(AssertUnwindSafe(|| t.convert((c[0], c[1])))) {
            Err(_) => r.push(json!("err:panic")),
            Ok(Err(e)) => r.push(json!(format!("err:{}", e))),
            Ok(Ok((x, y))) => {
                if x.is_finite() && y.is_finite() { r.push(json!([x, y])); } else { r.push(json!("err:non-finite result")); }
            }
        }
    }
    json!({"r": r, "used": form})
}
