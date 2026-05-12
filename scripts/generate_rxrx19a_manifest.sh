#!/usr/bin/env bash
set -euo pipefail

ROOT="/Users/buntend/mnt/bandicoot/RxRx19a/images"
OUT_CSV="data/manifests/RxRx19a_paths.csv"
OUT_PARQUET="data/manifests/RxRx19a.parquet"
HOST="127.0.0.1"
FILE_PORT="9000"
THUMB_PORT="9001"
PROJECT="RxRx19a"

mkdir -p data/manifests

# Uses Python for robust CSV escaping and metadata extraction.
uv run python - <<'PY'
from __future__ import annotations

import csv
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

root = Path('/Users/buntend/mnt/bandicoot/RxRx19a/images')
out_csv = Path('data/manifests/RxRx19a_paths.csv')
out_parquet = Path('data/manifests/RxRx19a.parquet')
project = 'RxRx19a'
host = '127.0.0.1'
file_port = 9000
thumb_port = 9001

patterns = {'.png', '.jpg', '.jpeg', '.tif', '.tiff'}
rows: list[dict[str, str | int]] = []

idx = 1
for p in root.rglob('*'):
    if not p.is_file():
        continue
    suffix = p.suffix.lower()
    if suffix not in patterns:
        continue
    stat = p.stat()
    file_id = f'{project}-{idx:06d}'
    path_str = p.as_posix()
    rows.append(
        {
        "id": file_id,
        "project": project,
        "path": path_str,
        "uri": f"http://{host}:{file_port}/{path_str}",
        "filename": p.name,
        "extension": suffix,
        "format": suffix.lstrip('.'),
        "size_bytes": int(stat.st_size),
        "modified_time": datetime.fromtimestamp(stat.st_mtime, tz=UTC).isoformat(),
        "thumbnail_uri": f"http://{host}:{thumb_port}/{project}/{file_id}.png",
        }
    )
    idx += 1

fieldnames = [
    "id",
    "project",
    "path",
    "uri",
    "filename",
    "extension",
    "format",
    "size_bytes",
    "modified_time",
    "thumbnail_uri",
]

with out_csv.open('w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)

pd.DataFrame(rows, columns=fieldnames).to_parquet(out_parquet, index=False)

print(f"Wrote {out_csv}")
print(f"Wrote {out_parquet}")
PY
