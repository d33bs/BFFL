"""Project metadata template and management utilities."""

from __future__ import annotations

import json
from pathlib import Path

from .config import load_config

TEMPLATE = {
    "project_name": "",
    "description": "",
    "owner": "",
    "tags": [],
    "metadata_fields": [
        {"name": "project_name", "type": "string", "required": True},
    ],
}


def initialize_project_metadata(config_path: str) -> Path:
    config = load_config(config_path)
    project_path = Path(config.paths.projects_dir)
    project_path.mkdir(parents=True, exist_ok=True)
    metadata_path = project_path / f"{config.project.name}.json"

    if metadata_path.exists():
        return metadata_path

    payload = dict(TEMPLATE)
    payload["project_name"] = config.project.name
    metadata_path.write_text(json.dumps(payload, indent=2) + "\n")
    return metadata_path
