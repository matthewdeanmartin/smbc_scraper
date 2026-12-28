"""Build the SMBC for the Blind static site from the best transcript of each comic.

Plain HTML first: comic pages have no JavaScript, and only search uses any.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import shutil
from collections.abc import Mapping
from datetime import date, datetime, time, timezone
from itertools import groupby
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit

from jinja2 import Environment, FileSystemLoader

from smbc_scraper.best import Best, load_best
from smbc_scraper.core.files import write_bytes_atomic
from smbc_scraper.dataset import real_hover_text
from smbc_scraper.export import load_comics, sort_comics
from smbc_scraper.models import ComicRow
from smbc_scraper.transcripts import Line, Panel, Transcript, render_script

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
BASE_URL = "https://matthewdeanmartin.github.io/smbc_scraper/"
ISSUES = "https://github.com/matthewdeanmartin/smbc_scraper/issues/new"
RECENT = 12

# Recurring characters: address, heading, and a pattern for speaker names. Speaker names
# are made up per comic, so only names that mean the same everywhere belong here.
CHARACTERS = [
    ("god", "God", r"god"),
    ("jesus", "Jesus", r"jesus( christ)?"),
    ("devils", "Satan and devils", r"satan|(the )?devil|demon|lucifer"),
    ("angels", "Angels", r"angel"),
    ("death", "Death", r"(the )?grim reaper|death"),
    ("ghosts", "Ghosts", r"ghost"),
    ("santa", "Santa", r"santa( claus)?"),
    ("robots", "Robots, computers and AI", r"robot|ai|computer|android"),
    ("aliens", "Aliens", r"alien"),
    ("superman", "Superman", r"superman"),
    ("batman", "Batman and Robin", r"batman|robin"),
    ("genies", "Genies", r"genie"),
    ("wizards", "Wizards and witches", r"wizard|witch|magician"),
    ("royalty", "Kings, queens and knights", r"king|queen|prince|princess|knight"),
    ("clergy", "Priests, monks and popes", r"priest|pope|nun|monk|rabbi|pastor"),
    ("scientists", "Scientists", r"\w*\s*scientist|physicist|biologist|chemist"),
    ("mathematicians", "Mathematicians", r"mathematician|statistician"),
    ("economists", "Economists", r"economist"),
    ("philosophers", "Philosophers", r"philosopher|socrates|plato|kant|nietzsche"),
    ("professors", "Professors and teachers", r"professor|teacher|lecturer"),
    ("doctors", "Doctors and therapists", r"doctor|surgeon|therapist|psychiatrist"),
    ("lawyers", "Lawyers and judges", r"lawyer|judge|attorney"),
    ("politicians", "Presidents and politicians", r"president|politician|senator"),
    ("evolution", "Evolution and natural selection", r"evolution|natural selection"),
    (
        "animals",
        "Talking animals",
        r"cat|dog|bird|snake|fish|monkey|bear|duck|dinosaur",
    ),
]


def line_parts(line: Line) -> dict[str, str]:
    """Split a line into who and what, so that names can be marked up."""
    text = " ".join(line.text.split())
    who = line.speaker.strip()
    label = {
        "caption": "Caption",
        "sound": "Sound",
        "sign": f"{who or 'Sign'} reads",
        "thought": f"{who or 'Someone'}, thinking",
    }.get(line.kind, who or "Someone")
    return {"kind": line.kind, "label": label, "text": text}


def panel_parts(panels: list[Panel]) -> list[dict[str, Any]]:
    parts = [
        {"action": panel.action.strip(), "lines": [line_parts(x) for x in panel.lines]}
        for panel in panels
    ]
    return [part for part in parts if part["action"] or part["lines"]]


def characters_in(transcript: Transcript) -> list[str]:
    """Addresses of the recurring characters who speak in a comic."""
    names = {
        # "Alien One" and "Left Alien" are aliens too.
        re.sub(r"^(left|right|the|old|young) | (one|two|\d)$", "", name)
        for panel in [*transcript.panels, *transcript.votey_panels]
        for line in panel.lines
        if line.kind in {"speech", "thought"} and (name := line.speaker.strip().lower())
    }
    return [
        key
        for key, _, pattern in CHARACTERS
        if any(re.fullmatch(pattern, name) for name in names)
    ]


def shorten(text: str, limit: int = 155) -> str:
    """Cut text for a search result, at a word."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", maxsplit=1)[0].rstrip(",;:. ") + "…"


