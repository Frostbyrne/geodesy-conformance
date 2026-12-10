#!/bin/sh
# Builds the C/C++ harnesses (nice 19, one compile at a time).  Outputs: ./bin/gc-{boost,proj,gdal}.
#   Boost.Geometry srs  - header-only; Boost 1.91.0 headers (system /usr/include; BOOST_VERSION must be
#                         109100, else set BOOST_INCLUDE=<dir containing boost/> for an unpacked
#                         boost_1_91_0 release).  Boost.JSON (same release, header-only src.hpp) is used
#                         for the JSON-lines protocol in all three harnesses.
#   PROJ C API          - system libproj 9.8.1 (pkg-config proj); skipped if not installed.
#   GDAL OGRCT          - system libgdal 3.13.2 (pkg-config gdal) + libproj for pipeline unit queries;
#                         skipped if not installed.
# Pinned versions are checked below; a mismatch is a hard error (edit impls.json names if you re-pin).
set -e
H=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$H/bin"
CXX=${CXX:-g++}
BI=${BOOST_INCLUDE:-/usr/include}
CXXFLAGS="-std=c++17 -O2 -I$BI"
bv=$(printf '#include <boost/version.hpp>\nBOOST_VERSION\n' | $CXX -I"$BI" -E -P -x c++ - | tail -1)
[ "$bv" = "109100" ] || { echo "need Boost 1.91.0 headers (found BOOST_VERSION=$bv)"; exit 1; }
nice -n 19 $CXX $CXXFLAGS -o "$H/bin/gc-boost" "$H/src/boost_harness.cpp"
if pkg-config --exists proj; then
  pv=$(pkg-config --modversion proj); [ "$pv" = "9.8.1" ] || { echo "need PROJ 9.8.1 (found $pv)"; exit 1; }
  nice -n 19 $CXX $CXXFLAGS $(pkg-config --cflags proj) -o "$H/bin/gc-proj" "$H/src/proj_harness.cpp" $(pkg-config --libs proj)
else echo "PROJ not installed: skipping gc-proj"; fi
if pkg-config --exists gdal proj; then
  gv=$(pkg-config --modversion gdal); [ "$gv" = "3.13.2" ] || { echo "need GDAL 3.13.2 (found $gv)"; exit 1; }
  nice -n 19 $CXX $CXXFLAGS $(pkg-config --cflags gdal proj) -o "$H/bin/gc-gdal" "$H/src/gdal_harness.cpp" $(pkg-config --libs gdal proj)
else echo "GDAL not installed: skipping gc-gdal"; fi
for b in boost proj gdal; do
  [ -x "$H/bin/gc-$b" ] && echo '{"op":"info"}' | "$H/bin/gc-$b"
done
