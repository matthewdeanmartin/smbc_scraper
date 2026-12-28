# smbc_scraper/core/files.py

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlparse

from loguru import logger

from smbc_scraper.models import ComicRow


def get_image_path(
    base_dir: Path, comic_row: ComicRow, image_url: str, is_votey: bool = False
) -> Path:
    """
    Constructs a structured path for saving a comic image.
    e.g., /base/images/2025/09/13/2025-09-13-main.png
    """
    try:
        parsed_url = urlparse(image_url)
        extension = Path(parsed_url.path).suffix
        if not extension:
            extension = ".png"  # Assume png if no extension found
    except Exception:
        extension = ".png"

    suffix = "votey" if is_votey else "main"
    filename = f"{comic_row.slug}-{suffix}{extension}"

    if not comic_row.date:
        logger.warning(
            "Cannot determine dated image path for "
            f"{comic_row.url}; using misc fallback."
        )
        return base_dir / "images" / "misc" / filename

    # Structured path: data/images/YYYY/MM/DD/
    image_path = (
        base_dir
        / "images"
        / str(comic_row.date.year)
        / f"{comic_row.date.month:02d}"
        / f"{comic_row.date.day:02d}"
        / filename
    )

    return image_path


def get_html_path(base_dir: Path, comic_row: ComicRow) -> Path:
    """
    Constructs a structured path for saving raw HTML content.
    e.g., /base/html/2025/09/13/2025-09-13.html
    """
    if not comic_row.date:
        # Fallback for pages where date parsing might fail
        return base_dir / "html" / "misc" / f"{comic_row.slug}.html"

    return (
        base_dir
        / "html"
        / str(comic_row.date.year)
        / f"{comic_row.date.month:02d}"
        / f"{comic_row.date.day:02d}"
        / f"{comic_row.slug}.html"
    )


IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp"}


def index_images(data_dir: Path) -> dict[tuple[str, str], Path]:
    """Map (slug, "main" or "votey") to the image already on disk."""
    index: dict[tuple[str, str], Path] = {}
    for path in sorted((data_dir / "images").rglob("*")):
        slug, _, kind = path.stem.rpartition("-")
        if slug and kind in {"main", "votey"} and path.suffix.lower() in IMAGE_SUFFIXES:
            index[slug, kind] = path
    return index


def index_html(data_dir: Path) -> dict[str, Path]:
    """Map slug to the saved HTML page."""
    return {path.stem: path for path in sorted((data_dir / "html").rglob("*.html"))}


def write_bytes_atomic(path: Path, content: bytes) -> None:
    """Write via a sibling temp file so an interrupted run leaves no partial file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_bytes(content)
    os.replace(temp, path)
