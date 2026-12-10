#!/usr/bin/env python3
"""geodesy-conformance driver.

Runs every library configuration registered in harness/*/impls.json against cases/*.jsonl and
classifies each case:
  PASS, OUT_OF_TOLERANCE (error in metres reported), WRONG_AXIS (would pass with x/y swapped;
  re-verified with a single-point request - an API/harness issue, reported separately), REJECT
  (library refuses to instantiate a CRS/operation), EXTENDED_RANGE_INFO (informational
  extended-range case; within_tol flag kept), ERROR (per-point error), CRASH, TIMEOUT,
  NOT_APPLICABLE (no definition form usable by this harness, e.g. pipeline-only case).

Usage: nice -n 19 python driver/run.py [--impl NAME ...] [--cases GLOB] [--cap N] [--timeout S]
Outputs: results/<impl>.jsonl (non-PASS rows, capped), results/<impl>.summary.json, results/SUMMARY.md
"""
import argparse, glob, json, math, os, select, subprocess, sys, time, collections
from geographiclib.geodesic import Geodesic

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEOD = Geodesic.WGS84
BATCH = 5000

def load_cases(pattern):
    cases = []
    for fn in sorted(glob.glob(os.path.join(ROOT, "cases", pattern))):
        for line in open(fn):
            if line.strip():
                cases.append(json.loads(line))
    return cases

def load_impls():
    impls = []
    for fn in sorted(glob.glob(os.path.join(ROOT, "harness", "*", "impls.json"))):
        for e in json.load(open(fn)):
            e["_dir"] = os.path.dirname(fn)
            impls.append(e)
    return impls

class Harness:
    def __init__(self, impl, timeout):
        self.impl, self.timeout, self.p = impl, timeout, None
        self.start()

    def start(self):
        self.p = subprocess.Popen(self.impl["cmd"], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, bufsize=1,
                                  preexec_fn=lambda: os.nice(19))

    def kill(self):
        if self.p and self.p.poll() is None:
            self.p.kill()  # only the PID we started
            self.p.wait()

    def request(self, obj):
        """returns (status, response) with status in ok|CRASH|TIMEOUT"""
        if self.p.poll() is not None:
            self.start()
        try:
            self.p.stdin.write(json.dumps(obj) + "\n"); self.p.stdin.flush()
        except (BrokenPipeError, OSError):
            self.kill(); self.start(); return "CRASH", None
        r, _, _ = select.select([self.p.stdout], [], [], self.timeout)
        if not r:
            self.kill(); self.start(); return "TIMEOUT", None
        line = self.p.stdout.readline()
        if not line:
            self.kill(); self.start(); return "CRASH", None
        try:
            return "ok", json.loads(line)
        except ValueError:
            return "CRASH", {"raw": line[:200]}

def wrap180(d):
    return (d + 180.0) % 360.0 - 180.0

def evaluate(case, got):
    """returns (within_tol, err_m, detail dict)"""
    exp, tol, dk = case["expect"], case["tol"], case["dst_kind"]
    if len(got) < 2 or any(not isinstance(v, (int, float)) or not math.isfinite(v) for v in got):
        return False, float("inf"), {"why": "non-finite"}
    if len(exp) > 2 and len(got) < 3:
        # a harness that drops z must not pass the height check by default (dz=0)
        return False, float("inf"), {"why": "missing-z"}
    det = {}
    if dk == "geographic":
        geo = GEOD.Inverse(exp[1], exp[0], max(-90.0, min(90.0, got[1])), got[0])["s12"]
        dz = abs(got[2] - exp[2]) if len(exp) > 2 and len(got) > 2 else 0.0
        err_m = math.hypot(geo, dz)
        dlat = abs(got[1] - exp[1]) * 3600.0
        dlon = abs(wrap180(got[0] - exp[0])) * 3600.0
        det.update(dlat_arcsec=dlat, dlon_arcsec=dlon, geodesic_m=geo, dz_m=dz)
        if tol["mode"] == "component":
            ok = dlat <= tol["xy"] * (1 + 1e-9) and dlon <= tol["xy"] * (1 + 1e-9)
            if abs(exp[1]) > 89.99:   # longitude meaningless at the pole
                ok = dlat <= tol["xy"] * (1 + 1e-9)
            if "z" in tol and len(exp) > 2:
                ok = ok and dz <= tol["z"] * (1 + 1e-9)
        else:
            ok = err_m <= tol["value"] * (1 + 1e-9)
        return ok, err_m, det
    # projected / geocentric
    n = min(len(exp), len(got)) if dk == "geocentric" else 2
    d = [abs(got[i] - exp[i]) for i in range(n)]
    u2m = tol.get("unit_to_m", 1.0)
    err = math.sqrt(sum(x * x for x in d))
    det.update(d=d)
    if tol["mode"] == "component":
        ok = all(x <= tol["xy"] * (1 + 1e-9) for x in d)
    else:
        ok = err <= tol["value"] * (1 + 1e-9)
    return ok, err * u2m, det

def swapped(v):
    return [v[1], v[0]] + list(v[2:])

