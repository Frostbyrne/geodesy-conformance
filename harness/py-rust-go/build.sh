#!/bin/sh
# Builds the py-rust-go harnesses (pinned versions; nice 19, one core).  Outputs go to ./bin and ./.venv.
#   Rust  proj4rs 0.3.1 (+crs-definitions 0.6)             -> bin/gc-proj4rs           (Cargo.lock pinned)
#   Rust  proj 0.31.0 / proj-sys 0.27.0 -> system PROJ      -> bin/gc-georust-proj      (needs libproj >= 9.6.2 via pkg-config; box has 9.8.1)
#   Go    github.com/wroge/wgs84 v1.1.7, github.com/go-spatial/proj v0.3.0 -> bin/gc-go (go.mod/go.sum pinned)
#   Python PyGeodesy 26.12.6 (pure Python)                  -> .venv
# The cargo target dir is deleted afterwards (regenerable, ~130 MB).
set -e
H=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$H/bin"
export CARGO_TARGET_DIR="$H/target"
for c in rust-proj4rs rust-proj; do
  (cd "$H/$c" && nice -n 19 cargo build --release --locked -j1)
done
cp "$CARGO_TARGET_DIR/release/gc-proj4rs" "$CARGO_TARGET_DIR/release/gc-georust-proj" "$H/bin/"
rm -rf "$CARGO_TARGET_DIR"
(cd "$H/go" && GOTOOLCHAIN=local GOFLAGS=-mod=readonly GOMAXPROCS=1 nice -n 19 go build -p 1 -trimpath -o "$H/bin/gc-go" .)
[ -x "$H/.venv/bin/python" ] || nice -n 19 python3 -m venv "$H/.venv"
nice -n 19 "$H/.venv/bin/pip" install -q "pygeodesy==26.12.6"
cd "$H/../.." && for cmd in "harness/py-rust-go/bin/gc-proj4rs" "harness/py-rust-go/bin/gc-georust-proj" \
    "harness/py-rust-go/bin/gc-go --lib wroge" "harness/py-rust-go/bin/gc-go --lib gospatial" \
    "harness/py-rust-go/.venv/bin/python -I harness/py-rust-go/python/pygeodesy_harness.py"; do
  echo '{"op":"info"}' | $cmd 2>/dev/null
done
