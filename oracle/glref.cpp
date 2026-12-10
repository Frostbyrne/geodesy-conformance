// glref: thin CLI over GeographicLib (C++, pinned v2.5) used to generate reference cases.
// stdin lines:  tm a f k0 lon0 lat lon | tmr a f k0 lon0 x y | ps a f k0 N|S lat lon | psr a f k0 N|S x y
//               psb a f lat_ts lon0 N|S lat lon | psbr a f lat_ts lon0 N|S x y
//               cart a f lat lon h | cartr a f X Y Z
// Output: full-precision numbers (%.12f style) or "ERR msg".
#include <GeographicLib/TransverseMercatorExact.hpp>
#include <GeographicLib/PolarStereographic.hpp>
#include <GeographicLib/Geocentric.hpp>
#include <GeographicLib/Constants.hpp>
#include <iostream>
#include <sstream>
#include <string>
#include <cstdio>
#include <cmath>
using namespace GeographicLib;
int main() {
  std::string line;
  while (std::getline(std::cin, line)) {
    std::istringstream is(line); std::string op; is >> op;
    try {
      if (op == "tm" || op == "tmr") {
        double a, f, k0, lon0, p, q; is >> a >> f >> k0 >> lon0 >> p >> q;
        TransverseMercatorExact tm(a, f, k0, true);  // extendp=true
        if (op == "tm") { double x, y; tm.Forward(lon0, p, q, x, y); std::printf("%.9f %.9f\n", x, y); }
        else { double lat, lon; tm.Reverse(lon0, p, q, lat, lon); std::printf("%.14f %.14f\n", lat, lon); }
      } else if (op == "ps" || op == "psr") {
        double a, f, k0, p, q; std::string h; is >> a >> f >> k0 >> h >> p >> q;
        PolarStereographic ps(a, f, k0); bool north = (h == "N");
        if (op == "ps") { double x, y; ps.Forward(north, p, q, x, y); std::printf("%.9f %.9f\n", x, y); }
        else { double lat, lon; ps.Reverse(north, p, q, lat, lon); std::printf("%.14f %.14f\n", lat, lon); }
      } else if (op == "psb" || op == "psbr") {
        // variant B: unit scale at latitude lat_ts, central meridian lon0
        double a, f, lat_ts, lon0, p, q; std::string h; is >> a >> f >> lat_ts >> lon0 >> h >> p >> q;
        PolarStereographic ps(a, f, 1.0); ps.SetScale(std::fabs(lat_ts), 1.0); bool north = (h == "N");
        if (op == "psb") { double x, y; ps.Forward(north, p, q - lon0, x, y); std::printf("%.9f %.9f\n", x, y); }
        else { double lat, lon; ps.Reverse(north, p, q, lat, lon); lon += lon0; if (lon > 180) lon -= 360; if (lon < -180) lon += 360; std::printf("%.14f %.14f\n", lat, lon); }
      } else if (op == "cart" || op == "cartr") {
        double a, f, p, q, r; is >> a >> f >> p >> q >> r; Geocentric g(a, f);
        if (op == "cart") { double X, Y, Z; g.Forward(p, q, r, X, Y, Z); std::printf("%.9f %.9f %.9f\n", X, Y, Z); }
        else { double lat, lon, h; g.Reverse(p, q, r, lat, lon, h); std::printf("%.14f %.14f %.9f\n", lat, lon, h); }
      } else std::printf("ERR unknown op\n");
    } catch (const std::exception& e) { std::printf("ERR %s\n", e.what()); }
    std::fflush(stdout);
  }
}
