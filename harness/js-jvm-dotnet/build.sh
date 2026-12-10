#!/bin/sh
# Build the JS / JVM / .NET harnesses (all versions pinned). Run from anywhere; nice 19, 1 core.
#   proj4js 2.23.0 (npm, lockfile)              -> js/node_modules        (system node, recorded by info)
#   Temurin JDK 21.0.13.1+2 + Maven 3.9.16      -> vendor/ (sha-checked)
#   Proj4J 1.5.0, GeoTools 35.2, gson 2.13.2    -> vendor/lib (Maven, repo-local vendor/m2)
#   ProjNet 2.1.0 (NuGet, net10.0)              -> build/dotnet (NUGET_PACKAGES=vendor/nuget)
#   WKT1 tables for ProjNet                     -> defs/*.json via `projinfo` (PROJ 9.8.1 on this box)
# Footprint ~450 MB (JDK ~330 MB). build/ and vendor/ are regenerable.
set -e
H=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$H/../.." && pwd)
V="$H/vendor"; mkdir -p "$V" "$H/build"
N="nice -n 19"
JDK="$V/jdk-21.0.13.1+2"; MVN="$V/apache-maven-3.9.16"
df -h /home | tail -1

if [ ! -x "$JDK/bin/java" ]; then
  $N curl -sSL -o "$V/jdk.tar.gz" "https://github.com/adoptium/temurin21-binaries/releases/download/jdk-21.0.13.1%2B2/OpenJDK21U-jdk_x64_linux_hotspot_21.0.13.1_2.tar.gz"
  echo "bb8a93f9ae6e7a693b2b721e85dbeff26ae1a77447985a8d7afcdd9c7cf6222e  $V/jdk.tar.gz" | sha256sum -c -
  (cd "$V" && $N tar xzf jdk.tar.gz && rm jdk.tar.gz)
fi
if [ ! -x "$MVN/bin/mvn" ]; then
  $N curl -sSL -o "$V/mvn.tar.gz" "https://repo1.maven.org/maven2/org/apache/maven/apache-maven/3.9.16/apache-maven-3.9.16-bin.tar.gz"
  echo "831a8591fe20c8243b1dbe7d71e3244f31d1665b0804b2e825e38cbbe5ce0cafb8338851f90780735568773e0a6cd07bbec107cda0b896b008b861075358b6f6  $V/mvn.tar.gz" | sha512sum -c -
  (cd "$V" && $N tar xzf mvn.tar.gz && rm mvn.tar.gz)
fi

# JVM: dependencies + compile
export JAVA_HOME="$JDK"
rm -rf "$V/lib"
(cd "$H/java" && $N "$MVN/bin/mvn" -q -B -T1 -Dmaven.repo.local="$V/m2" dependency:copy-dependencies -DoutputDirectory="$V/lib")
rm -rf "$H/build/classes"; mkdir -p "$H/build/classes"
$N "$JDK/bin/javac" -J-XX:ActiveProcessorCount=1 -nowarn -d "$H/build/classes" -cp "$V/lib/*" "$H"/java/src/*.java

# JS
(cd "$H/js" && $N npm ci --no-audit --no-fund --cache "$V/npm-cache")

# .NET
export NUGET_PACKAGES="$V/nuget" DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 DOTNET_PROCESSOR_COUNT=1
(cd "$H/dotnet" && $N dotnet build -c Release -m:1 -p:UseSharedCompilation=false -o "$H/build/dotnet")

# WKT1 definitions for ProjNet (regenerate whenever cases/ change)
(cd "$ROOT" && $N python3 -I "$H/defs/gen_defs.py")
