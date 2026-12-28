from __future__ import annotations

import json
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import httpx2
import pytest
from PIL import Image, ImageDraw

from smbc_scraper.images import MAX_HEIGHT, split_tall
from smbc_scraper.models import ComicRow
from smbc_scraper.transcribe import (
    Comic,
    Transcriber,
    find_comics,
    open_run,
    raw_path,
    transcript_schema,
)
from smbc_scraper.transcripts import (
    Line,
    Panel,
    Transcript,
    load_records,
    render_script,
)

ANSWER: dict[str, Any] = {
    "characters": [{"name": "Man", "look": "Tall."}],
    "panels": [
        {
            "action": "A man at a desk.",
            "lines": [{"kind": "speech", "speaker": "Man", "text": "I hate Mondays."}],
        }
    ],
    "votey_panels": [],
    "description": "An office.",
    "explanation": "Mondays are bad.",
    "uncertain": [],
}


def reply(answer: Any = ANSWER, finish: str = "stop", cost: float = 0.01) -> dict:
    return {
        "choices": [
            {"finish_reason": finish, "message": {"content": json.dumps(answer)}}
        ],
        "usage": {"cost": cost, "prompt_tokens": 5, "completion_tokens": 7},
    }


def make_comics(tmp_path: Path, slugs: list[str], votey: bool = False) -> list[Comic]:
    folder = tmp_path / "data" / "images"
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for slug in slugs:
        for kind in ["main", "votey"] if votey else ["main"]:
            Image.new("RGB", (40, 40), "white").save(folder / f"{slug}-{kind}.png")
        rows.append(
            ComicRow(
                url=f"https://x.test/{slug}",
                slug=slug,
                date=date(2024, 1, 1),
                source="smbc",
            )
        )
    return find_comics(rows, tmp_path / "data")


def transcriber(handler: Callable[[httpx2.Request], httpx2.Response]) -> Transcriber:
    return Transcriber(
        httpx2.AsyncClient(
            transport=httpx2.MockTransport(handler), base_url="https://api.test"
        )
    )


def test_render_script_reads_like_a_movie_script() -> None:
    def line(kind: Any, speaker: str, text: str) -> Line:
        return Line(kind=kind, speaker=speaker, text=text)

    panels = [
        Panel(
            action="",
            lines=[
                line("caption", "", "Later"),
                line("speech", "Man", "I hate\nMondays."),
                line("thought", "Woman", "Get a life."),
            ],
        ),
        Panel(action="", lines=[]),
        Panel(action="He falls.", lines=[line("sound", "", "Thud")]),
    ]
    assert render_script(panels) == (
        "Caption: Later\nMan: I hate Mondays.\nWoman, thinking: Get a life.\n\n"
        "(He falls.)\nSound: Thud"
    )


def test_schema_satisfies_strict_mode() -> None:
    schema = transcript_schema()
    for part in [schema, *schema["$defs"].values()]:
        assert part["additionalProperties"] is False
        assert set(part["required"]) == set(part["properties"])


def test_split_tall_cuts_in_the_gutters_and_loses_nothing() -> None:
    image = Image.new("RGB", (300, 3000), "white")
    draw = ImageDraw.Draw(image)
    for top in range(0, 3000, 500):
        for y in range(top + 10, top + 490, 4):
            draw.line([(20, y), (150, y + 3)], fill="black", width=2)
    pieces = split_tall(image)
    assert sum(piece.height for piece in pieces) == 3000
    assert max(piece.height for piece in pieces) <= MAX_HEIGHT
    cut = pieces[0].height
    assert min(cut % 500, 500 - cut % 500) <= 15


def test_split_tall_leaves_normal_comics_whole() -> None:
    assert len(split_tall(Image.new("RGB", (600, MAX_HEIGHT)))) == 1


