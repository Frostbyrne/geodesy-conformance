#!/bin/sh
# Launch the proj4js harness with node (UV_THREADPOOL_SIZE=1).
H=$(cd "$(dirname "$0")" && pwd)
UV_THREADPOOL_SIZE=1 exec node "$H/js/harness.js"
