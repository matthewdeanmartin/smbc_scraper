"""Numbers for the public data explorer, built from the flat tables.

Reads ``out/datasets`` and writes small files to ``explore/`` that the static page loads.
Only counts, titles, dates and links are written: never dialogue, descriptions or
explanations. See docs/explore.md.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from loguru import logger

from smbc_scraper import inside
from smbc_scraper.core.files import write_bytes_atomic

FIRST_YEAR = 2005  # Only 132 comics before this
# Rarer words are left out: too few to chart, and the list can't rebuild a script
MIN_COMICS = 5
MIN_COMICS_PAIR = 10
WORD = r"[a-z][a-z']*"
EARLY, LATE = (2005, 2009), (2022, 2026)
ERAS = [(2005, 2009), (2010, 2014), (2015, 2019), (2020, 2026)]

# "Oh my God" is not a joke about God. This also drops lines that open with "God,".
EXCLAMATION = (
    r"\b(?:oh|my|dear|good|by|for|to|thank|thanks|ye|sweet|holy) (?:my |dear |sweet )?"
    r"gods?\b|\bgod[- ]?(?:damn\w*|dammit|awful|forbid)|\bgod's sake|(?:^|(?<=\n ))god[,!]"
)

THEMES = {
    "God": r"god|gods",
    "Robots and AI": r"robots?|a\.?i\.?|artificial intelligence|chatgpt|llms?",
    "Sex": r"sex|sexy|sexual|sexually|penis|penises|vagina|orgasms?",
    "Death": r"die|dies|died|dead|death|dying",
    "Mom and Dad": r"mom|dad|mommy|daddy",
    "Love": r"love|loves|loved",
    "Money": r"money|dollars?|rich",
    "Doctors": r"doctors?",
    "Superman and Batman": r"superman|batman",
    "Aliens": r"aliens?",
    "Economics": r"econom\w+",
    "Physics": r"physics|physicists?|quantum",
    "Math": r"math|maths|mathematics|mathematicians?|mathematical|theorems?",
    "Philosophy": r"philosoph\w+|ethics|ethical|utilitarian\w*",
    "Evolution": r"evolution\w*|evolved?|darwin\w*",
    "The internet": r"internet|online|google|facebook|twitter|social media",
}

ROLES = {
    "God": ["god"],
    "Robot": ["robot"],
    "Doctor": ["doctor"],
    "Professor": ["professor"],
    "Scientist": ["scientist"],
    "Alien": ["alien"],
    "Jesus": ["jesus"],
    "Batman": ["batman"],
    "Priest": ["priest"],
    "Superman": ["superman"],
    "Devil": ["devil", "satan"],
    "Genie": ["genie"],
}
NAMES = "sally steve todd bobby dave ted billy frank bob hank susie john".split()

# Topic names, keyed by words that must be among the topic's strongest. A rebuild
# that finds a different topic fails here instead of mislabeling the map.
TOPICS = {
    "God and the Bible": ("god", "heaven"),
    "Jesus": ("jesus", "christ"),
    "Robots and AI": ("robot", "ai"),
    "Aliens and humanity": ("alien", "earth"),
    "Sex": ("sex", "sexual"),
    "Love and dating": ("love", "romantic"),
    "Doctors": ("doctor", "patient"),
    "Kids and parents": ("child", "parents"),
    "Dads": ("dad", "son"),
    "Fathers": ("father", "son"),
    "Time travel and the future": ("time", "future"),
    "Death": ("death", "dead"),
    "Work and money": ("work", "money"),
    "Science and philosophy": ("physics", "professor"),
    "Wordplay": ("pun", "word"),
    "People and society": ("people", "social"),
    "Life and reality": ("life", "real"),
    "Superheroes": ("batman", "superman"),
    "Monsters and fairy tales": ("monster", "wolf"),
    "Comics about comics": ("author", "comics"),
}
MERGED = {"Dads": "Kids and parents", "Fathers": "Kids and parents"}
OTHER = "Hard to classify"
CLEAR = 0.3  # Share of a comic's topic weight that its top topic needs

# How the explanations talk about jokes, and how they tell characters apart.
BOILERPLATE = """
caption shows treats treat treating absurd absurdly comic joke jokes humor humour bonus
panel hover text punchline adds makes making make extends reveals turns turning instead
suggests ordinary literally literal says final like idea claim man woman comes contrast
applying presenting presents mundane deadpan exact unclear main appears apparently
connection separate gag undercuts showing implying supposed just later haired red blond
blonde bald black brown dark orange glasses person bearded line insult response reaction
immediately actually simply explanation reader character speaker seemingly expects
""".split()


@dataclass(frozen=True)
class Tables:
    comics: pd.DataFrame
    lines: pd.DataFrame
    features: pd.DataFrame
    explanations: pd.Series


def load_tables(datasets: Path) -> Tables:
    """Load the best transcripts, plus one model's explanations of every comic.

    Two models wrote the best explanations in different styles, which would show up as
    topics. The baseline run covers every comic with one model, so topics use that.
    """
    best = datasets / "best"
    comics = pd.read_parquet(best / "comics.parquet")
    comics["date"] = pd.to_datetime(comics["date"])
    comics = comics.sort_values(["date", "slug"]).reset_index(drop=True)
    comics["year"] = comics["date"].dt.year
    features = pd.read_parquet(best / "features.parquet").set_index("slug")
    baseline = pd.read_parquet(datasets / "2026-12-baseline" / "comics.parquet")
    return Tables(
        comics=comics,
        lines=pd.read_parquet(best / "lines.parquet"),
        features=features.loc[comics["slug"]].reset_index(),
        explanations=baseline.set_index("slug")["explanation"].loc[comics["slug"]],
    )


def comic_text(comics: pd.DataFrame, lines: pd.DataFrame) -> pd.Series:
    """Lettered text of each comic and bonus panel. No stage directions or hover text."""
    joined = (
        lines.sort_values(["slug", "line"]).groupby("slug")["text"].agg(" \n ".join)
    )
    text = joined.reindex(comics["slug"]).fillna("").str.lower()
    return text.str.replace("’", "'").reset_index(drop=True)


def mentions(text: pd.Series, theme: str) -> pd.Series:
    """Which comics use a theme's words."""
    if theme == "God":
        text = text.str.replace(EXCLAMATION, " ", regex=True)
    return text.str.contains(rf"\b(?:{THEMES[theme]})(?!\w)", regex=True)


