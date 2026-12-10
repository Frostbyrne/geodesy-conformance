// geodesy-conformance harness: Boost.Geometry srs (header-only C++ port of PROJ.4's projections and
// pj_transform; lineage proj4-port).
// CRS definitions: srs::proj4("<string>") or srs::epsg(code) (Boost's built-in EPSG -> proj4 parameter
// table, boost/geometry/srs/projections/epsg.hpp). Codes missing from that table are not "supported"
// and fall back to the proj4 form (reported in "fallback"); any other construction failure is a reject.
// Operation: srs::transformation<>(src, dst).forward() on 3D cartesian points (x, y, z). Boost (like
// pj_transform) works in radians for geodetic coordinates, so degrees are converted here for latlong
// (non-geocentric) CRSs on both sides. Geocentric CRSs (+proj=geocent) take/return metres.
// Grids: no grid storage is attached (no grid files are shipped); +nadgrids cases fail or are skipped
// by the library exactly as the transformation's empty-grids default does.
// Pipelines are not supported (Boost has no pipeline syntax).
#include "common.hpp"
#include <boost/geometry.hpp>
#include <boost/geometry/srs/epsg.hpp>
#include <boost/geometry/srs/projection.hpp>
#include <boost/geometry/srs/transformation.hpp>
#include <boost/version.hpp>
#include <regex>

namespace bg = boost::geometry;
namespace srs = bg::srs;
using P3 = bg::model::point<double, 3, bg::cs::cartesian>;
static const double D2R = M_PI / 180.0, R2D = 180.0 / M_PI;

enum Kind { K_PROJ, K_LATLONG, K_GEOCENT };

static Kind kind_from_proj4(const std::string& s) {
    static const std::regex ll("\\+proj=(longlat|latlong|lonlat|latlon)(\\s|$)"), gc("\\+proj=geocent(\\s|$)");
    if (std::regex_search(s, gc)) return K_GEOCENT;
    if (std::regex_search(s, ll)) return K_LATLONG;
    return K_PROJ;
}

static Kind kind_from_dpar(const srs::dpar::parameters<>& ps, bool& found) {
    found = false;
    for (auto const& p : ps) {
        if (p.is_id_equal(srs::dpar::proj)) {
            found = true;
            int v = p.get_value<int>();
            if (v == srs::dpar::proj_geocent) return K_GEOCENT;
            if (v == srs::dpar::proj_longlat || v == srs::dpar::proj_latlong || v == srs::dpar::proj_lonlat ||
                v == srs::dpar::proj_latlon) return K_LATLONG;
            return K_PROJ;
        }
    }
    return K_PROJ;
}

static bool parse_epsg(const std::string& s, int& code) {
    if (s.size() < 6) return false;
    try { size_t pos; code = std::stoi(s.substr(5), &pos); return pos == s.size() - 5; } catch (...) { return false; }
}

struct BoostOp : Op {
    srs::transformation<> tr;
    Kind ks, kd;
    template <typename A, typename B> BoostOp(A const& a, B const& b, Kind s, Kind d) : tr(a, b), ks(s), kd(d) {}
    void transform(const std::vector<Pt>& in, std::vector<Pt>& out, std::vector<std::string>& err) override {
        for (size_t i = 0; i < in.size(); i++) {
            double x = in[i].c[0], y = in[i].c[1], z = in[i].n == 3 ? in[i].c[2] : 0.0;
            if (ks == K_LATLONG) { x *= D2R; y *= D2R; }
            P3 pi(x, y, z), po(0, 0, 0);
            bool ok;
            try { ok = tr.forward(pi, po); }
            catch (bg::projection_exception const& e) { err[i] = std::string("err:projection_exception: ") + e.what(); continue; }
            catch (std::exception const& e) { err[i] = std::string("err:exception: ") + e.what(); continue; }
            if (!ok) {
                // Boost 1.91 pj_transform throws projection_exception(0) after a *successful*
                // geodetic->geocentric step (dst +proj=geocent), so forward() reports failure even though
                // the point was written; the written values are included for diagnosis only.
                char buf[160];
                snprintf(buf, sizeof buf, " (output written anyway: %.17g %.17g %.17g)", bg::get<0>(po), bg::get<1>(po), bg::get<2>(po));
                err[i] = std::string("err:transformation::forward returned false") + (kd == K_GEOCENT ? buf : "");
                continue;
            }
            double ox = bg::get<0>(po), oy = bg::get<1>(po), oz = bg::get<2>(po);
            if (ox == HUGE_VAL || oy == HUGE_VAL) { err[i] = "err:HUGE_VAL (invalid point)"; continue; }
            if (kd == K_LATLONG) { ox *= R2D; oy *= R2D; }
            out[i] = Pt{{ox, oy, oz}, (in[i].n == 3 || kd == K_GEOCENT) ? 3 : 2};
        }
    }
};

struct BoostBackend : Backend {
    json::object info() override {
        std::string v = std::to_string(BOOST_VERSION / 100000) + "." + std::to_string(BOOST_VERSION / 100 % 1000) + "." +
                        std::to_string(BOOST_VERSION % 100);
        return json::object{{"impl", "Boost.Geometry srs (Boost " + v + ", header-only)"}, {"lineage", "proj4-port"}};
    }
    std::vector<std::string> forms() override { return {"epsg", "proj4"}; }

    std::unique_ptr<Op> build(const Request& r, std::string& msg) override {
        try {
            if (r.form == "epsg") {
                int cs, cd;
                if (!parse_epsg(r.src, cs) || !parse_epsg(r.dst, cd)) { msg = "unparseable EPSG code"; return nullptr; }
                bool fs, fd;
                auto ps = bg::projections::detail::epsg_to_parameters(cs);
                auto pd = bg::projections::detail::epsg_to_parameters(cd);
                if (ps.empty() || pd.empty()) {
                    msg = "unsupported_code: EPSG code not in Boost.Geometry srs table: " + std::string(ps.empty() ? r.src : r.dst);
                    return nullptr;
                }
                Kind ks = kind_from_dpar(ps, fs), kd = kind_from_dpar(pd, fd);
                return std::make_unique<BoostOp>(srs::epsg(cs), srs::epsg(cd), ks, kd);
            }
            return std::make_unique<BoostOp>(srs::proj4(r.src), srs::proj4(r.dst), kind_from_proj4(r.src), kind_from_proj4(r.dst));
        } catch (bg::projection_exception const& e) {
            msg = std::string("projection_exception: ") + e.what();
        } catch (std::exception const& e) {
            msg = std::string("exception: ") + e.what();
        }
        return nullptr;
    }
};

int main(int argc, char** argv) {
    BoostBackend be;
    return run_harness(argc, argv, be);
}
