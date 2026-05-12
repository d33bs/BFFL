"""Generate lightweight thumbnails for indexed files."""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd
import typer
from PIL import Image, ImageDraw

from .config import load_config

logger = logging.getLogger(__name__)
app = typer.Typer(add_completion=False)


def _write_placeholder(output_path: Path, label: str) -> None:
    img = Image.new("RGB", (256, 256), color=(35, 40, 48))
    drawer = ImageDraw.Draw(img)
    drawer.text((10, 120), label[:28], fill=(220, 220, 220))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, format="PNG")


def _thumbnail_for_file(src_path: Path, output_path: Path) -> None:
    try:
        with Image.open(src_path) as img:
            img.thumbnail((256, 256))
            output_path.parent.mkdir(parents=True, exist_ok=True)
            img.convert("RGB").save(output_path, format="PNG")
    except Exception:
        _write_placeholder(output_path, src_path.suffix or "unsupported")


def _resolve_source_path(raw_path: str, image_roots: list[str]) -> Path | None:
    path = Path(raw_path)
    if path.is_absolute() and path.exists():
        return path
    for root in image_roots:
        candidate = Path(root) / path
        if candidate.exists():
            return candidate
    return None


@app.command()
def run(config: str = "config/local.yaml") -> None:
    """Generate thumbnails from a project manifest."""
    app_config = load_config(config)
    manifest_path = Path(app_config.paths.manifests_dir) / f"{app_config.project.name}.parquet"
    if not manifest_path.exists():
        logger.warning("manifest not found: %s", manifest_path)
        return

    output_root = Path(app_config.paths.thumbnails_dir) / app_config.project.name
    manifest = pd.read_parquet(manifest_path)
    logger.info("thumbnail generation start: rows=%s", len(manifest))

    for row in manifest.to_dict(orient="records"):
        file_id = row["id"]
        src = _resolve_source_path(str(row["path"]), app_config.paths.image_roots)
        dst = output_root / f"{file_id}.png"
        if src and src.is_file():
            _thumbnail_for_file(src, dst)
        else:
            _write_placeholder(dst, row.get("format", "unsupported"))

    logger.info("thumbnail generation complete: output=%s", output_root)


if __name__ == "__main__":
    app()
