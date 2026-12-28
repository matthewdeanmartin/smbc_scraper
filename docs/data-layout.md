# Data layout

## Directory structure

The scraper uses three working directories by default. None of them is in git:

- `out\` for exports, transcripts and datasets
- `data\` for raw HTML and images
- `.cache\` for cached HTTP responses

## Exported files

Most scrapers write a common `ComicRow` export using:

- CSV
- XLSX
- Parquet

Typical files:

- `out\smbc_ground_truth.csv`
- `out\smbc_ground_truth.xlsx`
- `out\smbc_ground_truth.parquet`
- `out\smbc_wiki.csv`
- `out\ohnorobot.csv`

## Raw HTML

Official-site scrapes persist HTML snapshots under:

- `data\html\YYYY\MM\DD\<slug>.html`
- `data\html\misc\<slug>.html` for undated pages

## Downloaded images

Official-site images are saved under:

- `data\images\YYYY\MM\DD\<slug>-main.<ext>`
- `data\images\YYYY\MM\DD\<slug>-votey.<ext>`
- `data\images\misc\<slug>-main.<ext>` when a date cannot be inferred

The bonus panel is called the "votey". About 20 posts, mostly book news, have none.

## `ComicRow` schema

Most exports share the `ComicRow` columns below.

| Column | Required | Meaning |
| --- | --- | --- |
| `url` | Yes | Canonical SMBC URL |
| `slug` | Yes | Comic identifier, usually a slug or legacy ID |
| `comic_text` | No | Transcript or text snippet |
| `hover_text` | No | Hover text from the main panel |
| `votey_text` | No | Bonus panel text or transcript |
| `date` | No | Publication date |
| `page_title` | No | Comic title from the archive page, or the HTML page title for other sources |
| `source` | Yes | Source label such as `smbc`, `smbc-wiki`, or `ohnorobot` |
| `transcript_quality` | No | Source-specific transcript quality flag |

Rows are sorted chronologically when possible, then by slug and URL, to keep
exports stable across reruns.

## Datasets and charts

- `out\datasets\<run>\` has the flat tables described in [Dataset](dataset.md)
- `explore\tables\` has the public tables behind the [data explorer](explore.md), and is
  in git

## Transcripts

`out\runs\<name>\transcripts.jsonl`, or `out\transcripts\<model>-<effort>.jsonl` for
experiments, has one JSON object per comic. For flat tables, see [Dataset](dataset.md). If a slug
appears twice, the later line counts.

| Field | Meaning |
| --- | --- |
| `slug` | Joins to `ComicRow` |
| `model`, `effort`, `prompt_version`, `created_at` | Where it came from |
| `has_votey` | Whether a bonus panel image was sent |
| `cost_usd`, `prompt_tokens`, `completion_tokens` | What it cost |
| `transcript.characters` | `name` and `look` of each character |
| `transcript.panels`, `transcript.votey_panels` | `action`, and `lines` with `kind`, `speaker`, `text` |
| `transcript.description`, `transcript.explanation` | Prose |
| `transcript.uncertain` | What the model was unsure of |

`kind` is `speech`, `thought`, `caption`, `sign` or `sound`.

`out\smbc_vision_variants.csv` is the abandoned Gemini pass from March 2026. Nothing
reads it any more.
