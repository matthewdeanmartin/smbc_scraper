"""Turn comic images into transcripts with a vision model on OpenRouter."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import httpx2
from loguru import logger
from pydantic import ValidationError
from rich.progress import Progress
from tenacity import (
    AsyncRetrying,
    retry_if_exception,
    stop_after_attempt,
    wait_random_exponential,
)

from smbc_scraper.core.files import index_images, write_bytes_atomic
from smbc_scraper.images import data_url, load_pieces
from smbc_scraper.models import ComicRow
from smbc_scraper.transcripts import (
    Transcript,
    TranscriptRecord,
    append_json,
    append_record,
    load_records,
)

# See docs/comics_bench.md for how these were chosen.
DEFAULT_MODEL = "meta/muse-ember-1.1"
DEFAULT_EFFORT = "high"
# Generous, because running out mid-comic wastes the whole call.
MAX_TOKENS = 16_000
MAX_CONSECUTIVE_FAILURES = 10
MANIFEST = "manifest.json"

PROMPT = """\
You are transcribing a Saturday Morning Breakfast Cereal comic for blind readers. \
They will hear your transcript read aloud and should get the joke at the same moment \
a sighted reader would.

The images are labelled. A tall comic is cut into pieces, to be read as one. Most \
comics also come with a bonus panel ("votey"), shown after the comic and usually a \
second punchline. You also get the title and hover text for context. They aren't printed \
in the comic, so never put them in the panels.

characters: Identify everyone first, then use the same name for them throughout, \
including in the bonus panel. Use the name or role the comic itself gives ("Bob", "Mom", \
"Professor"). Otherwise use the plainest label that tells them apart ("Man", "Woman", \
"Bald Man"). Don't name a character after something that only the punchline reveals.

panels: Go left to right, then top to bottom. For each balloon, follow its tail to the \
mouth it points at before choosing the speaker. The nearest or largest face is often \
the listener. Off-panel tails belong to whoever is speaking from there. Connected \
balloons share a speaker. Copy the words exactly, including odd grammar and swearing, but \
write them in normal sentence case instead of the comic's all capitals. These comics are \
full of puns and invented words, so read letter by letter and never correct a spelling: \
if it says "exspired", write "exspired", not "expired". \
Join words split across lines. Leave out signatures, URLs and Patreon credits.

action: Write like a movie script. Include an action, expression, or visual gag only if \
a listener would miss something without it. Never repeat the dialogue, never explain the \
joke, and never give away a later panel. Most panels of people talking need none, except \
to set the scene at the start. If the joke is in the picture, a chart or a diagram, \
describe that fully and precisely here, including labels and values.

votey_panels: The same, for the bonus panel. Empty if there is none.

description: For someone who wants to know what it looks like. In plain prose, cover the \
setting, the people, their clothes and expressions, the layout, and how things change \
between panels. Don't quote the dialogue again.

explanation: For someone who heard the script and still doesn't get it. In two to four \
sentences, say why it is funny, and explain any science, philosophy, history or pop \
culture it relies on. Cover the bonus panel too if there is one. Be direct, and if you \
aren't sure what the joke is, say so.

