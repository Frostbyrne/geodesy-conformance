// geodesy-conformance harness: GDAL OGRCoordinateTransformation (system libgdal; wraps PROJ).
// OGRSpatialReference from "EPSG:n" (SetFromUserInput), proj4 (importFromProj4) or WKT (importFromWkt),
// axis mapping OAMS_TRADITIONAL_GIS_ORDER (x = easting/longitude, degrees).
// Heights: if any point carries z, 2D geographic CRSs are promoted with OGRSpatialReference::PromoteTo3D.
// Pipelines (only when no CRS form is supplied): OGRCoordinateTransformationOptions::SetCoordinateOperation(pipeline,
// inverse) with null CRSs. GDAL then hands coordinates to PROJ unchanged (radians for geodetic sides,
// as documented for SetCoordinateOperation), so the harness converts degrees<->radians itself; which
// sides are angular is read from the same pipeline string via proj_angular_input/output (PROJ C API
// used for this unit query only; the transformation itself runs through GDAL).
#include "common.hpp"
#include <cpl_conv.h>
#include <cpl_error.h>
#include <gdal_version.h>
#include <ogr_spatialref.h>
#include <proj.h>

static const double D2R = M_PI / 180.0, R2D = 180.0 / M_PI;

static std::string lastmsg() {
    const char* m = CPLGetLastErrorMsg();
    return (m && *m) ? std::string(m) : std::string("failed");
}

struct GdalOp : Op {
    OGRCoordinateTransformation* ct; bool ang_in = false, ang_out = false, out3 = false;
    explicit GdalOp(OGRCoordinateTransformation* c) : ct(c) {}
    ~GdalOp() override { OGRCoordinateTransformation::DestroyCT(ct); }
    void transform(const std::vector<Pt>& in, std::vector<Pt>& out, std::vector<std::string>& err) override {
        size_t n = in.size();
        std::vector<double> x(n), y(n), z(n);
        std::vector<int> ok(n, 0);
        for (size_t i = 0; i < n; i++) {
            x[i] = in[i].c[0]; y[i] = in[i].c[1]; z[i] = in[i].n == 3 ? in[i].c[2] : 0.0;
            if (ang_in) { x[i] *= D2R; y[i] *= D2R; }
        }
        CPLErrorReset();
        ct->Transform((int)n, x.data(), y.data(), z.data(), nullptr, ok.data());
        std::string m = lastmsg();
        for (size_t i = 0; i < n; i++) {
            if (!ok[i]) { err[i] = "err:" + m; continue; }
            if (ang_out) { x[i] *= R2D; y[i] *= R2D; }
            out[i] = Pt{{x[i], y[i], z[i]}, (in[i].n == 3 || out3) ? 3 : 2};
        }
    }
};

struct GdalBackend : Backend {
    GdalBackend() { CPLPushErrorHandler(CPLQuietErrorHandler); CPLSetConfigOption("OSR_DEFAULT_AXIS_MAPPING_STRATEGY", "TRADITIONAL_GIS_ORDER"); }
    json::object info() override {
        int maj = 0, mn = 0, pat = 0;
        OSRGetPROJVersion(&maj, &mn, &pat);
        std::string pv = std::to_string(maj) + "." + std::to_string(mn) + "." + std::to_string(pat);
        return json::object{{"impl", std::string("GDAL ") + GDAL_RELEASE_NAME + " OGRCoordinateTransformation (system libgdal)"},
                            {"lineage", "wraps-PROJ"}, {"proj_version", pv}};
    }
    std::vector<std::string> forms() override { return {"epsg", "proj4", "wkt"}; }
    bool supports_pipeline() override { return true; }

    bool make(OGRSpatialReference& s, const Request& r, const std::string& def, std::string& msg) {
        CPLErrorReset();
        OGRErr e;
        if (r.form == "epsg") e = s.SetFromUserInput(def.c_str());
        else if (r.form == "proj4") e = s.importFromProj4(def.c_str());
        else e = s.importFromWkt(def.c_str());
        if (e != OGRERR_NONE) { msg = "import(" + def.substr(0, 80) + "): OGRErr " + std::to_string(e) + " " + lastmsg(); return false; }
        s.SetAxisMappingStrategy(OAMS_TRADITIONAL_GIS_ORDER);
        if (r.has_z && s.IsGeographic() && s.GetAxesCount() == 2) s.PromoteTo3D(nullptr);
        return true;
    }
    std::unique_ptr<Op> build(const Request& r, std::string& msg) override {
        if (r.form == "pipeline") {
            OGRCoordinateTransformationOptions opt;
            if (!opt.SetCoordinateOperation(r.pipeline.c_str(), r.inverse)) { msg = "SetCoordinateOperation: " + lastmsg(); return nullptr; }
            CPLErrorReset();
            OGRCoordinateTransformation* ct = OGRCreateCoordinateTransformation(nullptr, nullptr, opt);
            if (!ct) { msg = "OGRCreateCoordinateTransformation(pipeline): " + lastmsg(); return nullptr; }
            auto op = std::make_unique<GdalOp>(ct);
            PJ_CONTEXT* pc = proj_context_create();
            proj_log_level(pc, PJ_LOG_NONE);
            if (PJ* P = proj_create(pc, r.pipeline.c_str())) {
                PJ_DIRECTION d = r.inverse ? PJ_INV : PJ_FWD;
                op->ang_in = proj_angular_input(P, d) && !proj_degree_input(P, d);
                op->ang_out = proj_angular_output(P, d) && !proj_degree_output(P, d);
                proj_destroy(P);
            }
            proj_context_destroy(pc);
            return op;
        }
        OGRSpatialReference s, d;
        if (!make(s, r, r.src, msg) || !make(d, r, r.dst, msg)) return nullptr;
        CPLErrorReset();
        OGRCoordinateTransformation* ct = OGRCreateCoordinateTransformation(&s, &d);
        if (!ct) { msg = "OGRCreateCoordinateTransformation: " + lastmsg(); return nullptr; }
        auto op = std::make_unique<GdalOp>(ct);
        op->out3 = d.IsGeocentric();
        return op;
    }
};

int main(int argc, char** argv) {
    GdalBackend be;
    return run_harness(argc, argv, be);
}
