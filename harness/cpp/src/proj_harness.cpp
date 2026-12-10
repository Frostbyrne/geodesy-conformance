// geodesy-conformance harness: PROJ C API used directly (system libproj).
// CRS pairs: proj_create_crs_to_crs(src, dst) + proj_normalize_for_visualization (x = easting/longitude,
// degrees); per-point proj_trans (PROJ picks the operation per point by area of use).
// Heights: if any point carries z, 2D geographic CRSs are promoted with proj_crs_promote_to_3D.
// Pipelines (only when no CRS form is supplied): proj_create(pipeline), PJ_FWD/PJ_INV per pipeline_dir; degree<->radian
// conversion decided by proj_angular_input/output and proj_degree_input/output.
#include "common.hpp"
#include <proj.h>

static const double D2R = M_PI / 180.0, R2D = 180.0 / M_PI;

static std::string errmsg(PJ_CONTEXT* ctx, PJ* P) {
    int e = P ? proj_errno(P) : proj_context_errno(ctx);
    const char* s = proj_context_errno_string(ctx, e);
    return std::string(s ? s : "unknown") + " (errno " + std::to_string(e) + ")";
}

struct ProjOp : Op {
    PJ_CONTEXT* ctx; PJ* P; bool pipeline, inv; bool ang_in = false, ang_out = false; bool out3 = false;
    ProjOp(PJ_CONTEXT* c, PJ* p, bool pl, bool i) : ctx(c), P(p), pipeline(pl), inv(i) {}
    ~ProjOp() override { if (P) proj_destroy(P); }
    void transform(const std::vector<Pt>& in, std::vector<Pt>& out, std::vector<std::string>& err) override {
        PJ_DIRECTION dir = inv ? PJ_INV : PJ_FWD;
        for (size_t i = 0; i < in.size(); i++) {
            PJ_COORD c = proj_coord(in[i].c[0], in[i].c[1], in[i].n == 3 ? in[i].c[2] : 0.0, 0.0);
            if (ang_in) { c.v[0] *= D2R; c.v[1] *= D2R; }
            proj_errno_reset(P);
            PJ_COORD r = proj_trans(P, dir, c);
            int e = proj_errno(P);
            if (e != 0 || r.v[0] == HUGE_VAL || !std::isfinite(r.v[0]) || !std::isfinite(r.v[1])) {
                err[i] = "err:" + std::string(e ? errmsg(ctx, P) : "HUGE_VAL/non-finite");
                continue;
            }
            if (ang_out) { r.v[0] *= R2D; r.v[1] *= R2D; }
            int n = (in[i].n == 3 || out3) ? 3 : 2;
            out[i] = Pt{{r.v[0], r.v[1], r.v[2]}, n};
        }
    }
};

struct ProjBackend : Backend {
    PJ_CONTEXT* ctx = proj_context_create();
    ProjBackend() { proj_log_level(ctx, PJ_LOG_NONE); }
    json::object info() override {
        PJ_INFO i = proj_info();
        return json::object{{"impl", std::string("PROJ C API ") + i.version + " (direct, system libproj)"},
                            {"lineage", "PROJ"}, {"proj_version", i.version}};
    }
    std::vector<std::string> forms() override { return {"epsg", "proj4", "wkt"}; }
    bool supports_pipeline() override { return true; }

    static bool is_geocentric(PJ_CONTEXT* ctx, PJ* crs) {
        PJ_TYPE t = proj_get_type(crs);
        if (t == PJ_TYPE_GEOCENTRIC_CRS) return true;
        if (t == PJ_TYPE_BOUND_CRS) {
            PJ* b = proj_get_source_crs(ctx, crs);
            bool g = b && proj_get_type(b) == PJ_TYPE_GEOCENTRIC_CRS;
            if (b) proj_destroy(b);
            return g;
        }
        return false;
    }
    PJ* make_crs(const std::string& def, bool has_z, std::string& msg, bool& geoc) {
        proj_context_errno(ctx);
        // A bare proj4 string is a coordinate operation for proj_create; "+type=crs" makes it a CRS.
        std::string d = def;
        if (!d.empty() && d[0] == '+' && d.find("+type=crs") == std::string::npos) d += " +type=crs";
        PJ* c = proj_create(ctx, d.c_str());
        if (!c) { msg = "proj_create(" + def.substr(0, 80) + "): " + errmsg(ctx, nullptr); return nullptr; }
        geoc = is_geocentric(ctx, c);
        if (has_z) {
            PJ* c3 = proj_crs_promote_to_3D(ctx, nullptr, c);   // no-op/null for non-2D-geographic CRSs
            if (c3) { proj_destroy(c); c = c3; }
        }
        return c;
    }
    std::unique_ptr<Op> build(const Request& r, std::string& msg) override {
        if (r.form == "pipeline") {
            PJ* P = proj_create(ctx, r.pipeline.c_str());
            if (!P) { msg = "proj_create(pipeline): " + errmsg(ctx, nullptr); return nullptr; }
            auto op = std::make_unique<ProjOp>(ctx, P, true, r.inverse);
            PJ_DIRECTION d = r.inverse ? PJ_INV : PJ_FWD;
            op->ang_in = proj_angular_input(P, d) && !proj_degree_input(P, d);
            op->ang_out = proj_angular_output(P, d) && !proj_degree_output(P, d);
            return op;
        }
        bool gs = false, gd = false;
        PJ* s = make_crs(r.src, r.has_z, msg, gs);
        if (!s) return nullptr;
        PJ* d = make_crs(r.dst, r.has_z, msg, gd);
        if (!d) { proj_destroy(s); return nullptr; }
        PJ* P = proj_create_crs_to_crs_from_pj(ctx, s, d, nullptr, nullptr);
        proj_destroy(s); proj_destroy(d);
        if (!P) { msg = "proj_create_crs_to_crs: " + errmsg(ctx, nullptr); return nullptr; }
        PJ* N = proj_normalize_for_visualization(ctx, P);
        proj_destroy(P);
        if (!N) { msg = "proj_normalize_for_visualization: " + errmsg(ctx, nullptr); return nullptr; }
        // A single operation that PROJ cannot instantiate (e.g. unsupported method such as Polar
        // Stereographic variant C, or geocentric<->geocentric BoundCRS pairs) is a build-time reject,
        // as in pyproj's Transformer. PJ_TYPE_UNKNOWN = set of candidate operations chosen per point.
        if (proj_get_type(N) != PJ_TYPE_UNKNOWN && !proj_coordoperation_is_instantiable(ctx, N)) {
            msg = "operation not instantiable by PROJ";
            proj_destroy(N);
            return nullptr;
        }
        auto op = std::make_unique<ProjOp>(ctx, N, false, false);
        op->out3 = gd;
        return op;
    }
};

int main(int argc, char** argv) {
    ProjBackend be;
    return run_harness(argc, argv, be);
}
