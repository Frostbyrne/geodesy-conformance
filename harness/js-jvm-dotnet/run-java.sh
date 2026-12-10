#!/bin/sh
# Launch the JVM harness with the vendored Temurin 21 (1 core: -XX:ActiveProcessorCount=1).
H=$(cd "$(dirname "$0")" && pwd)
exec "$H/vendor/jdk-21.0.13.1+2/bin/java" -XX:ActiveProcessorCount=1 -XX:+UseSerialGC -Xmx512m -Xshare:auto \
  -Djava.awt.headless=true -cp "$H/build/classes:$H/vendor/lib/*" Harness "$@"