def long_date(value: date | None) -> str:
    return f"{value:%B} {value.day}, {value.year}" if value else "Undated"


def comic_context(row: ComicRow, best: Best | None) -> dict[str, Any]:
    """Flatten one comic for the templates."""
    title = row.page_title or row.slug
    dated = bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}.*", title))
    context: dict[str, Any] = {
        "slug": row.slug,
        "url": row.url,
        "path": f"comics/{row.slug}.html",
        # The first years have dates for titles. Read them out as dates.
        "title": long_date(row.date) if dated and row.date else title,
        "dated": dated,
        "date": row.date,
        "long_date": long_date(row.date),
        "hover": real_hover_text(row),
        "panels": [],
        "characters": [],
        "summary": "This comic has no transcript yet.",
        "search": real_hover_text(row),
    }
    if best:
        transcript = best.record.transcript
        script = render_script(transcript.panels)
        context |= {
            "panels": panel_parts(transcript.panels),
            "votey": panel_parts(transcript.votey_panels),
            "description": transcript.description,
            "explanation": transcript.explanation,
            "uncertain": transcript.uncertain,
            "model": best.record.model.split("/")[-1],
            "characters": characters_in(transcript),
            "summary": shorten(script.replace("(", "").replace(")", "")),
            "search": "\n".join(
                filter(
                    None,
                    [script, render_script(transcript.votey_panels), context["hover"]],
                )
            ),
        }
    return context


def structured_data(comic: dict[str, Any], address: str) -> dict[str, Any]:
    """schema.org description of a comic page, for search engines."""
    return {
        "@context": "https://schema.org",
        "@type": "CreativeWork",
        "name": f"{comic['title']}: transcript",
        "url": address,
        "inLanguage": "en",
        "description": comic["summary"],
        "accessMode": "textual",
        "accessModeSufficient": "textual",
        "accessibilityFeature": [
            "transcript",
            "longDescription",
            "structuralNavigation",
        ],
        "encodesCreativeWork": {
            "@type": "ComicStory",
            "name": comic["title"],
            "url": comic["url"],
            "datePublished": str(comic["date"] or ""),
            "author": {"@type": "Person", "name": "Zach Weinersmith"},
            "isPartOf": {
                "@type": "ComicSeries",
                "name": "Saturday Morning Breakfast Cereal",
                "url": "https://www.smbc-comics.com/",
            },
        },
    }


