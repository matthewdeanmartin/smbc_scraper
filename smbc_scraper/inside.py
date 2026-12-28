"""Within-comic comparisons for the explorer. Example IDs index comics.json."""

from __future__ import annotations

from collections import Counter, defaultdict
from itertools import combinations
from typing import Any

import numpy as np
import pandas as pd

TRIALS = 5000


def paired_gap(first: np.ndarray, last: np.ndarray) -> dict[str, Any]:
    """Percentage point change, resampling whole pairs via their three outcomes."""
    delta = last.astype(int) - first.astype(int)
    n = len(delta)
    counts = np.bincount(delta + 1, minlength=3)
    draws = np.random.default_rng(42).multinomial(n, counts / n, size=TRIALS)
    low, high = np.percentile(100 * (draws[:, 2] - draws[:, 0]) / n, [2.5, 97.5])
    return {
        "of": n,
        "both": int((first & last).sum()),
        "gap": round(float(delta.mean() * 100), 1),
        "low": round(float(low), 1),
        "high": round(float(high), 1),
    }


def panel_positions(features: pd.DataFrame, main: pd.DataFrame) -> list[dict[str, Any]]:
    """Include unlettered panels, even those at the very end of a strip."""
    flags = (
        pd.DataFrame(
            {
                "blank": main.text.str.strip().ne(""),
                "question": main.text.str.contains("?", regex=False),
                "exclamation": main.text.str.contains("!", regex=False),
                "caption": main.kind.eq("caption"),
                "sign": main.kind.eq("sign"),
            }
        )
        .groupby([main.slug, main.panel])
        .any()
    )
    rng = np.random.default_rng(19)
    rows = []
    for size in range(2, 9):
        ids = np.flatnonzero(features.t_panels.to_numpy() == size)
        if not len(ids):
            continue
        index = pd.MultiIndex.from_product(
            [features.slug.iloc[ids], range(1, size + 1)]
        )
        panels = flags.reindex(index, fill_value=False)
        panels["blank"] = ~panels["blank"]
        # Under a within-strip shuffle each panel is equally likely at a given
        # position. Draw one per strip, preserving how many hits each strip has.
        choices = rng.integers(size, size=(TRIALS, len(ids)), dtype=np.int16)
        row: dict[str, Any] = {"size": size, "of": len(ids)}
        for name in panels:
            hits = panels[name].to_numpy(dtype=bool).reshape(len(ids), size)
            null = hits[np.arange(len(ids)), choices].mean(axis=1) * 100
            row[name] = {
                "counts": hits.sum(axis=0).tolist(),
                "expected": round(float(hits.mean() * 100), 2),
                "range": np.percentile(null, [2.5, 97.5]).round(2).tolist(),
                "examples": [ids[col][-3:].tolist() for col in hits.T],
            }
        rows.append(row)
    return rows


def speakers(main: pd.DataFrame, minimum: int = 50) -> list[dict[str, Any]]:
    """Compare the first and last spoken line of two-speaker strips."""
    speech = main[main.kind == "speech"].sort_values("line")
    labels = speech.speaker.str.strip().str.lower()
    groups = labels.groupby(speech.slug).agg(list)
    pairs = [g for g in groups if len(set(g)) == 2 and "" not in g]
    out = []
    for name, n in Counter(label for g in pairs for label in set(g)).items():
        if n < minimum:
            continue
        subset = [g for g in pairs if name in g]
        first = np.array([g[0] == name for g in subset])
        last = np.array([g[-1] == name for g in subset])
        out.append(
            {
                "name": name.title(),
                "first": int(first.sum()),
                "last": int(last.sum()),
                **paired_gap(first, last),
            }
        )
    return sorted(out, key=lambda r: (-r["gap"], r["name"]))


def unique_matches(scores: np.ndarray) -> np.ndarray:
    """True only when the correct main strip beats every other candidate."""
    best = scores == scores.max(axis=1, keepdims=True)
    return best.diagonal() & (best.sum(axis=1) == 1)


def clue_results(frame: pd.DataFrame) -> dict[str, Any]:
    hover = frame.hover.to_numpy(dtype=bool)
    bonus = frame.bonus.to_numpy(dtype=bool)
    return {
        "hover": int(hover.sum()),
        "bonus": int(bonus.sum()),
        **paired_gap(bonus, hover),
        "examples": {
            "both": frame.index[bonus & hover][-3:].tolist(),
            "bonus": frame.index[bonus & ~hover][-3:].tolist(),
            "hover": frame.index[~bonus & hover][-3:].tolist(),
            "neither": frame.index[~bonus & ~hover][-3:].tolist(),
        },
    }


def match_extras(comics: pd.DataFrame, lines: pd.DataFrame) -> dict[str, Any]:
    """Can bonus and hover text independently identify the correct main strip?"""
    from sklearn.feature_extraction.text import TfidfVectorizer

    text = lines.groupby(["slug", "part"]).text.agg(" ".join).unstack()
    text = text.reindex(columns=["main", "votey"])
    frame = comics[["slug", "year", "hover_text"]].join(text, on="slug")
    eligible = frame.year.ge(2015)
    for col in ("main", "votey", "hover_text"):
        eligible &= frame[col].fillna("").str.strip().ne("")
    frame = frame[eligible].copy()
    frame = frame[frame.groupby("year").slug.transform("size") >= 2].copy()
    if frame.empty:
        return {}
    # Fit on main strips only. A clue with no usable words ties every candidate.
    vectorizer = TfidfVectorizer(stop_words="english", token_pattern=r"[a-z]{2,}")
    vectorizer.fit(frame.main)
    frame["hover"] = frame["bonus"] = False
    years = []
    for year, group in frame.groupby("year"):
        candidates = vectorizer.transform(group.main).T
        for label, column in (("hover", "hover_text"), ("bonus", "votey")):
            scores = (vectorizer.transform(group[column]) @ candidates).toarray()
            frame.loc[group.index, label] = unique_matches(scores)
        years.append({"year": int(str(year)), **clue_results(frame.loc[group.index])})
    return {"years": years, **clue_results(frame)}


def repeated_titles(
    comics: pd.DataFrame, topics: list[str], other: str
) -> dict[str, Any]:
    """Compare each same-title pair to draws from the same two publication years."""
    groups: dict[str, list[int]] = defaultdict(list)
    pools: dict[int, Counter[str]] = defaultdict(Counter)
    years = comics.year.tolist()
    named = comics.title.ne("") & ~comics.title.str.fullmatch(r"\d{4}-\d\d-\d\d")
    for i in np.flatnonzero(named.to_numpy()).tolist():
        groups[comics.title.iloc[i]].append(i)
        if topics[i] != other:
            pools[years[i]][topics[i]] += 1
    families = sorted(
        (g for g in groups.values() if len(g) > 1),
        key=lambda g: (-len(g), comics.title.iloc[g[0]]),
    )
    matches = total = 0
    expected = 0.0
    for family in families:
        for i, j in combinations(family, 2):
            if other in (topics[i], topics[j]):
                continue
            matches += int(topics[i] == topics[j])
            total += 1
            a, b = pools[years[i]], pools[years[j]]
            # Sample without replacement if both comics came from the same year.
            same = int(years[i] == years[j])
            expected += sum(n * (b[t] - same) for t, n in a.items()) / (
                a.total() * (b.total() - same)
            )
    return {
        "families": families,
        "named": int(named.sum()),
        "matches": matches,
        "pairs": total,
        "expected": round(100 * expected / total, 2) if total else None,
    }
