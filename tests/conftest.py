"""Test fixtures for biofile-local-browser."""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture
def project_layout(tmp_path: Path) -> dict[str, Path]:
    image_root = tmp_path / "images"
    manifest_root = tmp_path / "manifests"
    thumb_root = tmp_path / "thumbnails"
    projects_root = tmp_path / "projects"

    (image_root / "plate1" / "A01").mkdir(parents=True)
    (image_root / "plate1" / "A01" / "img001.ome.tiff").write_bytes(b"fake-image-data")
    (image_root / "plate1" / "A01" / "img002.zarr").mkdir(parents=True)

    config_path = tmp_path / "local.yaml"
    config_path.write_text(
        "\n".join(
            [
                "project:",
                "  name: test-project",
                "paths:",
                f"  image_roots:\n    - {image_root.as_posix()}",
                f"  manifests_dir: {manifest_root.as_posix()}",
                f"  thumbnails_dir: {thumb_root.as_posix()}",
                f"  projects_dir: {projects_root.as_posix()}",
                "server:",
                "  api_host: 127.0.0.1",
                "  api_port: 9081",
                "  file_port: 9000",
                "  thumbnail_port: 9001",
                "  api_prefix: /file-explorer-service",
                "indexing:",
                "  include_patterns:",
                "    - '*.ome.tiff'",
                "    - '*.zarr'",
                "  exclude_patterns:",
                "    - '.git'",
            ]
        )
    )

    return {
        "config": config_path,
        "image_root": image_root,
        "manifest_root": manifest_root,
        "thumb_root": thumb_root,
        "projects_root": projects_root,
    }
