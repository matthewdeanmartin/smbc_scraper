"""Mirror smbc-comics.com: pages, main images and bonus ("votey") images.

The archive page is the source of truth for which comics exist, and for their
titles. The numeric ``index.php?id=N`` URLs that earlier versions crawled put the
latest comic's title on every page, and serve the latest comic for any number past
the end, so they can't tell you when to stop.
"""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Optional
from urllib.parse import urljoin, urlparse

from loguru import logger
from rich.progress import Progress
from selectolax.lexbor import LexborHTMLParser as HTMLParser

from smbc_scraper.core.files import (
    get_html_path,
    get_image_path,
    index_html,
    index_images,
    write_bytes_atomic,
)
from smbc_scraper.core.http import FetchClient
from smbc_scraper.models import ComicRow

BASE_URL = "https://www.smbc-comics.com"
ARCHIVE_URL = f"{BASE_URL}/comic/archive"
IMAGE_DATE_RE = re.compile(
    r"(?P<year>20\d{2})(?P<month>0[1-9]|1[0-2])(?P<day>0[1-9]|[12]\d|3[01])"
)
# The archive has listed 8,000+ comics since 2026; far fewer means a broken page.
MIN_ARCHIVE_ENTRIES = 7000


@dataclass(frozen=True)
class ArchiveEntry:
    slug: str
    date: Optional[date]
    title: str

    @property
    def url(self) -> str:
        return f"{BASE_URL}/comic/{self.slug}"


@dataclass(frozen=True)
class ParsedPage:
    row: ComicRow
    main_image_url: str
    votey_image_url: Optional[str]


@dataclass
class SyncReport:
    archive_total: int = 0
    pages_fetched: int = 0
    images_fetched: int = 0
    failed_pages: list[str] = field(default_factory=list)
    failed_images: list[str] = field(default_factory=list)
    no_votey: list[str] = field(default_factory=list)


def parse_archive(content: str) -> list[ArchiveEntry]:
    """Read every comic from the archive page's drop-down, oldest first."""
    entries: dict[str, ArchiveEntry] = {}
    for option in HTMLParser(content).css("option"):
        value = option.attributes.get("value") or ""
        if not value.startswith("comic/"):
            continue
        slug = value.removeprefix("comic/").strip("/")
        label, _, title = option.text(strip=True).partition(" - ")
        try:
            published = datetime.strptime(label, "%B %d, %Y").date()
        except ValueError:
            logger.warning(f"Unreadable archive date for {slug}: {label!r}")
            published = None
        if slug:
            entries.setdefault(
                slug, ArchiveEntry(slug, published, title.strip() or slug)
            )
    return list(entries.values())


def _image_url(src: str | None) -> Optional[str]:
    """Return an absolute image URL, or None for the site's empty placeholders."""
    if not src:
        return None
    url = urljoin(BASE_URL, src.strip())
    # Comics without a votey have src="https://www.smbc-comics.com/comics/".
    return url if Path(urlparse(url).path).suffix else None


def _infer_date(slug: str, image_url: str) -> Optional[date]:
    try:
        return date.fromisoformat(slug)
    except ValueError:
        pass
    match = IMAGE_DATE_RE.search(urlparse(image_url).path)
    if not match:
        return None
    try:
        return date(int(match["year"]), int(match["month"]), int(match["day"]))
    except ValueError:
        return None


def parse_page(url: str, content: str) -> Optional[ParsedPage]:
    """Extract metadata and image URLs from one comic page."""
    tree = HTMLParser(content)

    published: Optional[date] = None
    canonical_url = ""
    json_ld = tree.css_first('script[type="application/ld+json"]')
    if json_ld:
        try:
            data = json.loads(json_ld.text())
            canonical_url = data.get("url") or ""
            if stamp := data.get("datePublished"):
                published = date.fromisoformat(stamp.split("T")[0])
        except (json.JSONDecodeError, AttributeError, ValueError) as exc:
            logger.debug(f"Unusable JSON-LD on {url}: {exc}")
    if not canonical_url:
        link = tree.css_first('link[rel="canonical"]')
        canonical_url = (link.attributes.get("href") if link else None) or url
    slug = urlparse(canonical_url).path.rstrip("/").rsplit("/", maxsplit=1)[-1]

    main = (
        tree.css_first("img#cc-comic")
        or tree.css_first("div#comic img")
        or tree.css_first("div#cc-comicbody img")
    )
    main_url = _image_url(main.attributes.get("src")) if main else None
    if not main or not main_url:
        logger.warning(f"No main comic image on {url}")
        return None

    votey = tree.css_first("div#aftercomic img") or tree.css_first("img#aftercomic")

    def caption(node) -> Optional[str]:
        return node.attributes.get("title") or node.attributes.get("alt") or None

    title = tree.css_first("title")
    return ParsedPage(
        row=ComicRow(
            url=canonical_url,
            slug=slug,
            date=published or _infer_date(slug, main_url),
            page_title=title.text(strip=True) if title else slug,
            hover_text=caption(main),
            votey_text=caption(votey) if votey else None,
            source="smbc",
        ),
        main_image_url=main_url,
        votey_image_url=_image_url(votey.attributes.get("src")) if votey else None,
    )


