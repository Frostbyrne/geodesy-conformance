// geodesy-conformance C/C++ harness core: JSON-lines loop, form selection, never-crash guard.
// One TU per library; each defines a Backend and calls run_harness(argc, argv, backend).
//
// Form selection (per request): the --prefer form first (epsg|proj4), then the other one, then wkt.
// A form is usable when BOTH src and dst supply it (non-null) and the library can consume it. The
// explicit pipeline is used only when no CRS form is usable (and the backend supports pipelines).
// If the library refuses to build the operation -> {"error":"reject:<msg>","used":<form>}, no fallback,
// EXCEPT when the backend marks the failure as "unsupported_code:" (e.g. an EPSG code missing from
// Boost.Geometry's built-in table, i.e. that form is not supported for this CRS): then the next usable
// form is tried and the response carries "fallback":"<form>:<msg>".
// No usable form -> {"error":"unsupported_form"}.
#pragma once
#include <boost/json/src.hpp>
#include <cmath>
#include <csignal>
#include <cstdio>
#include <iostream>
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <vector>

namespace json = boost::json;

struct Forms {
    std::optional<std::string> epsg, proj4, wkt;
    const std::optional<std::string>& get(const std::string& f) const {
        return f == "epsg" ? epsg : f == "proj4" ? proj4 : wkt;
    }
};

inline Forms parse_forms(const json::value* v) {
    Forms f;
    if (!v) return f;
    if (v->is_string()) {
        std::string s(v->as_string().c_str());
        std::string u = s.substr(0, 5);
        for (auto& c : u) c = (char)toupper((unsigned char)c);
        if (u == "EPSG:") f.epsg = s; else if (!s.empty() && s[0] == '+') f.proj4 = s; else f.wkt = s;
        return f;
    }
    if (!v->is_object()) return f;
    auto& o = v->as_object();
    auto g = [&](const char* k) -> std::optional<std::string> {
        auto it = o.find(k);
        if (it == o.end() || !it->value().is_string()) return std::nullopt;
        std::string s(it->value().as_string().c_str());
        if (s.empty()) return std::nullopt;
        return s;
    };
    f.epsg = g("epsg"); f.proj4 = g("proj4"); f.wkt = g("wkt");
    return f;
}

struct Pt { double c[3]; int n; };           // n = 2 or 3 input dims

// An operation built by a backend. transform() fills out[i] (dims in outn[i]) or err[i] (non-empty).
struct Op {
    virtual ~Op() {}
    virtual void transform(const std::vector<Pt>& in, std::vector<Pt>& out, std::vector<std::string>& err) = 0;
};

struct Request {
    std::string form;          // epsg|proj4|wkt|pipeline
    std::string src, dst;      // definitions (empty for pipeline)
    std::string pipeline;
    bool inverse = false;
    bool has_z = false;        // at least one input point carries a height
};

struct Backend {
    virtual ~Backend() {}
    virtual json::object info() = 0;
    virtual std::vector<std::string> forms() = 0;     // forms this library can consume, excluding preference order
    virtual bool supports_pipeline() { return false; }
    // returns nullptr and sets msg on failure (=> reject / fallback)
    virtual std::unique_ptr<Op> build(const Request& r, std::string& msg) = 0;
};

inline json::value num_or_err(double v) { return json::value(v); }