def build_site(
    rows: list[ComicRow],
    best: Mapping[str, Best],
    output_dir: Path,
    base_url: str = BASE_URL,
) -> int:
    """Write the whole site, replacing any previous build. Returns the comic count."""
    comics = [comic_context(row, best.get(row.slug)) for row in sort_comics(rows)]
    if not comics:
        raise ValueError("No comics to publish.")
    by_slug = {comic["slug"]: comic for comic in comics}
    newest_first = comics[::-1]

    env = Environment(
        loader=FileSystemLoader(HERE / "templates"),
        autoescape=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.globals |= {
        "host": urlsplit(base_url).netloc + urlsplit(base_url).path.rstrip("/"),
        "issues": ISSUES,
        "total": len(comics),
    }
    shutil.rmtree(output_dir, ignore_errors=True)
    pages: list[tuple[str, date | None]] = []

    def write(
        path: str,
        template: str,
        changed: date | None = None,
        listed: bool = True,
        **context: Any,
    ) -> None:
        # Relative links work at any address, including a folder on GitHub Pages.
        root = "../" * path.count("/")
        if path == "404.html":
            # Served in place of any missing page, at any depth.
            root = urlsplit(base_url).path
        address = base_url + quote("" if path == "index.html" else path)
        html = env.get_template(template).render(
            root=root, address=address, path=path, **context
        )
        write_bytes_atomic(output_dir / path, html.encode("utf-8"))
        if listed:
            pages.append((address, changed))

    # Each comic links to the next in a fixed shuffle, so "Random" needs no script.
    shuffled = [comic["slug"] for comic in comics]
    random.Random(42).shuffle(shuffled)
    random_next = dict(zip(shuffled, shuffled[1:] + shuffled[:1], strict=True))

    cast: list[dict[str, Any]] = [
        {
            "key": key,
            "name": name,
            "path": f"characters/{key}.html",
            "comics": [comic for comic in newest_first if key in comic["characters"]],
        }
        for key, name, _ in CHARACTERS
    ]
    cast = [character for character in cast if character["comics"]]
    cast_names = {character["key"]: character for character in cast}

    for index, comic in enumerate(comics):
        write(
            comic["path"],
            "comic.html",
            changed=comic["date"],
            comic=comic,
            previous=comics[index - 1] if index else None,
            next=comics[index + 1] if index + 1 < len(comics) else None,
            random=by_slug[random_next[comic["slug"]]],
            cast=[cast_names[key] for key in comic["characters"]],
            data=structured_data(comic, base_url + quote(comic["path"])),
        )

    years: list[dict[str, Any]] = [
        {"year": year, "path": f"archive/{year}.html", "comics": list(group)}
        for year, group in groupby(
            newest_first, key=lambda c: c["date"].year if c["date"] else "undated"
        )
    ]
    for index, year in enumerate(years):
        months = [
            (month, list(group))
            for month, group in groupby(
                year["comics"],
                key=lambda c: f"{c['date']:%B}" if c["date"] else "Undated",
            )
        ]
        write(
            year["path"],
            "year.html",
            year=year,
            months=months,
            newer=years[index - 1] if index else None,
            older=years[index + 1] if index + 1 < len(years) else None,
        )
    for character in cast:
        write(character["path"], "character.html", character=character)

    latest = newest_first[0]
    write(
        "index.html",
        "home.html",
        changed=latest["date"],
        latest=latest,
        recent=newest_first[1 : RECENT + 1],
        years=years,
        top_cast=sorted(cast, key=lambda c: -len(c["comics"]))[:8],
    )
    write("archive.html", "archive.html", years=years)
    write("characters.html", "characters.html", cast=cast)
    write("search.html", "search.html")
    write("about.html", "about.html")
    write("404.html", "404.html", listed=False)

    search_index = [
        {
            "slug": comic["slug"],
            "title": comic["title"],
            "date": "" if comic["dated"] else comic["long_date"],
            "text": comic["search"],
        }
        for comic in newest_first
    ]
    write_bytes_atomic(
        output_dir / "search_index.json",
        json.dumps(search_index, ensure_ascii=False, separators=(",", ":")).encode(),
    )
    extras: dict[str, dict[str, Any]] = {
        "sitemap.xml": {"pages": pages},
        "robots.txt": {"base_url": base_url},
        "feed.xml": {
            "base_url": base_url,
            "comics": [
                comic
                | {"stamp": datetime.combine(comic["date"], time(12), timezone.utc)}
                for comic in newest_first[:RECENT]
                if comic["date"]
            ],
        },
    }
    for name, values in extras.items():
        text = env.get_template(name).render(**values)
        write_bytes_atomic(output_dir / name, text.encode("utf-8"))
    shutil.copytree(HERE / "static", output_dir / "static")
    return len(comics)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=REPO / "out")
    parser.add_argument("--output", type=Path, default=HERE / "dist")
    parser.add_argument("--base-url", default=BASE_URL, help="Public address, with /.")
    args = parser.parse_args()

    best = load_best(args.data, REPO / "best.json")
    rows = load_comics(args.data / "smbc_ground_truth.csv")
    count = build_site(rows, best, args.output, args.base_url)
    print(f"Wrote {count} comics, {len(best)} with a transcript, to {args.output}")


if __name__ == "__main__":
    main()
