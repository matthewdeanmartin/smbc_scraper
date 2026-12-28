import json
from pathlib import Path

import numpy as np
import pandas as pd

from smbc_scraper import inside


def test_positions_include_unlettered_panels_and_count_one_hit_per_panel():
    features = pd.DataFrame({"slug": ["silent", "b"], "t_panels": [3, 3]})
    main = pd.DataFrame(
        {
            "slug": ["b", "b", "b"],
            "panel": [1, 1, 2],
            "text": ["Why?", "Why?!", "Exit"],
            "kind": ["speech", "speech", "sign"],
        }
    )
    [row] = inside.panel_positions(features, main)
    assert row["blank"]["counts"] == [1, 1, 2]
    assert row["blank"]["examples"] == [[0], [0], [0, 1]]
    assert row["question"]["counts"] == [1, 0, 0]
    assert row["question"]["expected"] == 16.67
    assert row["sign"]["counts"] == [0, 1, 0]
    assert row["sign"]["range"] == [0, 50]


def test_speakers_order_labels_and_exclusions():
    main = pd.DataFrame(
        {
            "slug": list("aaabbccdddeee"),
            "speaker": [
                "B",
                "a",
                " A ",
                "A",
                "B",
                "A",
                "",
                "A",
                "B",
                "C",
                "B",
                "A",
                "C",
            ],
            "line": [2, 1, 3, 1, 2, 1, 2, 1, 2, 3, 1, 2, 3],
            "kind": ["speech"] * 12 + ["thought"],
        }
    )
    rows = {r["name"]: r for r in inside.speakers(main, minimum=1)}
    assert set(rows) == {"A", "B"}
    assert rows["A"]["of"] == 3
    assert rows["A"]["both"] == 1
    assert rows["A"]["first"] == rows["A"]["last"] == 2
    assert rows["B"]["both"] == 0
    assert inside.speakers(main, minimum=4) == []


def test_paired_gap_resamples_whole_strips():
    hits = np.array([True, False, True, False])
    result = inside.paired_gap(hits, hits)
    assert result["gap"] == result["low"] == result["high"] == 0
    assert result["both"] == 2


def test_matching_rejects_ties_and_wrong_winners():
    scores = np.array([[0, 0, 0], [1, 1, 0], [1, 0, 0]])
    assert not inside.unique_matches(scores).any()
    assert inside.unique_matches(np.eye(3)).all()


def test_clues_use_the_same_year_and_same_pool_without_publishing_text():
    comics = pd.DataFrame(
        {
            "slug": list("abcdefg"),
            "year": [2015, 2015, 2016, 2016, 2016, 2017, 2014],
            "hover_text": [
                "quartz",
                "olive",
                "quartz",
                "unknown",
                "",
                "olive",
                "olive",
            ],
        }
    )
    lines = pd.DataFrame(
        {
            "slug": list("aabbccddeeffgg"),
            "part": ["main", "votey"] * 7,
            "text": ["quartz", "olive", "olive", "olive"] * 3 + ["olive", "olive"],
        }
    )
    result = inside.match_extras(comics, lines)
    assert result["of"] == 4
    assert result["hover"] == 3
    assert result["bonus"] == 2
    assert result["gap"] == 25
    assert result["examples"]["hover"] == [0, 2]
    assert result["years"][1]["examples"]["bonus"] == [3]
    assert "quartz" not in json.dumps(result)


def test_title_pairs_match_year_pools_and_exclude_self_pairs():
    comics = pd.DataFrame(
        {
            "title": ["X", "X", "Y", "X", "Y", "2020-01-01", "2020-01-01", "Z"],
            "year": [2020] * 3 + [2021] * 5,
        }
    )
    result = inside.repeated_titles(comics, list("aababaa?"), "?")
    assert result["named"] == 6
    assert result["families"] == [[0, 1, 3], [2, 4]]
    assert result["matches"] == result["pairs"] == 4
    # One pair drawn without replacement (1/3), three across years (1/2).
    assert result["expected"] == 45.83


def test_published_experiments_reference_existing_comics():
    folder = Path(__file__).parents[1] / "explore" / "tables"
    data = json.loads((folder / "inside.json").read_text(encoding="utf-8"))
    comics = json.loads((folder / "comics.json").read_text(encoding="utf-8"))
    n = len(comics["slug"])
    for family in data["titles"]["families"]:
        assert len(family) > 1
        assert len({comics["title"][i] for i in family}) == 1
    extras = data["extras"]
    for key in ("of", "hover", "bonus", "both"):
        assert sum(row[key] for row in extras["years"]) == extras[key]
    for row in extras["years"]:
        for examples in row["examples"].values():
            assert all(comics["date"][i].startswith(str(row["year"])) for i in examples)
    for panel in data["panels"]:
        for key in ("blank", "question", "exclamation", "caption", "sign"):
            values = panel[key]
            assert len(values["counts"]) == len(values["examples"]) == panel["size"]
            for count, ids in zip(values["counts"], values["examples"], strict=True):
                assert len(ids) == min(3, count)
                assert all(0 <= i < n for i in ids)