def wilson(hits: int, total: int) -> tuple[float, float]:
    """95% interval for a share, in percent."""
    if not total:
        return 0.0, 0.0
    z = 1.96
    share = hits / total
    middle = share + z * z / (2 * total)
    spread = z * np.sqrt(share * (1 - share) / total + z * z / (4 * total * total))
    scale = 100 / (1 + z * z / total)
    return (
        round(float((middle - spread) * scale), 2),
        round(float((middle + spread) * scale), 2),
    )


def share(hits: pd.Series) -> dict[str, float]:
    count, total = int(hits.sum()), len(hits)
    low, high = wilson(count, total)
    return {
        "n": count,
        "of": total,
        "pct": round(100 * count / total, 2) if total else 0.0,
        "low": low,
        "high": high,
    }


def between(years: pd.Series, span: tuple[int, int]) -> pd.Series:
    return years.between(*span)


def shares(hits: pd.Series, years: pd.Series) -> dict[str, Any]:
    recent = sorted(y for y in years.unique() if y >= FIRST_YEAR)
    return {
        "years": [share(hits[years == year]) for year in recent],
        "early": share(hits[between(years, EARLY)]),
        "late": share(hits[between(years, LATE)]),
        "total": int(hits.sum()),
    }


def yearly(tables: Tables) -> list[dict[str, Any]]:
    frame = tables.features.copy()
    frame["year"] = tables.comics["year"].to_numpy()
    rows = []
    for year, group in frame.groupby("year"):
        hovers = group.loc[group["hover_words"] > 0, "hover_words"]
        rows.append(
            {
                "year": int(str(year)),
                "comics": len(group),
                "panels": round(float(group["t_panels"].mean()), 2),
                "words": round(float(group["t_words"].mean()), 1),
                "one_panel": round(100 * float((group["t_panels"] <= 1).mean()), 1),
                "hover": round(100 * len(hovers) / len(group), 1),
            }
        )
    return rows


def distinctive_words(
    counts: Any, vocabulary: list[str], years: pd.Series, top: int = 14
) -> list[dict[str, Any]]:
    """Words used in unusually many of an era's comics, by smoothed log-odds."""
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

    keep = [
        i
        for i, word in enumerate(vocabulary)
        if word.isalpha() and len(word) > 2 and word not in ENGLISH_STOP_WORDS
    ]
    dense = counts[:, keep]
    totals = np.asarray(dense.sum(axis=0)).ravel()
    out = []
    for span in ERAS:
        rows = np.flatnonzero(between(years, span).to_numpy())
        inside = np.asarray(dense[rows].sum(axis=0)).ravel()
        prior = totals / len(years)  # One made-up comic at the word's overall rate
        n_in, n_out = len(rows), len(years) - len(rows)
        a, b = inside + prior, totals - inside + prior
        odds = np.log(a / (n_in + 1 - a)) - np.log(b / (n_out + 1 - b))
        score = np.where(inside >= 8, odds / np.sqrt(1 / a + 1 / b), -np.inf)
        out.append(
            {
                "from": span[0],
                "to": span[1],
                "words": [
                    {
                        "word": vocabulary[keep[i]],
                        "n": int(inside[i]),
                        "of": int(totals[i]),
                    }
                    for i in np.argsort(-score)[:top]
                ],
            }
        )
    return out


