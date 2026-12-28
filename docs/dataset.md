# Dataset

`make dataset`, or for all options:

```bash
uv run smbc-scrape dataset --run 2026-12-baseline --compare 2026-12-sample-terra-low
```

`--run best` takes the best transcript of each comic, as ranked by `best.json`.

This writes flat tables to `out/datasets/<run>/`, each as CSV and Parquet. They all join
on `slug`. Prefer Parquet: it keeps dates and empty strings as they are.

```python
import pandas as pd

lines = pd.read_parquet("out/datasets/best/lines.parquet")
lines[lines.speaker == "God"].text.sample(5)
```

## Tables

**`comics`**: one row per comic. `slug`, `date`, `title`, `url`, `hover_text`, `script`,
`votey_script`, `description`, `explanation`, `uncertain`, `has_votey`, `run`, `model`,
`cost_usd`. `run` and `model` say where the transcript came from.

**`lines`**: one row per line of text. `slug`, `line` (order in the comic), `part` (`main`
or `votey`), `panel`, `kind` (`speech`, `thought`, `caption`, `sign`, `sound`), `speaker`,
`text`.

**`features`**: one row per comic, all numbers, ready for a model.

| Columns | Known | Meaning |
| --- | --- | --- |
| `year`, `weekday`, `title_words`, `hover_words`, `has_votey` | Before transcribing | Metadata |
| `img_width`, `img_height`, `img_aspect`, `img_kilobytes` | Before | Size |
| `img_black`, `img_white`, `img_color`, `img_edges` | Before | Share of black and white pixels, mean colorfulness, share of sharp edges |
| `t_panels`, `t_characters`, `t_speakers` | After | Counts |
| `t_spoken_lines`, `t_captions`, `t_signs`, `t_sounds`, `t_words`, `t_action_words` | After | Counts |
| `t_speaker_changes`, `t_max_lines_in_panel`, `t_multi_balloon_panels`, `t_multi_speaker_panels` | After | How tangled the dialogue is |
| `t_look_similarity` | After | Word overlap of the two most alike characters' looks |
| `t_silhouette`, `t_uncertain`, `t_speaker_doubts` | After | Silhouettes mentioned; doubts listed, and those about speakers |
| `t_reasoning_tokens`, `t_answer_tokens` | After | How long the model thought and wrote |

**`agreement`**: one row per comic and compared run. `lines` found in both, `conflicts`
given to different characters, `unmatched` found in only one. This is the label for
[difficulty](difficulty.md).

`dataset.json` records the source runs and row counts.

## Things to know

- **Speaker names are only meaningful within one comic.** "Man" in two comics is two men.
- Early comics have dates as slugs and titles. Excel turns them into dates; Parquet and
  pandas don't.
- `hover_text` is empty where the site only repeats the title.
- Everything in a transcript was written by a model and may be wrong.
- Comics are copyright Zach Weinersmith. Don't publish the text tables without
  permission.

## The best transcript

`best.json` lists runs from least to most trusted. Each comic comes from the last run
that has it. To improve `--run best`, start a new run and add it to the end of the list.
Nothing older changes. The [website](https://github.com/matthewdeanmartin/smbc_for_the_blind)
keeps a separate snapshot of the transcripts and ranking.

`make transcribe RUN=2027 MAX_COST=1` transcribes comics that no listed run has.

## Runs

A run is one model, one effort and one prompt over a set of comics, in
`out/runs/<name>/`:

- `transcripts.jsonl`: accepted transcripts, with the image hashes, provider and cost
- `raw/transcripts.jsonl`: every answer as received, including unusable ones
- `manifest.json`: the settings and the full prompt
- `comics.csv`: the comics table as it was when the run started

The finished December 2026 runs are read-only, with checksums in
`out/runs/SHA256SUMS`. Transcribe newer comics under a new run name.

Files are only ever added to. `transcribe` refuses to continue a run with different
settings. `out/` is not in git, so runs need their own backup.
