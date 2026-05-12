"""Tests for reindex diff detection."""

from __future__ import annotations

import time

from biofile_local_browser.config import load_config
from biofile_local_browser.diffing import needs_reindex, write_state
from biofile_local_browser.index import build_manifest, write_manifest


def test_needs_reindex_detection(project_layout: dict[str, str]) -> None:
    config = load_config(str(project_layout["config"]))

    assert needs_reindex(config)

    manifest = build_manifest(config)
    write_manifest(manifest, config)
    write_state(config)

    assert not needs_reindex(config)

    changed = project_layout["image_root"] / "plate1" / "A01" / "img001.ome.tiff"
    changed.write_bytes(b"changed-data")
    time.sleep(0.01)

    assert needs_reindex(config)
