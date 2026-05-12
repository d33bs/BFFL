"""Project-level change detection for reindex decisions."""

from __future__ import annotations

import fnmatch
import hashlib
import json
import os
from pathlib import Path

import typer

from .config import AppConfig, load_config

app = typer.Typer(add_completion=False)


def _state_path(config: AppConfig) -> Path:
    return Path(config.paths.manifests_dir) / f"{config.project.name}.state.json"


def _is_match(path: Path, config: AppConfig) -> bool:
    as_posix = path.as_posix()
    if any(excluded in as_posix for excluded in config.indexing.exclude_patterns):
        return False
    return any(
        fnmatch.fnmatch(path.name.lower(), pattern.lower())
        for pattern in config.indexing.include_patterns
    )


def _iter_candidate_paths(config: AppConfig) -> list[Path]:
    candidates: list[Path] = []
    max_files_env = os.getenv("BFLB_MAX_INDEX_FILES", "").strip()
    max_files = int(max_files_env) if max_files_env.isdigit() and int(max_files_env) > 0 else None
    fast_cap_stop = os.getenv("BFLB_FAST_CAP_STOP", "0") == "1"
    for root in config.paths.image_roots:
        root_path = Path(root)
        if not root_path.exists():
            continue
        for child in root_path.rglob("*"):
            if child.is_file() and _is_match(child, config):
                candidates.append(child)
            if child.is_dir() and (
                child.name.endswith(".zarr") or child.name.endswith(".ome.zarr")
            ):
                candidates.append(child)
            if fast_cap_stop and max_files is not None and len(candidates) >= max_files:
                return sorted(set(candidates))
    unique_sorted = sorted(set(candidates))
    if max_files is not None:
        return unique_sorted[:max_files]
    return unique_sorted


def compute_signature(config: AppConfig) -> dict[str, int | str]:
    hasher = hashlib.blake2b(digest_size=16)
    count = 0
    total_size = 0
    max_mtime_ns = 0

    for path in _iter_candidate_paths(config):
        stat = path.stat()
        count += 1
        total_size += int(stat.st_size)
        max_mtime_ns = max(max_mtime_ns, int(stat.st_mtime_ns))
        hasher.update(path.as_posix().encode("utf-8"))
        hasher.update(str(int(stat.st_size)).encode("utf-8"))
        hasher.update(str(int(stat.st_mtime_ns)).encode("utf-8"))

    return {
        "project": config.project.name,
        "file_count": count,
        "total_size_bytes": total_size,
        "max_mtime_ns": max_mtime_ns,
        "content_fingerprint": hasher.hexdigest(),
    }


def write_state(config: AppConfig) -> Path:
    state = compute_signature(config)
    path = _state_path(config)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2) + "\n")
    return path


def needs_reindex(config: AppConfig) -> bool:
    manifest = Path(config.paths.manifests_dir) / f"{config.project.name}.parquet"
    state_file = _state_path(config)
    if not manifest.exists() or manifest.stat().st_size == 0:
        return True
    if not state_file.exists() or state_file.stat().st_size == 0:
        return True

    recorded = json.loads(state_file.read_text())
    current = compute_signature(config)
    return recorded != current


@app.command()
def check(config: str = "config/local.yaml") -> None:
    """Exit 0 if no reindex is needed; exit 1 if data changed."""
    app_config = load_config(config)
    raise typer.Exit(code=1 if needs_reindex(app_config) else 0)


if __name__ == "__main__":
    app()
