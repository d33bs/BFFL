#!/usr/bin/env bash
set -euo pipefail

mkdir -p external

if [ ! -d "external/biofile-finder/.git" ]; then
  git clone https://github.com/AllenInstitute/biofile-finder.git external/biofile-finder
else
  git -C external/biofile-finder pull
fi
