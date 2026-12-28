from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd
import pytest
from PIL import Image

from smbc_scraper.dataset import build_dataset
from smbc_scraper.export import save_comics
from smbc_scraper.models import ComicRow
from smbc_scraper.transcribe import open_run
from smbc_scraper.transcripts import (
    Character,
    Line,
    Panel,
    Transcript,
    TranscriptRecord,
    append_record,
)


def record(slug: str, second_speaker: str = "Woman") -> TranscriptRecord:
    lines = [
        Line(kind="speech", speaker="Man", text="I hate Mondays."),
        Line(kind="speech", speaker=second_speaker, text="Get a life."),
        Line(kind="speech", speaker="Woman", text="Really."),
    ]
    return TranscriptRecord(
        slug=slug,
        model="m",
        effort="high",
        prompt_version="p",
        created_at=datetime.now(timezone.utc),
        has_votey=False,
        completion_tokens=100,
        reasoning_tokens=60,
        transcript=Transcript(
            characters=[
                Character(name="Man", look="Tall, red hat"),
                Character(name="Woman", look="Short, red hat"),
            ],
            panels=[Panel(action="", lines=lines)],
            votey_panels=[],
            description="Two silhouettes.",
            explanation="Mondays.",
            uncertain=["The tail of the second balloon is unclear."],
        ),
    )


def test_dataset_tables_join_on_slug(tmp_path: Path) -> None:
    rows = [
        ComicRow(
            url=f"https://x.test/{slug}",
            slug=slug,
            date=date(2024, 1, day),
            page_title="A Title",
            source="smbc",
        )
        for day, slug in enumerate(["a", "b"], start=1)
    ]
    out, data = tmp_path / "out", tmp_path / "data"
    save_comics(rows, out, "comics", ["csv"])
    (data / "images").mkdir(parents=True)
    for slug in ("a", "b"):
        Image.new("RGB", (40, 80), "black").save(data / "images" / f"{slug}-main.png")
    for run, speaker in (("base", "Woman"), ("ref", "Man")):
        path = open_run(out, run, "m", "high", out / "comics.csv")
        append_record(path, record("a", speaker))

    build_dataset(out, data, "base", ["ref"])
    folder = out / "datasets" / "base"
    comics, lines, features, agreement = (
        pd.read_parquet(folder / f"{name}.parquet").set_index("slug")
        for name in ("comics", "lines", "features", "agreement")
    )
    assert comics.loc["a", "script"].startswith("Man: I hate Mondays.")
    assert list(comics.index) == ["a", "b"]
    assert len(lines) == 3
    assert features.loc["a", "img_black"] == 1
    assert features.loc["a", "img_aspect"] == 2
    assert features.loc["a", "t_speaker_doubts"] == 1
    assert features.loc["a", "t_silhouette"] == 1
    assert features.loc["a", "t_answer_tokens"] == 40
    assert agreement.loc["a", "conflicts"] == 1
    summary = json.loads((folder / "dataset.json").read_text())
    assert summary["comics_without_transcript"] == ["b"]


def test_dataset_refuses_an_empty_run(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="No transcripts"):
        build_dataset(tmp_path, tmp_path, "nope", [])
