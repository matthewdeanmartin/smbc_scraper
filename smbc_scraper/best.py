"""The best transcript of each comic, across runs.

Runs are never edited. ``best.json`` ranks them instead: a comic comes from the last
listed run that has it, so a better run improves the dataset without touching older ones.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from smbc_scraper.transcribe import run_path
from smbc_scraper.transcripts import TranscriptRecord, load_records

BEST_FILE = Path("best.json")


@dataclass(frozen=True)
class Best:
    run: str
    record: TranscriptRecord


def ranked_runs(best_file: Path = BEST_FILE) -> list[str]:
    """Run names from least to most trusted."""
    runs = [entry["run"] for entry in json.loads(best_file.read_text("utf-8"))["runs"]]
    if repeated := [run for run, count in Counter(runs).items() if count > 1]:
        raise ValueError(f"{best_file} lists runs twice: {repeated}")
    return runs


def load_best(output_dir: Path, best_file: Path = BEST_FILE) -> dict[str, Best]:
    best: dict[str, Best] = {}
    for run in ranked_runs(best_file):
        path = run_path(output_dir, run)
        if not path.exists():
            raise ValueError(f"{best_file} lists run {run!r}, but {path} is missing.")
        for slug, record in load_records(path).items():
            best[slug] = Best(run, record)
    return best
