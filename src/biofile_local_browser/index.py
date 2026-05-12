"""Index local image roots into project-specific manifests."""

from __future__ import annotations

import fnmatch
import logging
import os
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic

import pandas as pd
import typer

from .config import AppConfig, load_config
from .diffing import write_state

logger = logging.getLogger(__name__)
app = typer.Typer(add_completion=False)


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
    scanned_entries = 0
    start = monotonic()
    last_log = start
    for root in config.paths.image_roots:
        root_path = Path(root)
        if not root_path.exists():
            logger.warning("image root does not exist: %s", root)
            continue
        for child in root_path.rglob("*"):
            scanned_entries += 1
            if child.is_file() and _is_match(child, config):
                candidates.append(child)
            if child.is_dir() and (
                child.name.endswith(".zarr") or child.name.endswith(".ome.zarr")
            ):
                candidates.append(child)
            if fast_cap_stop and max_files is not None and len(candidates) >= max_files:
                logger.info("index file cap reached: max_candidates=%s", max_files)
                logger.info(
                    (
                        "index scan complete: scanned_entries=%s "
                        "matched_candidates=%s elapsed_seconds=%s"
                    ),
                    scanned_entries,
                    len(candidates),
                    int(monotonic() - start),
                )
                return sorted(set(candidates))
            now = monotonic()
            if now - last_log >= 15:
                logger.info(
                    "index progress: scanned_entries=%s matched_candidates=%s elapsed_seconds=%s",
                    scanned_entries,
                    len(candidates),
                    int(now - start),
                )
                last_log = now
    logger.info(
        "index scan complete: scanned_entries=%s matched_candidates=%s elapsed_seconds=%s",
        scanned_entries,
        len(candidates),
        int(monotonic() - start),
    )
    unique_sorted = sorted(set(candidates))
    if max_files is not None:
        unique_sorted = unique_sorted[:max_files]
        logger.info("index deterministic file cap applied: max_candidates=%s", max_files)
    return unique_sorted


def _infer_format(path: Path) -> str:
    name = path.name.lower()
    if name.endswith(".ome.tif") or name.endswith(".ome.tiff"):
        return "ome-tiff"
    if name.endswith(".tif") or name.endswith(".tiff"):
        return "tiff"
    if name.endswith(".ome.zarr"):
        return "ome-zarr"
    if name.endswith(".zarr"):
        return "zarr"
    if name.endswith(".png"):
        return "png"
    if name.endswith(".jpg") or name.endswith(".jpeg"):
        return "jpeg"
    return "unknown"


def _record_for_path(path: Path, idx: int, config: AppConfig) -> dict[str, str | int]:
    stat = path.stat()
    file_id = f"{config.project.name}-{idx:06d}"
    path_value = path.as_posix()
    for root in config.paths.image_roots:
        root_path = Path(root)
        try:
            path_value = path.relative_to(root_path).as_posix()
            break
        except ValueError:
            continue
    return {
        "id": file_id,
        "project": config.project.name,
        "path": path_value,
        "uri": (
            f"http://{config.server.api_host}:{config.server.api_port}"
            f"/file-explorer-service/content/{file_id}"
        ),
        "filename": path.name,
        "extension": path.suffix.lower(),
        "format": _infer_format(path),
        "size_bytes": int(stat.st_size),
        "modified_time": datetime.fromtimestamp(stat.st_mtime, tz=UTC).isoformat(),
        # Default to source URI so thumbnail generation is optional.
        "thumbnail_uri": (
            f"http://{config.server.api_host}:{config.server.api_port}"
            f"/file-explorer-service/content/{file_id}"
        ),
    }


def build_manifest(config: AppConfig) -> pd.DataFrame:
    rows = [
        _record_for_path(path, idx, config)
        for idx, path in enumerate(_iter_candidate_paths(config), start=1)
    ]
    manifest = pd.DataFrame(rows)
    if manifest.empty:
        manifest = pd.DataFrame(
            columns=[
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
        )
    return manifest


def write_manifest(manifest: pd.DataFrame, config: AppConfig) -> tuple[Path, Path]:
    out_dir = Path(config.paths.manifests_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    parquet_path = out_dir / f"{config.project.name}.parquet"
    csv_path = out_dir / f"{config.project.name}.csv"
    manifest.to_parquet(parquet_path, index=False)
    manifest.to_csv(csv_path, index=False)
    return parquet_path, csv_path


@app.command()
def run(config: str = "config/local.yaml") -> None:
    """Generate a manifest for one configured project."""
    app_config = load_config(config)
    logger.info("index start: project=%s", app_config.project.name)
    manifest = build_manifest(app_config)
    parquet_path, csv_path = write_manifest(manifest, app_config)
    state_path = write_state(app_config)
    logger.info("index complete: rows=%s parquet=%s csv=%s", len(manifest), parquet_path, csv_path)
    logger.info("index state written: %s", state_path)


if __name__ == "__main__":
    app()
