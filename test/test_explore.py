import json

import pandas as pd
import pytest

from smbc_scraper import explore
from smbc_scraper.explore import (
    TOPICS,
    Tables,
    comic_text,
    mentions,
    name_topics,
    public_table,
    share,
    wilson,
)


def test_god_ignores_exclamations():
    text = pd.Series(
        [
            "oh my god",
            "god, i hate mondays",
            "goddammit",
            "for god's sake",
            "is there a god?",
            "oh god. \n god made the sun",
            "godzilla",
        ]
    )
    assert mentions(text, "God").tolist() == [False] * 4 + [True, True, False]


def test_ai_matches_whole_words_only():
    text = pd.Series(["the a.i. is awake", "ai!", "he said aim", "two robots", "main"])
    assert mentions(text, "Robots and AI").tolist() == [True, True, False, True, False]


def test_comic_text_keeps_comic_order_and_wordless_comics():
    comics = pd.DataFrame({"slug": ["b", "empty", "a"]})
    lines = pd.DataFrame(
        {"slug": ["a", "b", "b"], "line": [0, 1, 0], "text": ["Hi", "It’s", "Yes"]}
    )
    assert comic_text(comics, lines).tolist() == ["yes \n it's", "", "hi"]


def test_share_has_a_range_around_it():
    result = share(pd.Series([True] * 5 + [False] * 95))
    assert (result["n"], result["of"], result["pct"]) == (5, 100, 5.0)
    assert result["low"] < 5 < result["high"]
    assert wilson(0, 0) == (0.0, 0.0)


def test_topics_are_named_by_their_words_or_refused():
    strongest = [["filler", *anchors] for anchors in TOPICS.values()]
    names = name_topics([*strongest, ["something", "else"]])
    assert names[-1] == explore.OTHER
    assert "Dads" not in names
    with pytest.raises(ValueError, match="Superheroes"):
        name_topics([w for w in strongest if "batman" not in w])


def test_public_table_has_no_comic_text():
    secret = "SECRET DIALOGUE"
    comics = pd.DataFrame(
        {
            "slug": ["a"],
            "date": pd.to_datetime(["2020-01-01"]),
            "title": ["A"],
            "url": ["https://www.smbc-comics.com/comic/a"],
            "model": ["m"],
            **{
                column: [secret]
                for column in ("script", "hover_text", "description", "explanation")
            },
        }
    )
    columns = (
        "t_panels t_characters t_words t_spoken_lines t_captions hover_words "
        "img_width img_height img_color img_black"
    ).split()
    features = pd.DataFrame({"slug": ["a"], **{column: [1] for column in columns}})
    tables = Tables(comics, pd.DataFrame(), features, pd.Series(dtype=str))
    body = public_table(tables, ["Death"]).to_csv()
    assert secret not in body
    assert "Death" in body


def test_committed_page_files_agree():
    folder = explore.Path(__file__).parents[1] / "explore" / "tables"
    summary = json.loads((folder / "summary.json").read_text("utf-8"))
    points = json.loads((folder / "comics.json").read_text("utf-8"))
    assert summary["comics"] == len(points["slug"]) == sum(summary["days"].values())
    assert {len(points[k]) for k in ("title", "date", "url", "topic", "x", "y")} == {
        summary["comics"]
    }
