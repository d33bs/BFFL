"""Tests for manifest indexing and project metadata templates."""

from __future__ import annotations

import json

import pandas as pd

from biofile_local_browser.config import load_config
from biofile_local_browser.index import build_manifest, write_manifest
from biofile_local_browser.projects import initialize_project_metadata


def test_build_manifest_and_write(project_layout: dict[str, str]) -> None:
    config = load_config(str(project_layout["config"]))
    manifest = build_manifest(config)

    assert len(manifest) == 2
    assert set(manifest["format"]) == {"ome-tiff", "zarr"}
    assert all(manifest["project"] == "test-project")

    parquet_path, csv_path = write_manifest(manifest, config)
    assert parquet_path.exists()
    assert csv_path.exists()

    loaded = pd.read_parquet(parquet_path)
    assert len(loaded) == 2


def test_initialize_project_metadata(project_layout: dict[str, str]) -> None:
    metadata_path = initialize_project_metadata(str(project_layout["config"]))
    assert metadata_path.exists()

    payload = json.loads(metadata_path.read_text())
    assert payload["project_name"] == "test-project"
    assert payload["metadata_fields"][0]["name"] == "project_name"
