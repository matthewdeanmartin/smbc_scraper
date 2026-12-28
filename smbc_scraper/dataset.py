"""Flat tables for data science, built from the comics table and named runs.

* comics      one row per comic: metadata, the three reading styles, and cost
* lines       one row per line of text, with its panel and speaker
* features    one row per comic, all numeric: the input for a model
* agreement   one row per comic and compared run: who-said-what conflicts

Every table joins on ``slug``. See docs/dataset.md for the columns.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterable
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from loguru import logger

from smbc_scraper.agreement import compare_speakers
from smbc_scraper.best import BEST_FILE, load_best
from smbc_scraper.core.files import index_images, write_bytes_atomic
from smbc_scraper.export import load_comics
from smbc_scraper.images import load_flat
from smbc_scraper.models import ComicRow
from smbc_scraper.transcribe import MANIFEST, run_path
from smbc_scraper.transcripts import (
    Panel,
    TranscriptRecord,
    load_records,
    render_script,
)

SPEAKER_DOUBT = re.compile(r"speaker|tail|assign|attribut", re.IGNORECASE)
SILHOUETTE = re.compile(r"silhouette", re.IGNORECASE)
BEST = "best"
COMICS = "smbc_ground_truth"
LOOKS = re.compile(r"\w+")


def image_features(path: Path) -> dict[str, float]:
    """Measure what can be known before any model sees the comic."""
    flat = load_flat(path)
    pixels = np.asarray(flat, dtype=np.int16)
    gray = pixels.mean(axis=2)
    step = np.abs(np.diff(gray, axis=1)) > 60
    return {
        "img_width": flat.width,
        "img_height": flat.height,
        "img_aspect": round(flat.height / flat.width, 4),
        "img_kilobytes": round(path.stat().st_size / 1024, 1),
        "img_black": round(float((gray < 24).mean()), 4),
        "img_white": round(float((gray > 247).mean()), 4),
        "img_color": round(
            float((pixels.max(axis=2) - pixels.min(axis=2)).mean() / 255), 4
        ),
        "img_edges": round(float(step.mean()), 4),
    }


def transcript_features(record: TranscriptRecord) -> dict[str, float]:
    """Measure the transcript. Every name starts with ``t_``."""
    transcript = record.transcript
    lines = [line for panel in transcript.panels for line in panel.lines]
    spoken = [line for line in lines if line.kind in {"speech", "thought"}]
    speakers = [line.speaker.strip().lower() for line in spoken]
    kinds = Counter(line.kind for line in lines)
    per_panel = [
        sum(line.kind in {"speech", "thought"} for line in panel.lines)
        for panel in transcript.panels
    ]
    speakers_per_panel = [
        len({line.speaker for line in p.lines if line.kind in {"speech", "thought"}})
        for p in transcript.panels
    ]
    looks = [set(LOOKS.findall(c.look.lower())) for c in transcript.characters]
    alike = [
        len(a & b) / len(a | b)
        for i, a in enumerate(looks)
        for b in looks[i + 1 :]
        if a | b
    ]
    prose = " ".join([transcript.description, *(p.action for p in transcript.panels)])
    doubts = [note for note in transcript.uncertain if SPEAKER_DOUBT.search(note)]
    return {
        "t_panels": len(transcript.panels),
        "t_characters": len(transcript.characters),
        "t_speakers": len(set(speakers)),
        "t_spoken_lines": len(spoken),
        "t_captions": kinds["caption"],
        "t_signs": kinds["sign"],
        "t_sounds": kinds["sound"],
        "t_words": sum(len(line.text.split()) for line in lines),
        "t_action_words": sum(len(p.action.split()) for p in transcript.panels),
        "t_speaker_changes": sum(a != b for a, b in zip(speakers, speakers[1:])),
        "t_max_lines_in_panel": max(per_panel, default=0),
        "t_multi_balloon_panels": sum(n > 1 for n in per_panel),
        "t_multi_speaker_panels": sum(n > 1 for n in speakers_per_panel),
        "t_look_similarity": round(max(alike, default=0.0), 4),
        "t_silhouette": int(bool(SILHOUETTE.search(prose))),
        "t_uncertain": len(transcript.uncertain),
        "t_speaker_doubts": len(doubts),
        "t_reasoning_tokens": record.reasoning_tokens or 0,
        "t_answer_tokens": (record.completion_tokens or 0)
        - (record.reasoning_tokens or 0),
    }


def real_hover_text(row: ComicRow) -> str:
    """Hover text, unless it only repeats the title or date, as on early comics."""
    hover = (row.hover_text or "").strip()
    return "" if hover in {row.page_title, str(row.date)} else hover


def _comic_row(
    row: ComicRow, record: TranscriptRecord | None, run: str | None
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "slug": row.slug,
        "date": pd.Timestamp(row.date) if row.date else pd.NaT,
        "title": row.page_title,
        "url": row.url,
        "hover_text": real_hover_text(row),
    }
    if record:
        t = record.transcript
        out |= {
            "script": render_script(t.panels),
            "votey_script": render_script(t.votey_panels),
            "description": t.description,
            "explanation": t.explanation,
            "uncertain": "\n".join(t.uncertain),
            "has_votey": record.has_votey,
            "run": run,
            "model": record.model,
            "cost_usd": record.cost_usd,
        }
    return out


def _line_rows(record: TranscriptRecord) -> Iterable[dict[str, Any]]:
    order = 0
    parts: list[tuple[str, list[Panel]]] = [
        ("main", record.transcript.panels),
        ("votey", record.transcript.votey_panels),
    ]
    for part, panels in parts:
        for number, panel in enumerate(panels, start=1):
            for line in panel.lines:
                order += 1
                yield {
                    "slug": record.slug,
                    "line": order,
                    "part": part,
                    "panel": number,
                    "kind": line.kind,
                    "speaker": line.speaker,
                    "text": line.text,
                }


def _write(table: pd.DataFrame, folder: Path, name: str) -> None:
    csv = table.to_csv(index=False, lineterminator="\n")
    write_bytes_atomic(folder / f"{name}.csv", csv.encode("utf-8"))
    table.to_parquet(folder / f"{name}.parquet", index=False)


def build_dataset(
    output_dir: Path, data_dir: Path, run: str, compare: list[str]
) -> dict[str, pd.DataFrame]:
    """Build and write every table for ``run`` into out/datasets/<run>."""
    if run == BEST:
        best = load_best(output_dir)
        records = {slug: item.record for slug, item in best.items()}
        source = {slug: item.run for slug, item in best.items()}
        rows = load_comics(output_dir / f"{COMICS}.csv")
        origin = json.loads(BEST_FILE.read_text("utf-8"))
    else:
        path = run_path(output_dir, run)
        records = load_records(path)
        if not records:
            raise ValueError(f"No transcripts in {path}")
        source = dict.fromkeys(records, run)
        rows = load_comics(path.parent / "comics.csv")
        origin = json.loads((path.parent / MANIFEST).read_text("utf-8"))
    images = index_images(data_dir)
    have = [row for row in rows if (row.slug, "main") in images]

    logger.info(f"Measuring {len(have)} images")
    with ProcessPoolExecutor() as pool:
        measured = pool.map(
            image_features, [images[row.slug, "main"] for row in have], chunksize=32
        )
        features = []
        for row, image in zip(have, measured, strict=True):
            feature: dict[str, Any] = {
                "slug": row.slug,
                "year": row.date.year if row.date else None,
                "weekday": row.date.weekday() if row.date else None,
                "title_words": len((row.page_title or "").split()),
                "hover_words": len(real_hover_text(row).split()),
                "has_votey": int((row.slug, "votey") in images),
                **image,
            }
            if row.slug in records:
                feature |= transcript_features(records[row.slug])
            features.append(feature)

    agreement = []
    for other in compare:
        others = load_records(run_path(output_dir, other))
        if not others:
            raise ValueError(f"No transcripts for run {other!r}")
        for slug in sorted(records.keys() & others.keys()):
            result = compare_speakers(records[slug].transcript, others[slug].transcript)
            agreement.append(
                {
                    "slug": slug,
                    "other_run": other,
                    "lines": result.lines,
                    "conflicts": result.conflicts,
                    "unmatched": result.unmatched,
                }
            )

    tables = {
        "comics": pd.DataFrame(
            [_comic_row(r, records.get(r.slug), source.get(r.slug)) for r in rows]
        ),
        "lines": pd.DataFrame(
            line
            for row in rows
            if row.slug in records
            for line in _line_rows(records[row.slug])
        ),
        "features": pd.DataFrame(features),
    }
    if agreement:
        tables["agreement"] = pd.DataFrame(agreement)

    folder = output_dir / "datasets" / run
    for name, table in tables.items():
        _write(table, folder, name)
    summary = {
        "run": run,
        "built_at": datetime.now(timezone.utc).isoformat(),
        "source": origin,
        "compared_with": compare,
        "rows": {name: len(table) for name, table in tables.items()},
        "comics_without_transcript": sorted(
            row.slug for row in rows if row.slug not in records
        ),
    }
    write_bytes_atomic(
        folder / "dataset.json",
        json.dumps(summary, indent=2, ensure_ascii=False).encode("utf-8"),
    )
    return tables
