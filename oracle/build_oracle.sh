#!/bin/sh
# Rebuild all reference inputs from pinned sources, then regenerate cases/*.jsonl.
#   PROJ gie files : OSGeo/PROJ tag 9.8.1 = commit f08fa86c478c4bbbf003b1ec751dd84aa6eca486 (sparse: test/gie, src/apps)
#   GeographicLib  : C++ v2.5 = commit b0719910da478da8e8885f52a580ac3a754a4b65 (static lib, 1 core)
#   Python         : pyproj==3.8.0 (bundles PROJ 9.8.1), geographiclib==2.1
# G7-2 values are hand-transcribed in oracle/g72_cases.py (the PDF is never stored in the repo).
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"
N="nice -n 19"
[ -x .venv/bin/python ] || $N python3 -m venv .venv
$N .venv/bin/pip install -q "pyproj==3.8.0" "geographiclib==2.1"
mkdir -p third_party
if [ ! -d third_party/PROJ-gie ]; then
  $N git clone -q --depth 1 --branch 9.8.1 --filter=blob:none --sparse https://github.com/OSGeo/PROJ.git third_party/PROJ-gie
  git -C third_party/PROJ-gie sparse-checkout set test/gie src/apps
fi
test "$(git -C third_party/PROJ-gie rev-parse HEAD)" = f08fa86c478c4bbbf003b1ec751dd84aa6eca486
if [ ! -f third_party/geographiclib-cpp/build/src/libGeographicLib.a ]; then
  [ -d third_party/geographiclib-cpp ] || $N git clone -q --depth 1 --branch v2.5 https://github.com/geographiclib/geographiclib.git third_party/geographiclib-cpp
  mkdir -p third_party/geographiclib-cpp/build && cd third_party/geographiclib-cpp/build
  $N cmake .. -DCMAKE_BUILD_TYPE=Release -DBUILD_DOCUMENTATION=OFF -DBUILD_SHARED_LIBS=OFF >/dev/null
  $N make -j1 GeographicLib >/dev/null; cd "$ROOT"
fi
test "$(git -C third_party/geographiclib-cpp rev-parse HEAD)" = b0719910da478da8e8885f52a580ac3a754a4b65
G=third_party/geographiclib-cpp
$N g++ -O2 -std=c++17 -I$G/include -I$G/build/include oracle/glref.cpp $G/build/src/libGeographicLib.a -o oracle/glref
$N .venv/bin/python oracle/g72_cases.py > cases/g72.jsonl
$N .venv/bin/python oracle/gie_parse.py third_party/PROJ-gie > cases/gie.jsonl
$N .venv/bin/python oracle/geographiclib_cases.py > cases/geographiclib.jsonl
wc -l cases/*.jsonl
