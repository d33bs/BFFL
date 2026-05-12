#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

CONFIG_GLOB="${BFLB_CONFIG_GLOB:-config/*.yaml}"
REINDEX="${BFLB_REINDEX:-0}"

collect_configs() {
  if [[ -n "${BFLB_CONFIG:-}" ]]; then
    printf '%s\n' "$BFLB_CONFIG"
    return
  fi

  local found=0
  for cfg in $CONFIG_GLOB; do
    [[ -f "$cfg" ]] || continue
    case "$(basename "$cfg")" in
      *template*|projects_template.yaml)
        continue
        ;;
    esac
    printf '%s\n' "$cfg"
    found=1
  done

  if [[ $found -eq 0 ]]; then
    echo "config/local.yaml"
  fi
}

manifest_path_for_config() {
  local cfg="$1"
  CONFIG_PATH="$cfg" uv run python - <<'PY'
import os
from pathlib import Path

from biofile_local_browser.config import load_config

cfg = load_config(os.environ["CONFIG_PATH"])
print(Path(cfg.paths.manifests_dir) / f"{cfg.project.name}.parquet")
PY
}

needs_reindex_for_config() {
  local cfg="$1"
  if [[ "$REINDEX" == "1" ]]; then
    return 0
  fi
  uv run python -m biofile_local_browser.diffing check --config "$cfg" >/dev/null 2>&1
  local rc=$?
  if [[ $rc -eq 0 ]]; then
    return 1
  fi
  return 0
}

while IFS= read -r cfg; do
  if [[ ! -f "$cfg" ]]; then
    echo "Skipping missing config: $cfg"
    continue
  fi

  manifest_path="$(manifest_path_for_config "$cfg")"
  if needs_reindex_for_config "$cfg"; then
    echo "Indexing data for config: $cfg"
    uv run bflb init-project --config "$cfg"
    uv run bflb index --config "$cfg"
  else
    echo "Manifest already present: $manifest_path"
  fi

done < <(collect_configs)