@pytest.mark.asyncio
async def test_run_saves_and_resumes(tmp_path: Path) -> None:
    calls = 0

    def handler(request: httpx2.Request) -> httpx2.Response:
        nonlocal calls
        calls += 1
        return httpx2.Response(200, json=reply())

    output = tmp_path / "t.jsonl"
    comics = make_comics(tmp_path, ["a", "b"])
    report = await transcriber(handler).run(comics, output, max_cost=1)
    assert (report.done, report.cost_usd) == (2, pytest.approx(0.02))
    assert load_records(output)["a"].transcript == Transcript.model_validate(ANSWER)

    # A half-written line from a killed run costs one comic, not the file.
    lines = output.read_bytes().splitlines(keepends=True)
    output.write_bytes(lines[0] + lines[1][:50])
    report = await transcriber(handler).run(comics, output, max_cost=1)
    assert (report.done, calls) == (1, 3)
    assert set(load_records(output)) == {"a", "b"}


@pytest.mark.asyncio
async def test_run_redoes_a_comic_when_its_votey_arrives(tmp_path: Path) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json=reply())

    output = tmp_path / "t.jsonl"
    await transcriber(handler).run(make_comics(tmp_path, ["a"]), output, max_cost=1)
    comics = make_comics(tmp_path, ["a"], votey=True)
    report = await transcriber(handler).run(comics, output, max_cost=1)
    assert report.done == 1
    assert load_records(output)["a"].has_votey


@pytest.mark.asyncio
async def test_run_stops_at_the_budget(tmp_path: Path) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json=reply(cost=0.5))

    comics = make_comics(tmp_path, list("abcdef"))
    report = await transcriber(handler).run(
        comics, tmp_path / "t.jsonl", max_cost=1, concurrency=1
    )
    assert set(load_records(tmp_path / "t.jsonl")) == {"a", "b"}
    assert report.stopped and "budget" in report.stopped


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "answer",
    [
        reply(finish="length"),
        reply(answer={"panels": []}),
        reply(answer={**ANSWER, "panels": []}),
    ],
)
async def test_unusable_answers_are_reported_not_saved(
    tmp_path: Path, answer: dict
) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json=answer)

    output = tmp_path / "t.jsonl"
    report = await transcriber(handler).run(
        make_comics(tmp_path, ["a"]), output, max_cost=1
    )
    assert report.failed == ["a"]
    assert report.cost_usd == pytest.approx(0.01)
    assert not output.exists()
    assert json.loads(raw_path(output).read_text())["response"] == answer


@pytest.mark.asyncio
async def test_one_unreadable_image_does_not_stop_a_run(tmp_path: Path) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json=reply())

    comics = make_comics(tmp_path, ["a", "b"])
    comics[0].main.write_bytes(b"not an image")
    report = await transcriber(handler).run(comics, tmp_path / "t.jsonl", max_cost=1)
    assert (report.done, report.failed) == (1, ["a"])


@pytest.mark.asyncio
async def test_run_stops_when_the_key_is_refused(tmp_path: Path) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(402, text="limit")

    report = await transcriber(handler).run(
        make_comics(tmp_path, ["a", "b"]), tmp_path / "t.jsonl", max_cost=1
    )
    assert report.stopped and "refused" in report.stopped
    assert not report.failed


def test_a_run_never_mixes_settings_or_loses_its_inputs(tmp_path: Path) -> None:
    table = tmp_path / "comics.csv"
    table.write_bytes(b"slug\na\n")
    path = open_run(tmp_path, "base", "m/one", "high", table)
    manifest = (path.parent / "manifest.json").read_bytes()
    assert "movie script" in json.loads(manifest)["prompt"]

    table.write_bytes(b"slug\na\nb\n")
    assert open_run(tmp_path, "base", "m/one", "high", table) == path
    assert (path.parent / "manifest.json").read_bytes() == manifest
    assert (path.parent / "comics.csv").read_bytes() == b"slug\na\n"
    with pytest.raises(ValueError, match="new run name"):
        open_run(tmp_path, "base", "m/two", "high", table)

    path.write_text("")
    path.chmod(0o444)
    with pytest.raises(ValueError, match="read-only"):
        open_run(tmp_path, "base", "m/one", "high", table)
    path.chmod(0o644)
