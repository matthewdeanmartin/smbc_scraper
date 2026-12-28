"""Can we predict which comics the baseline gets wrong?

A comic counts as difficult when the baseline and a stronger reference run disagree
about who says at least one line. Compares what can be predicted from the image, from
the baseline's own transcript, and from a cheap second model's disagreement.

    uv run smbc-scrape dataset --run 2026-12-baseline --compare REFERENCE SCREENER...
    uv run python bench/difficulty.py out/datasets/2026-12-baseline --reference REFERENCE
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import RepeatedStratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

REPEATS = 5
SHARES = (0.1, 0.2, 0.3)


def models() -> dict[str, object]:
    return {
        "logistic": make_pipeline(
            StandardScaler(), LogisticRegression(alpha=10, max_iter=2000)
        ),
        "forest": RandomForestClassifier(
            400, min_samples_leaf=8, max_features="sqrt", n_jobs=-1, random_state=0
        ),
    }


def out_of_fold(model, x: pd.DataFrame, y: np.ndarray) -> np.ndarray:
    """Score every comic with models that never saw it, averaged over repeats."""
    total = np.zeros(len(y))
    folds = RepeatedStratifiedKFold(n_splits=5, n_repeats=REPEATS, random_state=0)
    for train, test in folds.split(x, y):
        model.fit(x.iloc[train], y[train])
        total[test] += model.predict_proba(x.iloc[test])[:, 1]
    return total / REPEATS


def caught(score: np.ndarray, conflicts: np.ndarray, share: float) -> float:
    """Share of all conflicting lines in the top ``share`` of comics."""
    # Break ties at random, so that a coarse score gets no free ride from row order.
    order = np.lexsort((np.random.default_rng(0).random(len(score)), -score))
    top = order[: round(len(score) * share)]
    return conflicts[top].sum() / conflicts.sum()


def report(name: str, score: np.ndarray, y: np.ndarray, conflicts: np.ndarray) -> None:
    rng = np.random.default_rng(0)
    draws = [rng.integers(0, len(y), len(y)) for _ in range(500)]
    low, high = np.percentile([roc_auc_score(y[d], score[d]) for d in draws], [5, 95])
    cells = "".join(f"{caught(score, conflicts, s):8.0%}" for s in SHARES)
    print(
        f"{name:44}{roc_auc_score(y, score):6.2f} ({low:.2f}-{high:.2f})"
        f"{average_precision_score(y, score):7.2f}{cells}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--reference", required=True)
    args = parser.parse_args()

    features = pd.read_parquet(args.dataset / "features.parquet").set_index("slug")
    agreement = pd.read_parquet(args.dataset / "agreement.parquet")
    wide = agreement.pivot(index="slug", columns="other_run")
    label = wide["conflicts"][args.reference].dropna()
    data = features.join(label.rename("target"), how="inner")
    talk = data[data.t_spoken_lines > 0]
    print(
        f"{len(data)} labelled comics, {len(talk)} with dialogue. "
        f"Difficult: {(data.target > 0).sum()} ({(data.target > 0).mean():.1%}). "
        f"Conflicting lines: {data.target.sum():.0f} of "
        f"{wide['lines'][args.reference].sum():.0f} "
        f"({data.target.sum() / wide['lines'][args.reference].sum():.1%})."
    )

    screeners = [run for run in wide["conflicts"].columns if run != args.reference]
    signals = pd.DataFrame(
        {
            f"{run} {what}": wide[what][run].reindex(data.index)
            for run in screeners
            for what in ("conflicts", "unmatched")
        },
        index=data.index,
    )
    complete = signals.notna().all(axis=1)
    data, signals = data[complete], signals[complete]
    print(f"{len(data)} comics have every run.\n")

    y = (data.target > 0).to_numpy()
    conflicts = data.target.to_numpy()
    own = [c for c in features.columns if c.startswith("t_")]
    before = [c for c in features.columns if not c.startswith("t_")]

    head = "".join(f"{f'top {s:.0%}':>8}" for s in SHARES)
    print(f"{'signal':44}{'AUC':>6} (90% range){'AP':>6}{head}")
    report("t_spoken_lines alone", data.t_spoken_lines.to_numpy(float), y, conflicts)
    report(
        "t_speaker_doubts alone", data.t_speaker_doubts.to_numpy(float), y, conflicts
    )
    for run in screeners:
        report(
            f"{run.removeprefix('2026-12-sample-')} conflicts alone",
            signals[f"{run} conflicts"].to_numpy(float),
            y,
            conflicts,
        )
    sets = {
        "image and metadata": data[before],
        "+ baseline transcript": data[before + own],
        **{
            f"+ {run.removeprefix('2026-12-sample-')}": data[before + own].join(
                signals[[f"{run} conflicts", f"{run} unmatched"]]
            )
            for run in screeners
        },
        "+ every screener": data[before + own].join(signals),
    }
    for name, x in sets.items():
        for kind, model in models().items():
            report(f"{kind}: {name}", out_of_fold(model, x, y), y, conflicts)

    x = data[before + own]
    rng = np.random.default_rng(0).permutation(len(x))
    cut = len(x) * 7 // 10
    forest = models()["forest"].fit(x.iloc[rng[:cut]], y[rng[:cut]])
    importance = permutation_importance(
        forest,
        x.iloc[rng[cut:]],
        y[rng[cut:]],
        scoring="roc_auc",
        n_repeats=30,
        random_state=0,
    )
    print("\nWhat the forest uses, without screeners (AUC lost when shuffled):")
    for i in np.argsort(-importance.importances_mean)[:10]:
        print(f"  {x.columns[i]:26}{importance.importances_mean[i]:+.3f}")


if __name__ == "__main__":
    main()
