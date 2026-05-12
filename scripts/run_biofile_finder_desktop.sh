#!/usr/bin/env bash
set -euo pipefail

cd external/biofile-finder
npm --prefix packages/desktop run start
