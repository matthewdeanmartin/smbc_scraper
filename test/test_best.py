from __future__ import annotations

import json
from pathlib import Path

import pytest

from smbc_scraper.best import load_best
from smbc_scraper.transcribe import run_path
from smbc_scraper.transcripts import append_record

from .test_dataset import record


def ranking(folder: Path, *runs: str) -> Path:
    path = folder / "best.json"
    path.write_text(json.dumps({"runs": [{"run": run, "why": ""} for run in runs]}))
    return path


def test_the_last_run_that_has_a_comic_wins(tmp_path: Path) -> None:
    for run, slugs in {"base": ["a", "b"], "better": ["b"]}.items():
        for slug in slugs:
            append_record(run_path(tmp_path, run), record(slug, "Man"))
    best = load_best(tmp_path, ranking(tmp_path, "base", "better"))
    assert {slug: item.run for slug, item in best.items()} == {
        "a": "base",
        "b": "better",
    }


def test_a_missing_or_repeated_run_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="missing"):
        load_best(tmp_path, ranking(tmp_path, "gone"))
    with pytest.raises(ValueError, match="twice"):
        load_best(tmp_path, ranking(tmp_path, "x", "x"))


def test_the_real_ranking_is_valid() -> None:
    from smbc_scraper.best import ranked_runs

    assert ranked_runs()[0] == "2026-12-baseline"
