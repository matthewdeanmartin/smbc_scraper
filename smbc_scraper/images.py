"""Prepare comic images for a vision model."""

from __future__ import annotations

import base64
import io
from pathlib import Path

from PIL import Image, ImageFile, ImageStat

# One comic from 2007 has been slightly damaged on the site ever since. Like browsers,
# show what is there.
ImageFile.LOAD_TRUNCATED_IMAGES = True  # ty: ignore[invalid-assignment]

# Vision APIs shrink tall images until the lettering is unreadable.
MAX_HEIGHT = 1600
MIN_HEIGHT = 700
FOOTER_SLACK = 100


def _quietest_row(gray: Image.Image, top: int, bottom: int) -> int:
    """Find the middle of the most uniform band of rows, ideally a panel gutter."""
    # Ignore the outer edges, where page margins and panel borders add noise.
    left, right = gray.width // 20, gray.width - gray.width // 20
    spread = [
        ImageStat.Stat(gray.crop((left, y, right, y + 1))).stddev[0]
        for y in range(top, bottom)
    ]
    quiet = min(spread) + 1.0
    # Prefer the lowest quiet band, so that pieces are as large as possible.
    end = max(i for i, value in enumerate(spread) if value <= quiet)
    start = end
    while start > 0 and spread[start - 1] <= quiet:
        start -= 1
    return top + (start + end) // 2


def split_tall(image: Image.Image, max_height: int = MAX_HEIGHT) -> list[Image.Image]:
    """Cut a tall comic into readable pieces, between panels where possible."""
    gray = image.convert("L")
    pieces = []
    top = 0
    # The slack avoids a sliver holding only the page footer.
    while image.height - top > max_height + FOOTER_SLACK:
        cut = _quietest_row(gray, top + MIN_HEIGHT, top + max_height)
        pieces.append(image.crop((0, top, image.width, cut)))
        top = cut
    pieces.append(image.crop((0, top, image.width, image.height)))
    return pieces


def load_flat(path: Path) -> Image.Image:
    """Open an image as RGB on white, first frame only."""
    with Image.open(path) as source:
        rgba = source.convert("RGBA")
    flat = Image.new("RGB", rgba.size, "white")
    flat.paste(rgba, mask=rgba.getchannel("A"))
    return flat


def load_pieces(path: Path) -> list[Image.Image]:
    """Open an image, split into pieces if it is tall."""
    return split_tall(load_flat(path))


def data_url(image: Image.Image) -> str:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"
