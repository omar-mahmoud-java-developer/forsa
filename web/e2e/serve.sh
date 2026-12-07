#!/usr/bin/env bash
# Start Forsa on an empty temporary folder for the E2E tests. FORSA_BIN can point to a venv's forsa.
set -euo pipefail
dir=$(mktemp -d)
export FORSA_HOME="$dir" FORSA_NO_BANNER=1
exec "${FORSA_BIN:-forsa}" serve --port 8799
