"""How much do two transcripts of one comic disagree about who says what?

Models name characters freely ("Dad", "Older Man"), so names can't be compared
directly. Instead, lines are matched by their text, and each name in one transcript
is paired with the name in the other that shares most lines. Lines outside those
pairs are conflicts. Two transcripts that swap *every* line look identical this way.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from difflib import SequenceMatcher
from itertools import permutations

from smbc_scraper.transcripts import Transcript

MIN_SIMILARITY = 0.6


@dataclass(frozen=True)
class Agreement:
    lines: int  # spoken lines found in both transcripts
    conflicts: int  # of those, lines given to different characters
    unmatched: int  # spoken lines found in only one


def _spoken(transcript: Transcript) -> list[tuple[str, str]]:
    return [
        (" ".join(re.findall(r"\w+", line.text.lower())), line.speaker.strip().lower())
        for panel in transcript.panels
        for line in panel.lines
        if line.kind in {"speech", "thought"}
    ]


def _best_pairing(pairs: Counter[tuple[str, str]]) -> int:
    """Most lines that a one-to-one pairing of names can explain."""
    left = sorted({a for a, _ in pairs})
    right = sorted({b for _, b in pairs})
    if len(left) > len(right):
        left, right = right, left
        pairs = Counter({(b, a): n for (a, b), n in pairs.items()})
    if len(right) <= 6:
        return max(
            sum(pairs[a, b] for a, b in zip(left, order, strict=False))
            for order in permutations(right, len(left))
        )
    # Too many names to try every pairing, so take the largest groups first.
    used_left: set[str] = set()
    used_right: set[str] = set()
    explained = 0
    for (a, b), count in pairs.most_common():
        if a not in used_left and b not in used_right:
            used_left.add(a)
            used_right.add(b)
            explained += count
    return explained


def compare_speakers(one: Transcript, two: Transcript) -> Agreement:
    left, right = _spoken(one), _spoken(two)
    pairs: Counter[tuple[str, str]] = Counter()
    # Keep reading order, so repeated lines like "No." match their own twin.
    start = 0
    matched = 0
    for text, speaker in left:
        best, where = MIN_SIMILARITY, None
        for index in range(start, len(right)):
            if right[index][0] == text:
                best, where = 1.0, index
                break
            similarity = SequenceMatcher(None, text, right[index][0]).ratio()
            if similarity > best:
                best, where = similarity, index
        if where is not None:
            pairs[speaker, right[where][1]] += 1
            matched += 1
            start = where + 1
    return Agreement(
        lines=matched,
        conflicts=matched - _best_pairing(pairs) if pairs else 0,
        unmatched=len(left) + len(right) - 2 * matched,
    )
