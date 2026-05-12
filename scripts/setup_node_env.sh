#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

required_node_major="$(cat .nvmrc | tr -d '[:space:]')"

if ! command -v nvm >/dev/null 2>&1; then
  if [ -s "$HOME/.nvm/nvm.sh" ]; then
    # shellcheck disable=SC1090
    source "$HOME/.nvm/nvm.sh"
  fi
fi

if ! command -v nvm >/dev/null 2>&1; then
  cat <<MSG
nvm is required for frontend setup.
Install nvm, then run:
  nvm install ${required_node_major}
  nvm use ${required_node_major}
  poe run-all
MSG
  exit 1
fi

nvm install "${required_node_major}" >/dev/null
nvm use "${required_node_major}" >/dev/null

# Ensure this shell resolves binaries from the nvm-selected version.
if [[ -n "${NVM_BIN:-}" ]]; then
  export PATH="${NVM_BIN}:${PATH}"
  hash -r
fi

node_major="$(node -v | sed -E 's/^v([0-9]+).*/\1/')"
npm_major="$(npm -v | sed -E 's/^([0-9]+).*/\1/')"

if [[ "$node_major" != "$required_node_major" ]]; then
  echo "Expected Node ${required_node_major}.x but found $(node -v)."
  exit 1
fi

if [[ "$npm_major" != "10" ]]; then
  echo "Expected npm 10.x but found $(npm -v)."
  echo "Run: npm i -g npm@10"
  exit 1
fi

echo "Node env ready: node $(node -v), npm $(npm -v)"
