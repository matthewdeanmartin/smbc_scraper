"""The transcript of one comic, and the JSONL files transcripts are kept in.

A comic is stored once as structured data. The three reading styles come from it:

* script       - ``render_script``: who says what, panel by panel
* description  - ``Transcript.description``: what the pictures look like
* explanation  - ``Transcript.explanation``: why it is funny
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Literal, Optional

from loguru import logger
from pydantic import BaseModel, ConfigDict, Field, ValidationError


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Character(_Strict):
    name: str = Field(
        description="Short label used for this character in every panel, in title case."
    )
    look: str = Field(description="How to recognise them: hair, clothes, build.")


class Line(_Strict):
    kind: Literal["speech", "thought", "caption", "sign", "sound"] = Field(
        description=(
            "speech/thought: balloon. caption: narration or title. "
            "sign: lettering on objects, screens, charts. sound: sound effect."
        )
    )
    speaker: str = Field(
        description=(
            "Character name for speech and thought; the object for a sign; "
            "empty for captions and sounds."
        )
    )
    text: str = Field(description="Exact words, in normal sentence case.")


class Panel(_Strict):
    action: str = Field(
        description=(
            "Stage direction: only what a listener needs to follow the joke. "
            "Empty when the dialogue is enough."
        )
    )
    lines: list[Line]


class Transcript(_Strict):
    characters: list[Character]
    panels: list[Panel]
    votey_panels: list[Panel] = Field(
        description="The bonus panel. Empty if none was given."
    )
    description: str
    explanation: str
    uncertain: list[str] = Field(
        description="Anything unreadable or ambiguous, including doubtful speakers."
    )


class TranscriptRecord(BaseModel):
    """One JSONL line: a transcript and where it came from."""

    slug: str
    model: str
    effort: str
    prompt_version: str
    created_at: datetime
    has_votey: bool
    cost_usd: Optional[float] = None
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    reasoning_tokens: Optional[int] = None
    # What answered, and exactly which images it saw.
    response_id: Optional[str] = None
    provider: Optional[str] = None
    main_sha256: Optional[str] = None
    votey_sha256: Optional[str] = None
    transcript: Transcript


def render_panel(panel: Panel) -> str:
    """Render one panel as movie-script text."""
    parts = [f"({panel.action.strip()})"] if panel.action.strip() else []
    for line in panel.lines:
        text = " ".join(line.text.split())
        speaker = line.speaker.strip()
        if line.kind == "caption":
            parts.append(f"Caption: {text}")
        elif line.kind == "sound":
            parts.append(f"Sound: {text}")
        elif line.kind == "sign":
            parts.append(f"{speaker or 'Sign'} reads: {text}")
        elif line.kind == "thought":
            parts.append(f"{speaker or 'Someone'}, thinking: {text}")
        else:
            parts.append(f"{speaker or 'Someone'}: {text}")
    return "\n".join(parts)


def render_script(panels: list[Panel]) -> str:
    return "\n\n".join(filter(None, map(render_panel, panels)))


def spoken_text(panels: list[Panel]) -> str:
    """Only the words printed in the comic, without speakers or directions."""
    return "\n".join(line.text for panel in panels for line in panel.lines)


def load_records(path: Path) -> dict[str, TranscriptRecord]:
    """Load records by slug. A later line for the same comic wins."""
    records: dict[str, TranscriptRecord] = {}
    if not path.exists():
        return records
    with path.open(encoding="utf-8") as handle:
        for number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                record = TranscriptRecord.model_validate_json(line)
            except ValidationError:
                # An interrupted append can leave one partial line behind.
                logger.warning(f"Skipping unreadable line {number} of {path}")
                continue
            records[record.slug] = record
    return records


def append_record(path: Path, record: TranscriptRecord) -> None:
    append_json(path, record.model_dump(mode="json"))


def append_json(path: Path, value: Any) -> None:
    """Add one JSON line. Nothing already in the file is ever changed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(value, ensure_ascii=False)
    with path.open("a+b") as handle:
        # Start on a fresh line even if the previous run died mid-write.
        if handle.tell():
            handle.seek(-1, 2)
            if handle.read(1) != b"\n":
                handle.write(b"\n")
        handle.write(line.encode("utf-8") + b"\n")