def form_key(case):
    return json.dumps([case["src"], case["dst"], case.get("pipeline"), case.get("pipeline_dir", case["direction"])],
                      sort_keys=True)

def make_req(case, pts):
    return {"op": "transform", "src": case["src"], "dst": case["dst"], "pipeline": case.get("pipeline"),
            "pipeline_dir": case.get("pipeline_dir", "forward"), "pts": pts}

def run_impl(impl, cases, cap, timeout):
    h = Harness(impl, timeout)
    st, info = h.request({"op": "info"})
    info = info if st == "ok" else {"impl": impl["name"], "error": st}
    groups = collections.OrderedDict()
    for c in cases:
        groups.setdefault(form_key(c), []).append(c)
    rows = []
    t0 = time.time()
    for key, cs in groups.items():
        for k in range(0, len(cs), BATCH):
            chunk = cs[k:k + BATCH]
            st, resp = h.request(make_req(chunk[0], [c["input"] for c in chunk]))
            for i, c in enumerate(chunk):
                row = {"id": c["id"], "source": c["source"], "family": c["family"], "method": c["method"],
                       "direction": c["direction"], "category": c["category"]}
                if st != "ok":
                    row["status"] = st
                elif "error" in resp:
                    e = resp["error"]
                    row["status"] = ("NOT_APPLICABLE" if e == "unsupported_form" else
                                     "REJECT" if e.startswith("reject:") else "ERROR")
                    row["msg"] = e[:300]; row["used"] = resp.get("used")
                else:
                    r = resp.get("r", [])
                    row["used"] = resp.get("used")
                    got = r[i] if i < len(r) else "err:missing result"
                    if isinstance(got, str):
                        row["status"], row["msg"] = "ERROR", got[:300]
                    elif isinstance(got, list) and len(c["expect"]) > 2 and len(got) < 3:
                        row["status"], row["msg"] = "ERROR", "missing z: 3D case answered with a 2D result"
                        row["got"] = got
                    else:
                        ok, err_m, det = evaluate(c, got)
                        row.update(got=got, expect=c["expect"], err_m=err_m, detail=det)
                        if c["category"] == "extended-range":
                            row["status"], row["within_tol"] = "EXTENDED_RANGE_INFO", ok
                        elif ok:
                            row["status"] = "PASS"
                        else:
                            ok2, err2, _ = evaluate(c, swapped(got))
                            if ok2:
                                # re-verify with a fresh single-point request
                                st2, resp2 = h.request(make_req(c, [c["input"]]))
                                g2 = resp2.get("r", ["x"])[0] if st2 == "ok" and resp2 and "r" in resp2 else "x"
                                re_ok = not isinstance(g2, str) and evaluate(c, swapped(g2))[0]
                                row["status"] = "WRONG_AXIS" if re_ok else "OUT_OF_TOLERANCE"
                                row["reverified"] = re_ok
                            else:
                                row["status"] = "OUT_OF_TOLERANCE"
                if c["category"] == "extended-range" and row["status"] != "EXTENDED_RANGE_INFO":
                    # informational cases never count as failures, whatever the harness answered
                    row["ext_status"], row["status"], row["within_tol"] = row["status"], "EXTENDED_RANGE_INFO", False
                rows.append(row)
    h.kill()
    return info, rows, time.time() - t0

def summarise(impl, info, rows, cap, secs):
    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    name = impl["name"]
    bad = [r for r in rows if r["status"] != "PASS"]
    bad.sort(key=lambda r: (r["status"] == "EXTENDED_RANGE_INFO", r["status"] == "NOT_APPLICABLE", -(r.get("err_m") or 0)
                            if isinstance(r.get("err_m"), float) and math.isfinite(r.get("err_m")) else 0))
    with open(os.path.join(ROOT, "results", name + ".jsonl"), "w") as f:
        for r in bad[:cap]:
            f.write(json.dumps(r) + "\n")
    by = collections.defaultdict(collections.Counter)
    bysrc = collections.defaultdict(collections.Counter)
    for r in rows:
        by[r["family"]][r["status"]] += 1
        bysrc[r["source"]][r["status"]] += 1
    ext = [r for r in rows if r["status"] == "EXTENDED_RANGE_INFO"]
    summ = {"impl": name, "info": info, "lineage": impl.get("lineage") or info.get("lineage", "?"), "seconds": round(secs, 1), "n": len(rows),
            "status": dict(collections.Counter(r["status"] for r in rows)),
            "by_family": {k: dict(v) for k, v in sorted(by.items())},
            "by_source": {k: dict(v) for k, v in sorted(bysrc.items())},
            "extended_range": {"n": len(ext), "within_tol": sum(1 for r in ext if r.get("within_tol")),
                               "max_err_m": max([r["err_m"] for r in ext if math.isfinite(r.get("err_m", float("inf")))] or [None])},
            "rows_written": min(len(bad), cap), "rows_non_pass": len(bad)}
    json.dump(summ, open(os.path.join(ROOT, "results", name + ".summary.json"), "w"), indent=1)
    return summ

