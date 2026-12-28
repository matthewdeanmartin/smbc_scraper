from __future__ import annotations

from datetime import date
from pathlib import Path

import httpx2
import pytest

from smbc_scraper.models import ComicRow
from smbc_scraper.sources import smbc
from smbc_scraper.sources.smbc import (
    ARCHIVE_URL,
    ArchiveEntry,
    SmbcScraper,
    parse_archive,
    parse_page,
)

PNG = b"\x89PNG\r\n\x1a\n fake"
HOST = "https://www.smbc-comics.com"
ARCHIVE = """
<select name="comic"><option value="">Select a comic...</option>
<option value="comic/2002-09-05">September 5, 2002 - 2002-09-05</option>
<option value="comic/critical">September 1, 2024 - Critical - Part 2</option>
</select>
"""


def page_html(slug: str, votey: str) -> str:
    """The markup the site has really used since at least 2025."""
    return f"""
    <html><head><title>Saturday Morning Breakfast Cereal - {slug}</title>
    <script type='application/ld+json'>
    {{"url": "{HOST}/comic/{slug}", "datePublished": "2024-09-01T07:05:00-05:00"}}
    </script></head><body>
    <div id="cc-comicbody"><img title="hover" src="{HOST}/comics/{slug}.png"
      id="cc-comic" /></div>
    <div id="aftercomic" onclick='toggleBlock("aftercomic")' style="display:none;">
      <img src='{HOST}/comics/{votey}'></div>
    </body></html>
    """


class FakeSite:
    """Serves the archive (with its odd status 500), pages and images."""

    def __init__(self, pages: dict[str, str]):
        self.pages = pages
        self.requests: list[str] = []

    async def fetch(
        self, url: str, *, allow_server_error: bool = False
    ) -> httpx2.Response | None:
        self.requests.append(url)
        if url == ARCHIVE_URL:
            return httpx2.Response(500, text=ARCHIVE) if allow_server_error else None
        if "/comics/" in url:
            return httpx2.Response(200, content=PNG)
        return httpx2.Response(200, text=self.pages[url.rsplit("/", 1)[-1]])


@pytest.fixture(autouse=True)
def small_archive(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(smbc, "MIN_ARCHIVE_ENTRIES", 2)


@pytest.fixture
def site() -> FakeSite:
    return FakeSite(
        {
            "2002-09-05": page_html("2002-09-05", ""),
            "critical": page_html("critical", "criticalafter.png"),
        }
    )


def test_parse_archive_reads_slugs_and_dates() -> None:
    assert parse_archive(ARCHIVE) == [
        ArchiveEntry("2002-09-05", date(2002, 9, 5), "2002-09-05"),
        ArchiveEntry("critical", date(2024, 9, 1), "Critical - Part 2"),
    ]


def test_parse_page_finds_votey_inside_its_div() -> None:
    page = parse_page("x", page_html("critical", "criticalafter.png"))
    assert page is not None
    assert page.votey_image_url == f"{HOST}/comics/criticalafter.png"
    assert page.main_image_url == f"{HOST}/comics/critical.png"
    assert page.row.slug == "critical"
    assert page.row.date == date(2024, 9, 1)
    assert page.row.hover_text == "hover"


def test_parse_page_treats_bare_directory_as_no_votey() -> None:
    page = parse_page("x", page_html("critical", ""))
    assert page is not None
    assert page.votey_image_url is None


def test_parse_page_infers_date_from_image_name() -> None:
    html = '<div id="comic"><img src="/comics/20020905-2.gif"></div>'
    page = parse_page(f"{HOST}/comic/chips", html)
    assert page is not None
    assert page.row.slug == "chips"
    assert page.row.date == date(2002, 9, 5)


def test_parse_page_without_comic_returns_none() -> None:
    assert parse_page("x", "<html></html>") is None


@pytest.mark.asyncio
async def test_sync_fetches_everything_then_nothing(
    site: FakeSite, tmp_path: Path
) -> None:
    rows, report = await SmbcScraper(site, tmp_path).sync()
    # The archive's title wins, because page titles can belong to another comic.
    assert {row.slug: row.page_title for row in rows} == {
        "2002-09-05": "2002-09-05",
        "critical": "Critical - Part 2",
    }
    assert (report.pages_fetched, report.images_fetched) == (2, 3)
    assert report.no_votey == ["2002-09-05"]
    folder = tmp_path / "images" / "2024" / "09" / "01"
    assert (folder / "critical-votey.png").read_bytes() == PNG

    site.requests.clear()
    rows, report = await SmbcScraper(site, tmp_path).sync(rows)
    assert site.requests == [ARCHIVE_URL]
    assert len(rows) == 2


@pytest.mark.asyncio
async def test_sync_keeps_legacy_ids_and_delisted_comics(
    site: FakeSite, tmp_path: Path
) -> None:
    old = [
        ComicRow(url=f"{HOST}/comic/{slug}", slug=slug, legacy_id=i, source="smbc")
        for i, slug in enumerate(["critical", "delisted"], start=1)
    ]
    rows, _ = await SmbcScraper(site, tmp_path).sync(old)
    assert {row.slug: row.legacy_id for row in rows} == {
        "2002-09-05": None,
        "critical": 1,
        "delisted": 2,
    }


@pytest.mark.asyncio
async def test_sync_rejects_the_latest_comic_served_for_another(
    site: FakeSite, tmp_path: Path
) -> None:
    site.pages["2002-09-05"] = site.pages["critical"]
    rows, report = await SmbcScraper(site, tmp_path).sync()
    assert [row.slug for row in rows] == ["critical"]
    assert report.failed_pages == ["2002-09-05"]


@pytest.mark.asyncio
async def test_sync_limit_takes_newest_first(site: FakeSite, tmp_path: Path) -> None:
    rows, report = await SmbcScraper(site, tmp_path).sync(limit=1)
    assert [row.slug for row in rows] == ["critical"]
    assert report.pages_fetched == 1


@pytest.mark.asyncio
async def test_sync_refuses_a_broken_archive(
    site: FakeSite, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(smbc, "MIN_ARCHIVE_ENTRIES", 3)
    with pytest.raises(RuntimeError, match="only 2 comics"):
        await SmbcScraper(site, tmp_path).sync()
