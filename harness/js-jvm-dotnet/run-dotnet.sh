#!/bin/sh
# Launch the ProjNet harness (framework-dependent build in build/dotnet). 1 core via DOTNET_PROCESSOR_COUNT.
H=$(cd "$(dirname "$0")" && pwd)
DOTNET_PROCESSOR_COUNT=1 DOTNET_gcServer=0 DOTNET_CLI_TELEMETRY_OPTOUT=1 exec dotnet "$H/build/dotnet/ProjNetHarness.dll" "$H/defs" "$@"
