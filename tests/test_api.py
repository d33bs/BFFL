"""Tests for file-explorer-service-compatible API endpoints."""

from __future__ import annotations

import os

from fastapi.testclient import TestClient

from biofile_local_browser.api import app
from biofile_local_browser.config import load_config
from biofile_local_browser.index import build_manifest, write_manifest


def test_health_and_files_endpoint(project_layout: dict[str, str]) -> None:
    config_path = str(project_layout["config"])
    config = load_config(config_path)
    manifest = build_manifest(config)
    write_manifest(manifest, config)
    original_cfg = os.environ.get("BFLB_CONFIG")
    os.environ["BFLB_CONFIG"] = config_path
    try:
        client = TestClient(app)

        health = client.get("/file-explorer-service/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        files = client.get("/file-explorer-service/files")
        assert files.status_code == 200
        payload = files.json()
        assert payload["total"] == 2

        file_id = payload["items"][0]["id"]
        one = client.get(f"/file-explorer-service/files/{file_id}")
        assert one.status_code == 200
        assert one.json()["metadata"]["project"] == "test-project"

        content = client.get(
            f"/file-explorer-service/content/{file_id}",
        )
        assert content.status_code == 200
    finally:
        if original_cfg is None:
            os.environ.pop("BFLB_CONFIG", None)
        else:
            os.environ["BFLB_CONFIG"] = original_cfg


def test_api_key_enforcement(project_layout: dict[str, str]) -> None:
    config_path = str(project_layout["config"])
    config = load_config(config_path)
    manifest = build_manifest(config)
    write_manifest(manifest, config)

    original = os.environ.get("BFLB_API_KEY")
    original_cfg = os.environ.get("BFLB_CONFIG")
    os.environ["BFLB_API_KEY"] = "secret"
    os.environ["BFLB_CONFIG"] = config_path
    try:
        client = TestClient(app)
        denied = client.get("/file-explorer-service/health")
        assert denied.status_code == 401
        allowed = client.get("/file-explorer-service/health", headers={"x-api-key": "secret"})
        assert allowed.status_code == 200
    finally:
        if original is None:
            os.environ.pop("BFLB_API_KEY", None)
        else:
            os.environ["BFLB_API_KEY"] = original
        if original_cfg is None:
            os.environ.pop("BFLB_CONFIG", None)
        else:
            os.environ["BFLB_CONFIG"] = original_cfg