uncertain: List anything you couldn't read or couldn't assign with confidence.
"""


def transcript_schema() -> dict[str, Any]:
    return Transcript.model_json_schema()


PROMPT_VERSION = hashlib.sha256(
    (PROMPT + json.dumps(transcript_schema(), sort_keys=True)).encode()
).hexdigest()[:10]


class OutOfCreditError(RuntimeError):
    """OpenRouter refused the call because of the key's or account's limit."""


@dataclass(frozen=True)
class Comic:
    row: ComicRow
    main: Path
    votey: Optional[Path]


@dataclass
class RunReport:
    done: int = 0
    failed: list[str] = field(default_factory=list)
    cost_usd: float = 0.0
    stopped: Optional[str] = None


def get_api_key() -> str:
    if key := os.getenv("OPENROUTER_API_KEY", "").strip():
        return key
    raise ValueError("Set the OPENROUTER_API_KEY environment variable first.")


def transcripts_path(output_dir: Path, model: str, effort: str) -> Path:
    """One file per model and effort, so experiments never mix."""
    name = f"{model.replace('/', '_').replace(':', '_')}-{effort}.jsonl"
    return output_dir / "transcripts" / name


def raw_path(output_path: Path) -> Path:
    """Where the unprocessed API answers for a transcripts file are kept."""
    return output_path.parent / "raw" / output_path.name


def run_path(output_dir: Path, run: str) -> Path:
    return output_dir / "runs" / run / "transcripts.jsonl"


def open_run(
    output_dir: Path, run: str, model: str, effort: str, comics_csv: Path
) -> Path:
    """Start or continue a named run, and return its transcripts file.

    A run has one model, effort and prompt from start to finish. Its manifest and a
    copy of the comics table are written once and never replaced.
    """
    path = run_path(output_dir, run)
    manifest_path = path.parent / MANIFEST
    if path.exists() and not os.access(path, os.W_OK):
        # Check before spending: answers that can't be saved are still charged for.
        raise ValueError(f"Run {run!r} is finished and read-only. Use a new run name.")
    settings = {"model": model, "effort": effort, "prompt_version": PROMPT_VERSION}
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if changed := {k: manifest[k] for k in settings if manifest[k] != settings[k]}:
            raise ValueError(
                f"Run {run!r} was started with {changed}, not {settings}. "
                "Use a new run name."
            )
        return path
    comics = comics_csv.read_bytes()
    write_bytes_atomic(path.parent / "comics.csv", comics)
    manifest = {
        "run": run,
        **settings,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "comics_sha256": hashlib.sha256(comics).hexdigest(),
        "max_tokens": MAX_TOKENS,
        "prompt": PROMPT,
        "schema": transcript_schema(),
    }
    write_bytes_atomic(
        manifest_path,
        json.dumps(manifest, indent=2, ensure_ascii=False).encode("utf-8"),
    )
    return path


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def find_comics(rows: list[ComicRow], data_dir: Path) -> list[Comic]:
    """Pair each comic with its images, skipping any without a main image."""
    images = index_images(data_dir)
    return [
        Comic(row, images[row.slug, "main"], images.get((row.slug, "votey")))
        for row in rows
        if (row.slug, "main") in images
    ]


def _image_parts(label: str, path: Path) -> list[dict[str, Any]]:
    pieces = load_pieces(path)
    parts: list[dict[str, Any]] = []
    for number, piece in enumerate(pieces, start=1):
        text = f"{label}:"
        if len(pieces) > 1:
            text = f"{label}, piece {number} of {len(pieces)}, top to bottom:"
        parts.append({"type": "text", "text": text})
        parts.append(
            {
                "type": "image_url",
                "image_url": {"url": data_url(piece), "detail": "high"},
            }
        )
    return parts


def build_request(comic: Comic, model: str, effort: str) -> dict[str, Any]:
    context = f"Title: {comic.row.page_title}"
    if comic.row.hover_text:
        context += f"\nHover text: {comic.row.hover_text}"
    content: list[dict[str, Any]] = [{"type": "text", "text": context}]
    content += _image_parts("Comic", comic.main)
    if comic.votey:
        content += _image_parts("Bonus panel", comic.votey)
    return {
        "model": model,
        "max_tokens": MAX_TOKENS,
        "reasoning": {"effort": effort},
        "usage": {"include": True},
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "transcript",
                "strict": True,
                "schema": transcript_schema(),
            },
        },
        "messages": [
            {"role": "system", "content": PROMPT},
            {"role": "user", "content": content},
        ],
    }


def _is_transient(exc: BaseException) -> bool:
    if isinstance(exc, httpx2.HTTPStatusError):
        return exc.response.status_code in {408, 429} or (
            exc.response.status_code >= 500
        )
    return isinstance(exc, httpx2.TransportError)


class Transcriber:
    def __init__(
        self,
        client: httpx2.AsyncClient,
        model: str = DEFAULT_MODEL,
        effort: str = DEFAULT_EFFORT,
    ):
        self.client = client
        self.model = model
        self.effort = effort

    async def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(5),
            wait=wait_random_exponential(multiplier=2, max=60),
            retry=retry_if_exception(_is_transient),
            reraise=True,
        ):
            with attempt:
                response = await self.client.post("/chat/completions", json=payload)
                if response.status_code in {401, 402, 403}:
                    raise OutOfCreditError(response.text[:300])
                if response.status_code == 400:
                    raise ValueError(response.text[:500])
                response.raise_for_status()
                return response.json()
        raise AssertionError("unreachable")

    async def transcribe(
        self, comic: Comic, raw_file: Optional[Path] = None
    ) -> tuple[Optional[TranscriptRecord], float]:
        """Return the record, or None if the answer was unusable, and its cost."""
        payload = await asyncio.to_thread(build_request, comic, self.model, self.effort)
        data = await self._post(payload)
        if raw_file:
            # Kept even when unusable: it was paid for, and shows what went wrong.
            append_json(raw_file, {"slug": comic.row.slug, "response": data})
        usage = data.get("usage") or {}
        cost = float(usage.get("cost") or 0)
        choice = (data.get("choices") or [{}])[0]
        slug = comic.row.slug
        if choice.get("finish_reason") != "stop":
            reason = choice.get("finish_reason") or data.get("error")
            logger.warning(f"{slug}: unusable answer, finish reason {reason}")
            return None, cost
        try:
            transcript = Transcript.model_validate_json(
                choice["message"].get("content") or ""
            )
        except ValidationError as exc:
            logger.warning(f"{slug}: answer does not fit the schema: {exc}")
            return None, cost
        if not transcript.panels or not transcript.description.strip():
            logger.warning(f"{slug}: empty transcript")
            return None, cost
        record = TranscriptRecord(
            slug=slug,
            model=self.model,
            effort=self.effort,
            prompt_version=PROMPT_VERSION,
            created_at=datetime.now(timezone.utc),
            has_votey=comic.votey is not None,
            cost_usd=cost,
            prompt_tokens=usage.get("prompt_tokens"),
            completion_tokens=usage.get("completion_tokens"),
            reasoning_tokens=(usage.get("completion_tokens_details") or {}).get(
                "reasoning_tokens"
            ),
            response_id=data.get("id"),
            provider=data.get("provider"),
            main_sha256=_sha256(comic.main),
            votey_sha256=_sha256(comic.votey) if comic.votey else None,
            transcript=transcript,
        )
        return record, cost

    async def run(
        self,
        comics: list[Comic],
        output_path: Path,
        max_cost: float,
        concurrency: int = 8,
        redo: bool = False,
    ) -> RunReport:
        """Transcribe comics not in ``output_path`` yet, saving each as it arrives.

        Stops starting new comics once ``max_cost`` dollars are spent; calls
        already in flight still finish.
        """
        done = {} if redo else load_records(output_path)
        # A bonus panel downloaded after the first pass makes the old record stale.
        pending = [
            comic
            for comic in comics
            if comic.row.slug not in done
            or (comic.votey is not None and not done[comic.row.slug].has_votey)
        ]
        report = RunReport()
        semaphore = asyncio.Semaphore(concurrency)
        consecutive = 0

        async def work(comic: Comic) -> None:
            nonlocal consecutive
            async with semaphore:
                if report.stopped is None and report.cost_usd >= max_cost:
                    report.stopped = f"reached the ${max_cost:.2f} budget"
                if report.stopped:
                    return
                try:
                    record, cost = await self.transcribe(comic, raw_path(output_path))
                except OutOfCreditError as exc:
                    report.stopped = f"OpenRouter refused the key: {exc}"
                    return
                except (httpx2.HTTPError, ValueError, OSError) as exc:
                    logger.warning(f"{comic.row.slug}: {exc}")
                    record, cost = None, 0.0
                report.cost_usd += cost
                if record is None:
                    report.failed.append(comic.row.slug)
                    consecutive += 1
                    if consecutive >= max(MAX_CONSECUTIVE_FAILURES, concurrency):
                        report.stopped = f"{consecutive} failures in a row"
                    return
                consecutive = 0
                append_record(output_path, record)
                report.done += 1

        with Progress() as progress:
            task = progress.add_task(f"[cyan]{self.model}", total=len(pending))

            async def tracked(comic: Comic) -> None:
                await work(comic)
                progress.update(
                    task,
                    advance=1,
                    description=f"[cyan]{self.model} ${report.cost_usd:.2f}",
                )

            # gather starts jobs in order, so a budget is spent on the first ones.
            await asyncio.gather(*(tracked(comic) for comic in pending))
        return report


def openrouter_client(api_key: str) -> httpx2.AsyncClient:
    return httpx2.AsyncClient(
        base_url="https://openrouter.ai/api/v1",
        headers={"Authorization": f"Bearer {api_key}"},
        timeout=300.0,
    )