def name_topics(strongest: list[list[str]]) -> list[str]:
    """Match each topic's strongest words to a name in TOPICS."""
    names = [
        next(
            (n for n, anchors in TOPICS.items() if set(anchors) <= set(w)),
            OTHER,
        )
        for w in strongest
    ]
    if missing := set(TOPICS) - set(names):
        raise ValueError(
            f"Topics not found: {sorted(missing)}. Update TOPICS from: "
            + json.dumps(strongest, indent=1)
        )
    return [MERGED.get(name, name) for name in names]


def topic_map(explanations: pd.Series, topics: int = 20) -> dict[str, Any]:
    """Topic, 2D position and closest relatives of every comic."""
    from sklearn.decomposition import NMF, TruncatedSVD
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
    from sklearn.manifold import TSNE
    from sklearn.preprocessing import normalize

    tfidf = TfidfVectorizer(
        stop_words=sorted({*ENGLISH_STOP_WORDS, *BOILERPLATE}),
        token_pattern=r"[a-z]{2,}",
        min_df=8,
        max_df=0.2,
        sublinear_tf=True,
    )
    matrix = tfidf.fit_transform(explanations.to_numpy())
    terms = tfidf.get_feature_names_out()

    model = NMF(topics, random_state=0, init="nndsvda", max_iter=600)
    weights = model.fit_transform(matrix)
    strongest = [
        [str(t) for t in terms[np.argsort(-row)[:12]]] for row in model.components_
    ]
    for number, words in enumerate(strongest):
        logger.info(f"Topic {number}: {', '.join(words)}")
    names = name_topics(strongest)

    reduced = normalize(TruncatedSVD(60, random_state=0).fit_transform(matrix))
    spots = TSNE(
        2, metric="cosine", init="pca", perplexity=35, random_state=0
    ).fit_transform(reduced)
    spots = (spots - spots.min(axis=0)) / np.ptp(spots, axis=0)

    similarity = (matrix @ matrix.T).toarray()
    np.fill_diagonal(similarity, -1)
    nearest = np.argsort(-similarity, axis=1)[:, :5]
    clear = weights.max(axis=1) >= CLEAR * weights.sum(axis=1)
    return {
        "topic": [
            names[i] if ok and weights[row, i] > 0 else OTHER
            for row, (i, ok) in enumerate(zip(weights.argmax(axis=1), clear))
        ],
        "x": spots[:, 0],
        "y": spots[:, 1],
        "nearest": nearest,
    }


def records(tables: Tables) -> list[dict[str, Any]]:
    comics, features = tables.comics, tables.features
    out = []
    for label, column, unit in [
        ("Most words", "t_words", "words"),
        ("Most panels", "t_panels", "panels"),
        ("Longest hover text", "hover_words", "words"),
        ("Tallest image", "img_height", "pixels"),
    ]:
        at = int(features[column].to_numpy().argmax())
        out.append(
            {
                "label": label,
                "value": int(features[column].iloc[at]),
                "unit": unit,
                "title": comics["title"].iloc[at],
                "year": int(comics["year"].iloc[at]),
                "url": comics["url"].iloc[at],
            }
        )
    return out


def inside_story(tables: Tables, topics: list[str]) -> dict[str, Any]:
    main = tables.lines[tables.lines.part == "main"]
    return {
        "panels": inside.panel_positions(tables.features, main),
        "speakers": inside.speakers(main),
        "extras": inside.match_extras(tables.comics, tables.lines),
        "titles": inside.repeated_titles(tables.comics, topics, OTHER),
    }


