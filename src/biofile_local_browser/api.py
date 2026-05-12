"""FastAPI endpoints that expose manifest-backed file browsing."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from urllib.parse import unquote

import pandas as pd
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import AppConfig, load_config
from .models import FileItem, FileListResponse

logger = logging.getLogger(__name__)
app = FastAPI(title="biofile-local-browser API")
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount(
    "/file-explorer-service/thumbnails",
    StaticFiles(directory="data/thumbnails"),
    name="thumbnails",
)


def _ok(data: object, offset: int = 0) -> dict[str, object]:
    return {"data": data, "offset": offset, "responseType": "SUCCESS"}


def _load_all_manifests(config: AppConfig) -> pd.DataFrame:
    manifests_dir = Path(config.paths.manifests_dir)
    if not manifests_dir.exists():
        return pd.DataFrame()

    frames = []
    for path in sorted(manifests_dir.glob("*.parquet")):
        frame = pd.read_parquet(path)
        if "project" not in frame.columns:
            frame["project"] = path.stem
        frames.append(frame)

    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def _to_file_item(row: dict[str, object]) -> FileItem:
    metadata = {
        "project": row.get("project"),
        "format": row.get("format"),
        "extension": row.get("extension"),
        "size_bytes": row.get("size_bytes"),
        "modified_time": row.get("modified_time"),
    }
    return FileItem(
        id=str(row["id"]),
        name=str(row["filename"]),
        path=str(row["path"]),
        uri=str(row["uri"]),
        thumbnail_uri=str(row["thumbnail_uri"]),
        metadata=metadata,
    )


def _to_fms_file(row: dict[str, object]) -> dict[str, object]:
    annotations = [
        {"name": "File ID", "values": [str(row["id"])]},
        {"name": "File Name", "values": [str(row["filename"])]},
        {"name": "File Path", "values": [str(row["uri"])]},
        {"name": "File Size", "values": [int(row.get("size_bytes", 0) or 0)]},
        {"name": "Thumbnail", "values": [str(row.get("thumbnail_uri", ""))]},
        {"name": "Uploaded", "values": [str(row.get("modified_time", ""))]},
        {"name": "Project", "values": [str(row.get("project", ""))]},
        {"name": "Format", "values": [str(row.get("format", ""))]},
    ]
    return {
        "file_id": str(row["id"]),
        "file_name": str(row["filename"]),
        "file_path": str(row["uri"]),
        "file_size": int(row.get("size_bytes", 0) or 0),
        "thumbnail": str(row.get("thumbnail_uri", "")),
        "uploaded": str(row.get("modified_time", "")),
        "annotations": annotations,
    }


def _api_key_is_valid(request: Request) -> bool:
    expected = os.getenv("BFLB_API_KEY")
    if not expected:
        return True
    return request.headers.get("x-api-key") == expected


def _runtime_config_path() -> str:
    return os.getenv("BFLB_CONFIG", "config/local.yaml")


def _load_runtime_config() -> AppConfig:
    config_path = Path(_runtime_config_path())
    if config_path.suffix not in {".yaml", ".yml"}:
        raise HTTPException(status_code=400, detail="runtime config must be a YAML file")
    if not config_path.exists():
        raise HTTPException(status_code=500, detail=f"runtime config not found: {config_path}")
    return load_config(str(config_path))


def _resolve_source_path(config: AppConfig, raw_path: str) -> Path | None:
    path = Path(raw_path)
    if path.is_absolute():
        abs_path = path.resolve()
        for root in config.paths.image_roots:
            root_resolved = Path(root).resolve()
            if abs_path.is_relative_to(root_resolved) and abs_path.exists():
                return abs_path
        return None

    for root in config.paths.image_roots:
        candidate = (Path(root) / path).resolve()
        root_resolved = Path(root).resolve()
        if candidate.is_relative_to(root_resolved) and candidate.exists():
            return candidate
    return None


@app.middleware("http")
async def require_api_key(request: Request, call_next):  # type: ignore[no-untyped-def]
    if not _api_key_is_valid(request):
        return JSONResponse(status_code=401, content={"detail": "invalid api key"})
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


def _get_row_by_file_id(config: AppConfig, file_id: str) -> dict[str, object]:
    frame = _load_all_manifests(config)
    if frame.empty:
        raise HTTPException(status_code=404, detail=f"no manifests available for file id {file_id}")
    match = frame[frame["id"] == file_id]
    if match.empty:
        raise HTTPException(status_code=404, detail=f"file id not found: {file_id}")
    return match.iloc[0].to_dict()


def _apply_file_filters(frame: pd.DataFrame, filter_params: list[str]) -> pd.DataFrame:
    if frame.empty:
        return frame
    for filter_expr in filter_params:
        # Expected style: "Annotation Name=value"
        if "=" not in filter_expr:
            continue
        name, value = filter_expr.split("=", 1)
        name = unquote(name).strip().lower()
        value = unquote(value).strip().lower()
        if name in {"file name", "filename"} and "filename" in frame:
            frame = frame[frame["filename"].str.lower() == value]
        elif name in {"file path", "path"} and "path" in frame:
            frame = frame[frame["path"].str.lower().str.contains(value)]
        elif name in {"project"} and "project" in frame:
            frame = frame[frame["project"].str.lower() == value]
        elif name in {"format"} and "format" in frame:
            frame = frame[frame["format"].str.lower() == value]
    return frame


def _annotation_to_column(annotation: str) -> str | None:
    key = annotation.strip().lower()
    mapping = {
        "file id": "id",
        "file name": "filename",
        "file path": "path",
        "file size": "size_bytes",
        "uploaded": "modified_time",
        "project": "project",
        "format": "format",
    }
    return mapping.get(key)


def _apply_selection_filters(
    frame: pd.DataFrame,
    selection_filters: dict[str, list[str | int | float | bool]] | None,
) -> pd.DataFrame:
    if not selection_filters:
        return frame
    for annotation_name, values in selection_filters.items():
        col = _annotation_to_column(annotation_name)
        if col is None or col not in frame.columns or not values:
            continue
        string_values = {str(v).lower() for v in values}
        frame = frame[frame[col].astype(str).str.lower().isin(string_values)]
    return frame


@app.get("/file-explorer-service/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/file-explorer-service/schema")
def schema() -> dict[str, list[str]]:
    return {
        "required_fields": ["id", "project", "path", "uri", "filename", "format", "thumbnail_uri"],
    }


@app.get("/file-explorer-service/files", response_model=FileListResponse)
def list_files(
    project: str | None = Query(default=None),
    q: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=5000),
) -> FileListResponse:
    config = _load_runtime_config()
    frame = _load_all_manifests(config)
    if frame.empty:
        return FileListResponse(items=[], total=0)

    if project:
        frame = frame[frame["project"] == project]

    if q:
        query = q.lower()
        frame = frame[
            frame["filename"].str.lower().str.contains(query)
            | frame["path"].str.lower().str.contains(query)
            | frame["project"].str.lower().str.contains(query)
        ]

    frame = frame.head(limit)
    items = [_to_file_item(row) for row in frame.to_dict(orient="records")]
    return FileListResponse(items=items, total=len(items))


@app.get("/file-explorer-service/files/{file_id}", response_model=FileItem)
def get_file(file_id: str) -> FileItem:
    config = _load_runtime_config()
    row = _get_row_by_file_id(config, file_id)
    return _to_file_item(row)


@app.get("/file-explorer-service/content/{file_id}")
def get_file_content(
    file_id: str,
) -> FileResponse:
    config = _load_runtime_config()
    row = _get_row_by_file_id(config, file_id)
    source = _resolve_source_path(config, str(row["path"]))
    if source is None or not source.is_file():
        raise HTTPException(status_code=404, detail=f"file content unavailable for id: {file_id}")
    return FileResponse(path=source)


@app.get("/file-explorer-service/3.0/files/count")
def files_count(
    filter: list[str] = Query(default_factory=list),  # noqa: B008
) -> dict[str, object]:
    config = _load_runtime_config()
    frame = _load_all_manifests(config)
    frame = _apply_file_filters(frame, filter)
    return _ok([len(frame)])


@app.get("/file-explorer-service/3.0/files")
def files_v3(
    from_: int = Query(default=0, alias="from"),
    limit: int = Query(default=200, ge=1, le=10000),
    filter: list[str] = Query(default_factory=list),  # noqa: B008
) -> dict[str, object]:
    config = _load_runtime_config()
    frame = _load_all_manifests(config)
    frame = _apply_file_filters(frame, filter)
    sliced = frame.iloc[from_ : from_ + limit]
    return _ok([_to_fms_file(row) for row in sliced.to_dict(orient="records")], offset=from_)


@app.get("/file-explorer-service/1.0/annotations")
def annotations_v1() -> dict[str, object]:
    return _ok(
        [
        {"annotationName": "Project", "annotationDisplayName": "Project", "description": ""},
        {"annotationName": "Format", "annotationDisplayName": "Format", "description": ""},
        {"annotationName": "File Name", "annotationDisplayName": "File Name", "description": ""},
        {"annotationName": "File Path", "annotationDisplayName": "File Path", "description": ""},
        {"annotationName": "File Size", "annotationDisplayName": "File Size", "description": ""},
        {"annotationName": "Uploaded", "annotationDisplayName": "Uploaded", "description": ""},
        ]
    )


@app.get("/file-explorer-service/1.0/annotations/{annotation}/values")
def annotation_values_v1(annotation: str) -> dict[str, object]:
    config = _load_runtime_config()
    frame = _load_all_manifests(config)
    if frame.empty:
        return _ok([])
    name = annotation.strip().lower()
    if name == "project" and "project" in frame:
        return _ok(sorted(frame["project"].dropna().astype(str).unique().tolist()))
    if name == "format" and "format" in frame:
        return _ok(sorted(frame["format"].dropna().astype(str).unique().tolist()))
    if name in {"file name", "filename"} and "filename" in frame:
        return _ok(sorted(frame["filename"].dropna().astype(str).unique().tolist()))
    if name in {"file path", "path"} and "path" in frame:
        return _ok(sorted(frame["path"].dropna().astype(str).unique().tolist()))
    return _ok([])


@app.get("/file-explorer-service/1.0/annotations/hierarchy/root")
def annotation_hierarchy_root_v1(
    order: list[str] = Query(default_factory=list),  # noqa: B008
) -> dict[str, object]:
    config = _load_runtime_config()
    frame = _load_all_manifests(config)
    if frame.empty:
        return _ok([])
    if order and order[0].strip().lower() == "project":
        return _ok(sorted(frame["project"].dropna().astype(str).unique().tolist()))
    if order and order[0].strip().lower() == "format":
        return _ok(sorted(frame["format"].dropna().astype(str).unique().tolist()))
    return _ok([])


@app.get("/file-explorer-service/1.0/annotations/hierarchy/under-path")
def annotation_hierarchy_under_path_v1() -> dict[str, object]:
    return _ok([])


@app.get("/file-explorer-service/1.0/annotations/hierarchy/available")
def annotation_hierarchy_available_v1(
    hierarchy: list[str] = Query(default_factory=list),  # noqa: B008
) -> dict[str, object]:
    base = ["Project", "Format", "File Name", "File Path", "File Size", "Uploaded"]
    for item in hierarchy:
        if item not in base:
            base.append(item)
    return _ok(base)


@app.post("/file-explorer-service/3.0/files/selection/aggregate")
def selection_aggregate_v3(payload: dict[str, object]) -> dict[str, object]:
    config = _load_runtime_config()
    frame = _load_all_manifests(config)
    selections = payload.get("selections", [])
    if not isinstance(selections, list) or frame.empty:
        return _ok([{"count": 0, "size": 0}])

    total_count = 0
    total_size = 0
    for selection in selections:
        if not isinstance(selection, dict):
            continue
        subset = frame.copy()
        subset = _apply_selection_filters(
            subset,
            selection.get("filters") if isinstance(selection.get("filters"), dict) else None,
        )

        sort = selection.get("sort")
        if isinstance(sort, dict):
            col = _annotation_to_column(str(sort.get("annotationName", "")))
            ascending = bool(sort.get("ascending", True))
            if col and col in subset.columns:
                subset = subset.sort_values(by=col, ascending=ascending)

        ranges = selection.get("indexRanges", [])
        if not isinstance(ranges, list):
            continue
        for r in ranges:
            if not isinstance(r, dict):
                continue
            start = int(r.get("start", 0))
            end = int(r.get("end", -1))
            if end < start or start < 0:
                continue
            chunk = subset.iloc[start : end + 1]
            total_count += len(chunk)
            if "size_bytes" in chunk.columns:
                total_size += int(chunk["size_bytes"].fillna(0).sum())

    return _ok([{"count": total_count, "size": total_size}])
