"""Data models for manifest rows and API responses."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ManifestRecord(BaseModel):
    id: str
    project: str
    path: str
    uri: str
    filename: str
    extension: str
    format: str
    size_bytes: int
    modified_time: str
    thumbnail_uri: str


class FileItem(BaseModel):
    id: str
    name: str
    path: str
    uri: str
    thumbnail_uri: str
    metadata: dict[str, str | int | float | None] = Field(default_factory=dict)


class FileListResponse(BaseModel):
    items: list[FileItem]
    total: int
