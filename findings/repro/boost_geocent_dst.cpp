// Boost.Geometry srs: transformation to a geocentric CRS reports failure although the
// ECEF output is correct. Build: g++ -std=c++17 -O1 boost_geocent_dst.cpp -o /tmp/boost_geocent_dst
#include <boost/geometry.hpp>
#include <boost/geometry/srs/transformation.hpp>
#include <boost/version.hpp>
#include <cstdio>
namespace bg = boost::geometry;
int main() {
    using pt = bg::model::point<double, 3, bg::cs::cartesian>;
    bg::srs::transformation<> tr(bg::srs::proj4("+proj=longlat +ellps=WGS84"),
                                 bg::srs::proj4("+proj=geocent +ellps=WGS84"));
    const double d2r = 0.017453292519943295;
    pt in(2.0 * d2r, 53.0 * d2r, 100.0), out(0, 0, 0);   // lon, lat in radians, h in m
    bool ok = tr.forward(in, out);
    std::printf("Boost %d: forward() returned %s; out = %.4f %.4f %.4f\n", BOOST_VERSION,
                ok ? "true" : "false", bg::get<0>(out), bg::get<1>(out), bg::get<2>(out));
    // independent: GeographicLib 2.5 Geocentric and PROJ 9.8.1 cs2cs both give X=3844396.5805 Y=134249.2868 Z=5070623.3669
    return ok ? 0 : 1;
}
