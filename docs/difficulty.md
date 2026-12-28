# Predicting difficulty

Which comics should be redone by a more expensive model? Measured on 2026-12-28 with
1,000 comics drawn at random (`bench/sample-2026-12.txt`), for about $9.

## Definition

A comic is **difficult** when the baseline (Muse Ember 1.1, high) and GPT-6.1 Terra
disagree about who says at least one line. Names are matched by who shares which lines,
so "Dad" and "Older Man" can be the same person.

That label is good but not perfect. On the 20 benchmark comics with a hand-checked key,
across 23 runs, it found 126 of 136 comics that had a mistake, with 12 false alarms. Of
five disagreements from the random sample checked by eye, Terra was right in four, and
the fifth was only a difference in naming.

**9.0% of comics are difficult, and 3.4% of spoken lines are in conflict.**

## What predicts it

AUC is the chance that a difficult comic scores above an easy one: 0.5 is guessing.
"Top 20%" is the share of conflicting lines found by redoing the 20% of comics with the
highest score. Model scores are out of fold, from repeated 5-fold cross-validation.

| Signal | AUC (90% range) | Top 10% | Top 20% | Top 30% |
| --- | --- | --- | --- | --- |
| Image and metadata only, logistic | 0.70 (0.65-0.74) | 37% | 45% | 57% |
| Number of spoken lines, nothing else | 0.77 (0.74-0.81) | 39% | 59% | 74% |
| All baseline features, logistic | 0.80 (0.76-0.83) | 43% | 61% | 72% |
| Muse Ember again, conflicts only | 0.74 (0.69-0.78) | 48% | 50% | 55% |
| Muse Ember low, conflicts only | 0.74 (0.69-0.78) | 52% | 54% | 57% |
| Qwen4 35B low, conflicts only | 0.80 (0.75-0.84) | 57% | 75% | 78% |
| **GLM 5.3 Flash high, conflicts only** | **0.84 (0.81-0.88)** | **57%** | **85%** | **86%** |
| GLM and baseline features, logistic | 0.88 (0.86-0.91) | 59% | 80% | 89% |
| All four screeners and features, forest | 0.94 (0.92-0.96) | 69% | 92% | 97% |

- **A cheap, worse model is the best single signal.** It needs no training: redo a comic
  if GLM disagrees with the baseline.
- **A different model beats a second run of the same one.** Muse Ember tends to repeat its
  own mistakes.
- **Longer conversations are harder**, mostly because there are more lines to get wrong.
  An earlier look at 20 comics missed this.
- The learned models add little over simple rules at 1,000 labels, 90 of them positive.

## What it would cost

For all 8,018 comics, on top of the baseline:

| Redo with Terra when | Comics redone | Conflicts caught | Screening | Terra | Total |
| --- | --- | --- | --- | --- | --- |
| GLM disagrees | 18% | 84% | $4 | $10 | **$14** |
| GLM or a second Muse Ember run disagrees | 20% | 92% | $14 | $11 | $25 |
| Always | 100% | 100% | none | $47 | $47 |

"Caught" is measured on the same 1,000 comics used to compare the rules, so expect
slightly less on the rest.

## Run it again

```bash
uv run smbc-scrape dataset --run 2026-12-baseline --compare \
    2026-12-sample-terra-low 2026-12-sample-ember-high 2026-12-sample-ember-low \
    2026-12-sample-glm-high 2026-12-sample-qwen-low
uv run python bench/difficulty.py out/datasets/2026-12-baseline \
    --reference 2026-12-sample-terra-low
```

## What the repair pass did

On 2026-12-28, GLM screened the 7,018 comics outside the sample and disagreed on 17.5% of
them, as the sample predicted. Terra redid those 1,226, plus 6 that GLM could not read
(`bench/repair-2026-12.txt`), as run `2026-12-repair-terra-low`. The total was $13.13.
