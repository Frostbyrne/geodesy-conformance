#!/bin/sh
# Builds the pyproj self-test harness venv (pinned).  Uses the project venv at ../../.venv
set -e
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
[ -x "$ROOT/.venv/bin/python" ] || nice -n 19 python3 -m venv "$ROOT/.venv"
nice -n 19 "$ROOT/.venv/bin/pip" install -q "pyproj==3.8.0" "geographiclib==2.1"
"$ROOT/.venv/bin/python" -c "import pyproj; print(pyproj.__version__, pyproj.proj_version_str)"