def looks_like_image(content: bytes) -> bool:
    return (
        content.startswith((b"\x89PNG", b"GIF8", b"\xff\xd8"))
        or content[8:12] == b"WEBP"
    )


class SmbcScraper:
    """Bring the local mirror up to date with the archive.

    Every step checks the disk first, so an interrupted sync resumes where it
    stopped and a repeated one only fetches the archive page.
    """

    def __init__(self, http_client: FetchClient, data_dir: Path | str):
        self.client = http_client
        self.data_dir = Path(data_dir)

    async def fetch_archive(self) -> list[ArchiveEntry]:
        # The site sends this page with status 500 although the body is complete.
        response = await self.client.fetch(ARCHIVE_URL, allow_server_error=True)
        entries = parse_archive(response.text) if response else []
        if len(entries) < MIN_ARCHIVE_ENTRIES:
            raise RuntimeError(
                f"Archive page listed only {len(entries)} comics; refusing to sync."
            )
        return entries

    async def sync(
        self,
        existing_rows: Iterable[ComicRow] = (),
        limit: Optional[int] = None,
        concurrency: int = 4,
    ) -> tuple[list[ComicRow], SyncReport]:
        """Fetch missing pages and images; return all known rows and a report.

        ``limit`` caps how many incomplete comics are fetched, newest first.
        """
        known = {row.slug: row for row in existing_rows}
        entries = await self.fetch_archive()
        report = SyncReport(archive_total=len(entries))
        pages = index_html(self.data_dir)
        images = index_images(self.data_dir)
        semaphore = asyncio.Semaphore(concurrency)
        budget = limit if limit is not None else len(entries)

        async def sync_one(entry: ArchiveEntry) -> None:
            nonlocal budget
            page_path = pages.get(entry.slug)
            page = (
                parse_page(
                    entry.url, page_path.read_text(encoding="utf-8", errors="replace")
                )
                if page_path
                else None
            )
            async with semaphore:
                if page is None:
                    if budget <= 0:
                        return
                    budget -= 1
                    page = await self._fetch_page(entry)
                    if page is None:
                        report.failed_pages.append(entry.slug)
                        return
                    report.pages_fetched += 1
                    charged = True
                else:
                    charged = False

                old = known.get(entry.slug)
                row = page.row.model_copy(
                    update={
                        "slug": entry.slug,
                        "url": entry.url,
                        "date": entry.date or page.row.date,
                        "page_title": entry.title,
                        "legacy_id": old.legacy_id if old else None,
                    }
                )
                known[entry.slug] = row
                if not page.votey_image_url:
                    report.no_votey.append(entry.slug)

                wanted = {"main": page.main_image_url, "votey": page.votey_image_url}
                missing = {
                    kind: url
                    for kind, url in wanted.items()
                    if url and (entry.slug, kind) not in images
                }
                if missing and not charged:
                    if budget <= 0:
                        return
                    budget -= 1
                for kind, url in missing.items():
                    path = get_image_path(self.data_dir, row, url, kind == "votey")
                    if await self._fetch_image(url, path):
                        report.images_fetched += 1
                    else:
                        report.failed_images.append(f"{entry.slug}-{kind}")

        with Progress() as progress:
            task = progress.add_task("[cyan]Syncing SMBC...", total=len(entries))

            async def tracked(entry: ArchiveEntry) -> None:
                await sync_one(entry)
                progress.update(task, advance=1)

            # gather starts jobs in order; as_completed would shuffle them.
            await asyncio.gather(*(tracked(entry) for entry in reversed(entries)))

        return list(known.values()), report

    async def _fetch_page(self, entry: ArchiveEntry) -> Optional[ParsedPage]:
        response = await self.client.fetch(entry.url)
        if not response or response.status_code != 200:
            return None
        page = parse_page(entry.url, response.text)
        if page is None:
            return None
        if page.row.slug != entry.slug:
            # Unknown URLs silently serve the latest comic instead of a 404.
            logger.warning(f"Asked for {entry.slug} but got {page.row.slug}")
            return None
        row = page.row.model_copy(update={"date": entry.date or page.row.date})
        write_bytes_atomic(
            get_html_path(self.data_dir, row), response.text.encode("utf-8")
        )
        return page

    async def _fetch_image(self, url: str, path: Path) -> bool:
        response = await self.client.fetch(url)
        if not response or response.status_code != 200:
            status = response.status_code if response else "no response"
            logger.warning(f"Image failed ({status}): {url}")
            return False
        if not looks_like_image(response.content):
            logger.warning(f"Not an image: {url}")
            return False
        write_bytes_atomic(path, response.content)
        return True