def rate(c):
    app = sum(v for k, v in c.items() if k not in ("NOT_APPLICABLE", "EXTENDED_RANGE_INFO"))
    return ("%.1f%% (%d/%d)" % (100.0 * c.get("PASS", 0) / app, c.get("PASS", 0), app)) if app else "n/a"

def write_md(summaries):
    fams = sorted({f for s in summaries for f in s["by_family"]})
    L = ["# geodesy-conformance results", "",
         "Pass rate = PASS / applicable normative cases (NOT_APPLICABLE and EXTENDED_RANGE_INFO excluded).", "",
         "| impl | lineage | " + " | ".join(fams) + " | all |", "|---|---|" + "---|" * (len(fams) + 1)]
    for s in summaries:
        L.append("| %s | %s | " % (s["impl"], s.get("lineage", "?")) + " | ".join(rate(collections.Counter(s["by_family"].get(f, {}))) if f in s["by_family"] else "-" for f in fams)
                 + " | %s |" % rate(collections.Counter(s["status"])))
    L += ["", "## Overview by source", "",
          "Coverage-sensitive: REJECT (library cannot build the CRS/operation) counts against the rate. "
          "See findings/CLASSIFICATION.md for which non-PASS results are documented limitations and which are candidate bugs.", "",
          "| impl | lineage | all normative | G7-2 | PROJ-gie | GeographicLib | OOT | REJECT | ERROR | N/A |", "|---|---|---|---|---|---|---|---|---|---|"]
    for s in summaries:
        gl = collections.Counter()
        for k, v in s["by_source"].items():
            if k.startswith("GeographicLib"):
                gl.update(v)
        st = s["status"]
        L.append("| %s | %s | %s | %s | %s | %s | %d | %d | %d | %d |" % (
            s["impl"], s.get("lineage", "?"), rate(collections.Counter(st)),
            rate(collections.Counter(s["by_source"].get("G7-2", {}))), rate(collections.Counter(s["by_source"].get("PROJ-gie", {}))),
            rate(gl), st.get("OUT_OF_TOLERANCE", 0), st.get("REJECT", 0), st.get("ERROR", 0), st.get("NOT_APPLICABLE", 0)))
    L += ["", "## Status counts", "", "| impl | " + " | ".join(
        ["PASS", "OUT_OF_TOLERANCE", "WRONG_AXIS", "REJECT", "ERROR", "CRASH", "TIMEOUT", "NOT_APPLICABLE", "EXTENDED_RANGE_INFO"]) + " |",
          "|---|" + "---|" * 9]
    for s in summaries:
        L.append("| %s | " % s["impl"] + " | ".join(str(s["status"].get(k, 0)) for k in
                 ["PASS", "OUT_OF_TOLERANCE", "WRONG_AXIS", "REJECT", "ERROR", "CRASH", "TIMEOUT", "NOT_APPLICABLE", "EXTENDED_RANGE_INFO"]) + " |")
    L += ["", "## By source", ""]
    for s in summaries:
        L.append("- **%s** (%s): " % (s["impl"], s["info"].get("impl", "?")) + "; ".join(
            "%s %s" % (k, rate(collections.Counter(v))) for k, v in s["by_source"].items()))
    L += ["", "## Extended range (informational: TM > 4 deg from CM)", ""]
    for s in summaries:
        e = s["extended_range"]
        L.append("- %s: %d cases, %d within 1 mm, max error %s m" % (s["impl"], e["n"], e["within_tol"], e["max_err_m"]))
    L += ["", "WRONG_AXIS rows are API/harness axis-order issues (re-verified with a fresh single-point request) and are reported separately from accuracy.", ""]
    open(os.path.join(ROOT, "results", "SUMMARY.md"), "w").write("\n".join(L))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--impl", nargs="*")
    ap.add_argument("--cases", default="*.jsonl")
    ap.add_argument("--cap", type=int, default=3000)
    ap.add_argument("--timeout", type=float, default=120.0)
    ap.add_argument("--md-only", action="store_true", help="rebuild results/SUMMARY.md from existing summaries")
    a = ap.parse_args()
    if a.md_only:
        names = [i["name"] for i in load_impls()]
        ss = {json.load(open(fn))["impl"]: json.load(open(fn)) for fn in glob.glob(os.path.join(ROOT, "results", "*.summary.json"))}
        write_md([ss[n] for n in names if n in ss]); return
    cases = load_cases(a.cases)
    impls = [i for i in load_impls() if not a.impl or i["name"] in a.impl]
    summaries = []
    for impl in impls:
        info, rows, secs = run_impl(impl, cases, a.cap, a.timeout)
        s = summarise(impl, info, rows, a.cap, secs)
        summaries.append(s)
        print("%-28s %s  %.0fs" % (impl["name"], json.dumps(s["status"]), secs), file=sys.stderr)
    # merge with existing summaries for impls not run this time
    have = {s["impl"] for s in summaries}
    for fn in sorted(glob.glob(os.path.join(ROOT, "results", "*.summary.json"))):
        s = json.load(open(fn))
        if s["impl"] not in have and any(s["impl"] == i["name"] for i in load_impls()):
            summaries.append(s)
    write_md(summaries)

if __name__ == "__main__":
    main()
