"""Configuration loader for local browser workflows."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field


class ProjectConfig(BaseModel):
    name: str = "default-project"


class PathsConfig(BaseModel):
    image_roots: list[str] = Field(default_factory=lambda: ["data/images"])
    manifests_dir: str = "data/manifests"
    thumbnails_dir: str = "data/thumbnails"
    projects_dir: str = "data/projects"


class ServerConfig(BaseModel):
    api_host: str = "127.0.0.1"
    api_port: int = 9081
    file_port: int = 9000
    thumbnail_port: int = 9001
    api_prefix: str = "/file-explorer-service"


class IndexingConfig(BaseModel):
    include_patterns: list[str] = Field(
        default_factory=lambda: [
            "*.tif",
            "*.tiff",
            "*.ome.tif",
            "*.ome.tiff",
            "*.png",
            "*.jpg",
            "*.jpeg",
            "*.zarr",
            "*.ome.zarr",
        ]
    )
    exclude_patterns: list[str] = Field(default_factory=lambda: [".git", "__pycache__"])


class AppConfig(BaseModel):
    project: ProjectConfig = Field(default_factory=ProjectConfig)
    paths: PathsConfig = Field(default_factory=PathsConfig)
    server: ServerConfig = Field(default_factory=ServerConfig)
    indexing: IndexingConfig = Field(default_factory=IndexingConfig)


def load_config(config_path: str) -> AppConfig:
    data = yaml.safe_load(Path(config_path).read_text())
    return AppConfig.model_validate(data)