inline json::value handle(Backend& be, const std::string& prefer, const std::string& line,
                          std::map<std::string, std::pair<std::shared_ptr<Op>, std::string>>& cache) {
    json::value req;
    try { req = json::parse(line); } catch (std::exception& e) {
        return json::object{{"error", std::string("harness:bad json: ") + e.what()}};
    }
    if (!req.is_object()) return json::object{{"error", "harness:bad request"}};
    auto& o = req.as_object();
    auto opit = o.find("op");
    std::string op = (opit != o.end() && opit->value().is_string()) ? std::string(opit->value().as_string().c_str()) : "";
    if (op == "info") { auto i = be.info(); i["config"] = "prefer=" + prefer; return i; }
    if (op != "transform") return json::object{{"error", "harness:bad op"}};

    const json::value* sv = o.if_contains("src");
    const json::value* dv = o.if_contains("dst");
    Forms sf = parse_forms(sv), df = parse_forms(dv);
    std::string pipeline;
    if (auto* p = o.if_contains("pipeline"); p && p->is_string()) pipeline = p->as_string().c_str();
    bool inv = false;
    if (auto* p = o.if_contains("pipeline_dir"); p && p->is_string()) inv = std::string(p->as_string().c_str()) == "inverse";

    std::vector<Pt> pts;
    std::vector<std::string> pre_err;
    if (auto* p = o.if_contains("pts"); p && p->is_array()) {
        for (auto& e : p->as_array()) {
            Pt q{{0, 0, 0}, 0};
            bool ok = e.is_array() && e.as_array().size() >= 2;
            if (ok) {
                auto& a = e.as_array();
                q.n = a.size() >= 3 ? 3 : 2;
                for (int k = 0; k < q.n; k++) {
                    if (a[k].is_double()) q.c[k] = a[k].as_double();
                    else if (a[k].is_int64()) q.c[k] = (double)a[k].as_int64();
                    else if (a[k].is_uint64()) q.c[k] = (double)a[k].as_uint64();
                    else ok = false;
                }
            }
            pts.push_back(q);
            pre_err.push_back(ok ? "" : "err:bad point");
        }
    }
    bool has_z = false;
    for (size_t i = 0; i < pts.size(); i++) if (pre_err[i].empty() && pts[i].n == 3) has_z = true;

    std::vector<std::string> order;
    std::string other = prefer == "proj4" ? "epsg" : "proj4";
    std::vector<std::string> sup = be.forms();
    auto supported = [&](const std::string& f) { for (auto& s : sup) if (s == f) return true; return false; };
    for (auto f : {prefer, other, std::string("wkt")})
        if (supported(f) && sf.get(f) && df.get(f)) order.push_back(f);
    if (order.empty() && be.supports_pipeline() && !pipeline.empty()) order.push_back("pipeline");
    if (order.empty()) return json::object{{"error", "unsupported_form"}};

    std::shared_ptr<Op> opp;
    std::string used, first_form, first_msg, fallback;
    for (auto& f : order) {
        Request r;
        r.form = f; r.has_z = has_z; r.inverse = inv;
        if (f == "pipeline") r.pipeline = pipeline; else { r.src = *sf.get(f); r.dst = *df.get(f); }
        std::string key = f + "\x1f" + r.src + "\x1f" + r.dst + "\x1f" + r.pipeline + "\x1f" + (inv ? "i" : "f") + (has_z ? "3" : "2");
        auto it = cache.find(key);
        if (it == cache.end()) {
            std::string msg;
            std::shared_ptr<Op> b;
            try { b = std::shared_ptr<Op>(be.build(r, msg).release()); }
            catch (std::exception& e) { msg = std::string("exception: ") + e.what(); b.reset(); }
            catch (...) { msg = "unknown exception"; b.reset(); }
            if (!b && msg.empty()) msg = "build failed";
            it = cache.emplace(key, std::make_pair(b, msg)).first;
        }
        if (it->second.first) { opp = it->second.first; used = f; break; }
        if (first_form.empty()) { first_form = f; first_msg = it->second.second; }
        if (it->second.second.rfind("unsupported_code:", 0) != 0) break;   // hard reject: no fallback
    }
    if (!opp) {
        if (first_msg.rfind("unsupported_code: ", 0) == 0) first_msg = first_msg.substr(18);
        return json::object{{"error", "reject:" + first_msg}, {"used", first_form}};
    }
    if (!first_form.empty()) fallback = first_form + ":" + first_msg.substr(first_msg.rfind("unsupported_code: ", 0) == 0 ? 18 : 0);

    std::vector<Pt> good, out;
    std::vector<size_t> idx;
    for (size_t i = 0; i < pts.size(); i++) if (pre_err[i].empty()) { good.push_back(pts[i]); idx.push_back(i); }
    std::vector<std::string> err(good.size());
    out.assign(good.size(), Pt{{0, 0, 0}, 2});
    try { if (!good.empty()) opp->transform(good, out, err); }
    catch (std::exception& e) { for (auto& s : err) if (s.empty()) s = std::string("err:exception: ") + e.what(); }
    catch (...) { for (auto& s : err) if (s.empty()) s = "err:unknown exception"; }

    json::array r;
    std::vector<json::value> res(pts.size());
    for (size_t i = 0; i < pts.size(); i++) if (!pre_err[i].empty()) res[i] = json::value(pre_err[i]);
    for (size_t j = 0; j < good.size(); j++) {
        size_t i = idx[j];
        if (!err[j].empty()) { res[i] = json::value(err[j].rfind("err:", 0) == 0 ? err[j] : "err:" + err[j]); continue; }
        bool fin = true;
        for (int k = 0; k < out[j].n; k++) if (!std::isfinite(out[j].c[k])) fin = false;
        if (!fin) { res[i] = json::value("err:non-finite result"); continue; }
        json::array a;
        for (int k = 0; k < out[j].n; k++) a.push_back(json::value(out[j].c[k]));
        res[i] = a;
    }
    for (auto& v : res) r.push_back(v);
    json::object resp{{"r", r}, {"used", used}};
    if (!fallback.empty()) resp["fallback"] = fallback;
    return resp;
}

inline int run_harness(int argc, char** argv, Backend& be) {
    std::string prefer = "epsg";
    for (int i = 1; i + 1 < argc; i++) if (std::string(argv[i]) == "--prefer") prefer = argv[i + 1];
    std::signal(SIGPIPE, SIG_IGN);
    std::ios::sync_with_stdio(false);
    std::map<std::string, std::pair<std::shared_ptr<Op>, std::string>> cache;
    std::string line;
    while (std::getline(std::cin, line)) {
        if (line.find_first_not_of(" \t\r") == std::string::npos) continue;
        json::value resp;
        try { resp = handle(be, prefer, line, cache); }
        catch (std::exception& e) { resp = json::object{{"error", std::string("harness:exception: ") + e.what()}}; }
        catch (...) { resp = json::object{{"error", "harness:unknown exception"}}; }
        std::string s = json::serialize(resp);
        fwrite(s.data(), 1, s.size(), stdout);
        fputc('\n', stdout);
        fflush(stdout);
        if (cache.size() > 2000) cache.clear();
    }
    return 0;
}
