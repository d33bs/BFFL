"""CLI command surface for local browser workflows."""

from __future__ import annotations

import logging

import typer

from .api import app as api_app
from .index import run as index_run
from .logging_utils import configure_logging
from .projects import initialize_project_metadata
from .thumbnails import run as thumbnails_run

app = typer.Typer(add_completion=False)
logger = logging.getLogger(__name__)


@app.command()
def init_project(config: str = "config/local.yaml", log_level: str = "INFO") -> None:
    """Create per-project metadata template file."""
    configure_logging(log_level)
    metadata_path = initialize_project_metadata(config)
    logger.info("project metadata template ready: %s", metadata_path)


@app.command()
def index(config: str = "config/local.yaml", log_level: str = "INFO") -> None:
    """Run local file indexing."""
    configure_logging(log_level)
    index_run(config=config)


@app.command()
def thumbs(config: str = "config/local.yaml", log_level: str = "INFO") -> None:
    """Run thumbnail generation."""
    configure_logging(log_level)
    thumbnails_run(config=config)


@app.command()
def openapi() -> None:
    """Print route count so users can verify API wiring."""
    print(len(api_app.routes))


def main() -> None:
    app()


if __name__ == "__main__":
    main()
