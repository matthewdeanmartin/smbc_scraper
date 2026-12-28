"""Score transcript files against the hand-checked answer key.

    uv run smbc-scrape --output-dir bench/out transcribe --model M --effort E \\
        --max-cost 0.5 --slugs-file bench/slugs.txt
    uv run python bench/score.py bench/out/transcripts/*.jsonl

key.json says who speaks each line of 20 comics, checked by eye. Models name
characters freely, so each comic has a pattern per person, tried on the name the
model chose and then on its description of that character.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from smbc_scraper.transcripts import (
    Transcript,
    TranscriptRecord,
    load_records,
    spoken_text,
)

KEY: dict[str, Any] = json.loads(
    Path(__file__).with_name("key.json").read_text(encoding="utf-8")
)


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", re.sub(r"['’]", "", text.lower()))


def plain(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


def identify(speaker: str, transcript: Transcript, people: dict[str, str]) -> str:
    look = " ".join(c.look for c in transcript.characters if c.name == speaker)
    candidates = [
        [who for who, pattern in people.items() if re.search(pattern, text, re.I)]
        for text in (speaker, look)
    ]
    for found in candidates:
        if len(found) == 1:
            return found[0]
    # Still ambiguous, like "Future Bob": key.json lists the more specific one first.
    for found in candidates:
        if found:
            return found[0]
    return f"?{speaker}"


def score(record: TranscriptRecord) -> tuple[list[str], int, int, int]:
    """Return wrong-speaker notes, lines not found, words missed, words invented."""
    key = KEY[record.slug]
    transcript = record.transcript
    spoken = [
        (plain(line.text), line.speaker)
        for panel in transcript.panels
        for line in panel.lines
        if line.kind in {"speech", "thought"}
    ]
    wrong, lost = [], 0
    for line in key["lines"]:
        speaker = next((s for t, s in spoken if t.startswith(line["starts"])), None)
        if speaker is None:
            lost += 1
        elif (who := identify(speaker, transcript, key["people"])) != line["who"]:
            wrong.append(f"{record.slug}: {line['starts']!r} {line['who']} -> {who}")
    expected = Counter(key["words"])
    got = Counter(words(spoken_text(transcript.panels)))
    return wrong, lost, (expected - got).total(), (got - expected).total()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path, nargs="+")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()
    print(
        f"{'model':44}{'done':>5}{'wrong':>6}{'lost':>5}{'miss%':>7}{'extra%':>7}{'$/1000':>8}"
    )
    for path in args.files:
        records = [r for s, r in load_records(path).items() if s in KEY]
        if not records:
            continue
        results = [score(record) for record in records]
        total = sum(sum(KEY[r.slug]["words"].values()) for r in records)
        wrong = [note for result in results for note in result[0]]
        cost = sum(r.cost_usd or 0 for r in records) / len(records) * 1000
        print(
            f"{path.stem:44}{len(records):5}{len(wrong):6}"
            f"{sum(r[1] for r in results):5}"
            f"{sum(r[2] for r in results) / total:7.1%}"
            f"{sum(r[3] for r in results) / total:7.1%}{cost:8.2f}"
        )
        if args.verbose:
            print("\n".join(f"    {note}" for note in wrong))


if __name__ == "__main__":
    main()
