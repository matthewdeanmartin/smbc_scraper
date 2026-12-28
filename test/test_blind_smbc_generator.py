from __future__ import annotations

import json
import re
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree

import pytest

from blind_smbc.generator import build_site, characters_in, shorten
from smbc_scraper.best import Best
from smbc_scraper.models import ComicRow
from smbc_scraper.transcripts import Line, Panel, Transcript, TranscriptRecord

BASE = "https://example.test/smbc/"


def row(slug: str, day: date, title: str) -> ComicRow:
    return ComicRow(
        url=f"https://www.smbc-comics.com/comic/{slug}",
        slug=slug,
        date=day,
        page_title=title,
        hover_text="Hover <b>",
        source="smbc",
    )


def transcript(speaker: str) -> Transcript:
    return Transcript(
        characters=[],
        panels=[
            Panel(
                action="",
                lines=[
                    Line(kind="caption", speaker="", text="Later"),
                    Line(kind="speech", speaker=speaker, text="1 < 2 & 3"),
                ],
            )
        ],
        votey_panels=[Panel(action="A duck.", lines=[])],
        description="It is blue.",
        explanation="Ducks are funny.",
        uncertain=[],
    )


@pytest.fixture
def site(tmp_path: Path) -> Path:
    output = tmp_path / "dist"
    (output / "comics").mkdir(parents=True)
    (output / "comics" / "stale.html").write_text("old")
    rows = [
        row("2003-01-01", date(2003, 1, 1), "2003-01-01"),
        row("second", date(2024, 1, 2), "Second"),
        row("third", date(2024, 2, 3), "Third"),
    ]
    record = TranscriptRecord(
        slug="second",
        model="maker/model-1",
        effort="high",
        prompt_version="1",
        created_at=datetime.now(timezone.utc),
        has_votey=True,
        transcript=transcript("God"),
    )
    assert build_site(rows, {"second": Best("run", record)}, output, BASE) == 3
    return output


def read(site: Path, path: str) -> str:
    return (site / path).read_text(encoding="utf-8")


def test_comic_page_reads_in_order_and_is_escaped(site: Path) -> None:
    html = read(site, "comics/second.html")
    order = [
        "<h1>Second</h1>",
        "<b>Caption:</b> Later",
        "<b>God:</b> 1 &lt; 2 &amp; 3",
        "A duck.",
        "Hover &lt;b&gt;",
        "Next comic",
        "It is blue.",
        "Ducks are funny.",
    ]
    places = [html.index(text) for text in order]
    assert places == sorted(places)
    assert "model-1" in html


def test_comic_pages_have_no_scripts_or_hidden_sections(site: Path) -> None:
    html = read(site, "comics/second.html")
    assert re.findall(r"<script[^>]*>", html) == ['<script type="application/ld+json">']
    assert "<details" not in html


def test_every_page_has_what_search_engines_and_screen_readers_need(site: Path) -> None:
    titles = []
    for page in site.rglob("*.html"):
        html = page.read_text(encoding="utf-8")
        assert html.count("<h1") == 1, page
        assert '<html lang="en">' in html
        assert 'href="#main"' in html and 'id="main"' in html
        assert re.search(r'<meta name="description" content="[^"]{20,}', html), page
        assert f'<link rel="canonical" href="{BASE}' in html
        titles += re.findall(r"<title>(.+?)</title>", html)
        levels = [int(level) for level in re.findall(r"<h([1-6])", html)]
        assert all(b - a <= 1 for a, b in zip(levels, levels[1:], strict=False)), page
    assert len(titles) == len(set(titles)) == len(list(site.rglob("*.html")))


def test_structured_data_credits_the_author(site: Path) -> None:
    html = read(site, "comics/second.html")
    found = re.search(r'ld\+json">(.*?)</script>', html, re.S)
    assert found
    data = json.loads(found[1])
    assert data["encodesCreativeWork"]["author"]["name"] == "Zach Weinersmith"
    assert data["url"] == f"{BASE}comics/second.html"


def test_date_titles_are_spoken_as_dates(site: Path) -> None:
    html = read(site, "comics/2003-01-01.html")
    assert "<h1>January 1, 2003</h1>" in html
    assert "no transcript yet" in html


def test_browse_pages_list_their_comics(site: Path) -> None:
    assert "second.html" in read(site, "archive/2024.html")
    assert "second.html" in read(site, "characters/god.html")
    assert "third.html" not in read(site, "characters/god.html")
    assert not (site / "characters" / "batman.html").exists()


def test_rebuild_removes_stale_pages(site: Path) -> None:
    assert not (site / "comics" / "stale.html").exists()


def test_every_internal_link_resolves_from_any_base_address(site: Path) -> None:
    for page in site.rglob("*.html"):
        if page.name == "404.html":
            continue  # Served at any depth, so its links start from the site root.
        html = page.read_text(encoding="utf-8")
        for link in re.findall(r'(?:href|src)="([^"#]+)"', html):
            if link.startswith("https://"):
                continue
            assert not link.startswith("/"), f"{page.name}: {link}"
            target = page.parent / unquote(link.split("?")[0])
            assert target.exists(), f"{page.name}: {link}"
    assert 'href="/smbc/archive.html"' in read(site, "404.html")


def test_stylesheet_files_exist(site: Path) -> None:
    css = read(site, "static/site.css")
    for link in re.findall(r"url\(\"?([^)\"]+)\"?\)", css):
        if not link.startswith("data:"):
            assert (site / "static" / link).exists(), link


def test_sitemap_lists_every_page_but_the_error_page(site: Path) -> None:
    tree = ElementTree.fromstring(read(site, "sitemap.xml"))
    listed = {node.text for node in tree.iter() if node.tag.endswith("loc")}
    pages = {p.relative_to(site).as_posix() for p in site.rglob("*.html")}
    expected = {BASE + p for p in pages - {"404.html", "index.html"}} | {BASE}
    assert listed == expected
    ElementTree.fromstring(read(site, "feed.xml"))


@pytest.mark.parametrize(
    ("speaker", "expected"),
    [
        ("Alien Two", ["aliens"]),
        ("Left Robot", ["robots"]),
        ("The Devil", ["devils"]),
        ("Godfrey", []),
        ("Man", []),
    ],
)
def test_characters_match_whole_names(speaker: str, expected: list[str]) -> None:
    assert characters_in(transcript(speaker)) == expected


def test_shorten_cuts_at_a_word() -> None:
    assert shorten("one two three", 9) == "one two…"
    assert shorten("short") == "short"
