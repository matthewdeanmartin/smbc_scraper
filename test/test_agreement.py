from __future__ import annotations

from smbc_scraper.agreement import Agreement, compare_speakers
from smbc_scraper.transcripts import Line, Panel, Transcript


def script(*lines: tuple[str, str]) -> Transcript:
    return Transcript(
        characters=[],
        panels=[
            Panel(
                action="",
                lines=[Line(kind="speech", speaker=s, text=t) for s, t in lines],
            )
        ],
        votey_panels=[],
        description="",
        explanation="",
        uncertain=[],
    )


BASE = script(("Dad", "Who wants to play?"), ("Son", "Sure!"), ("Dad", "Good."))


def test_different_names_for_the_same_people_agree() -> None:
    other = script(
        ("Old Man", "Who wants to play"), ("Boy", "Sure!"), ("Old Man", "Good")
    )
    assert compare_speakers(BASE, other) == Agreement(3, 0, 0)


def test_one_line_given_to_someone_else_is_one_conflict() -> None:
    other = script(("Dad", "Who wants to play?"), ("Son", "Sure!"), ("Son", "Good."))
    assert compare_speakers(BASE, other) == Agreement(3, 1, 0)


def test_missing_lines_are_unmatched_not_conflicts() -> None:
    other = script(("Dad", "Who wants to play?"), ("Dad", "Good."))
    assert compare_speakers(BASE, other) == Agreement(2, 0, 1)


def test_repeated_lines_match_in_order() -> None:
    one = script(("A", "No."), ("B", "No."), ("A", "No."))
    assert compare_speakers(one, one) == Agreement(3, 0, 0)


def test_wordless_comics_agree() -> None:
    assert compare_speakers(script(), script()) == Agreement(0, 0, 0)