def build(tables: Tables, output: Path) -> None:
    from sklearn.feature_extraction.text import CountVectorizer

    comics, years = tables.comics, tables.comics["year"]
    text = comic_text(comics, tables.lines)
    speech = tables.lines[tables.lines["kind"].isin(["speech", "thought"])]
    speakers = speech["speaker"].str.lower().str.strip()

    def speaks(labels: list[str]) -> pd.Series:
        return comics["slug"].isin(set(speech.loc[speakers.isin(labels), "slug"]))

    counter = CountVectorizer(
        ngram_range=(1, 2), token_pattern=WORD, binary=True, min_df=MIN_COMICS
    )
    counts = counter.fit_transform(text).tocsr()
    found = counter.get_feature_names_out()
    common = np.asarray(counts.sum(axis=0)).ravel() >= MIN_COMICS_PAIR
    keep = [i for i, word in enumerate(found) if common[i] or " " not in word]
    counts = counts[:, keep]
    vocabulary = [str(found[i]) for i in keep]
    all_years = sorted(int(y) for y in years.unique())
    per_year = np.vstack(
        [
            np.asarray(counts[np.flatnonzero((years == y).to_numpy())].sum(axis=0))
            for y in all_years
        ]
    )

    themes = {name: shares(mentions(text, name), years) for name in THEMES}
    days = comics["date"].dt.strftime("%Y-%m-%d").value_counts().sort_index()
    summary = {
        "built_from": str(comics["date"].max().date()),
        "first": str(comics["date"].min().date()),
        "comics": len(comics),
        "lines": len(tables.lines),
        "words": int(tables.lines["text"].str.split().str.len().sum()),
        "panels": int(tables.features["t_panels"].sum()),
        "wordless": int((tables.features["t_words"] == 0).sum()),
        "early": EARLY,
        "late": LATE,
        "first_year": FIRST_YEAR,
        "yearly": yearly(tables),
        "themes": themes,
        "roles": {name: shares(speaks(who), years) for name, who in ROLES.items()},
        "names": {name.title(): int(speaks([name]).sum()) for name in NAMES},
        "distinctive": distinctive_words(counts, vocabulary, years),
        "records": records(tables),
        "days": {str(day): int(n) for day, n in days.items()},
    }
    words = {
        "years": all_years,
        "comics": [int((years == y).sum()) for y in all_years],
        "words": {w: per_year[:, i].tolist() for i, w in enumerate(vocabulary)},
    }

    placed = topic_map(tables.explanations)
    topics = sorted(set(placed["topic"]) - {OTHER}) + [OTHER]
    points = {
        "topics": topics,
        "slug": comics["slug"].tolist(),
        "title": comics["title"].tolist(),
        "date": comics["date"].dt.strftime("%Y-%m-%d").tolist(),
        "url": comics["url"].tolist(),
        "topic": [topics.index(t) for t in placed["topic"]],
        "x": [round(float(v), 4) for v in placed["x"]],
        "y": [round(float(v), 4) for v in placed["y"]],
        "nearest": placed["nearest"].tolist(),
    }

    def dump(name: str, data: Any) -> None:
        body = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        write_bytes_atomic(output / name, (body + "\n").encode("utf-8"))

    def table(name: str, frame: pd.DataFrame) -> None:
        body = frame.to_csv(index=False, lineterminator="\n")
        write_bytes_atomic(output / name, body.encode("utf-8"))

    output.mkdir(parents=True, exist_ok=True)
    dump("summary.json", summary)
    dump("words.json", words)
    dump("comics.json", points)
    dump("inside.json", inside_story(tables, placed["topic"]))
    table("comics.csv", public_table(tables, placed["topic"]))
    table(
        "word_counts.csv",
        pd.DataFrame(per_year.T, columns=pd.Index(all_years)).assign(word=vocabulary)[
            ["word", *all_years]
        ],
    )
    logger.info(f"Wrote {len(comics)} comics and {len(vocabulary)} words to {output}")


def public_table(tables: Tables, topic: list[str]) -> pd.DataFrame:
    """One row per comic, with numbers instead of text."""
    features = tables.features
    out = tables.comics[["slug", "date", "title", "url"]].copy()
    out["date"] = out["date"].dt.strftime("%Y-%m-%d")
    out["topic"] = topic
    for name, column in {
        "panels": "t_panels",
        "characters": "t_characters",
        "words": "t_words",
        "spoken_lines": "t_spoken_lines",
        "captions": "t_captions",
        "hover_words": "hover_words",
        "image_width": "img_width",
        "image_height": "img_height",
        "colorfulness": "img_color",
        "black_share": "img_black",
    }.items():
        out[name] = features[column].to_numpy()
    out["model"] = tables.comics["model"]
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datasets", type=Path, default=Path("out/datasets"))
    parser.add_argument("--output", type=Path, default=Path("explore/tables"))
    args = parser.parse_args()
    build(load_tables(args.datasets), args.output)


if __name__ == "__main__":
    main()
