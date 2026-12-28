# SMBC Scraper

`smbc_scraper` collects data about the comic
[Saturday Morning Breakfast Cereal](https://www.smbc-comics.com): the images, what they
say, and numbers about them.

To see what the data looks like, visit
[SMBC by the numbers](https://matthewdeanmartin.github.io/smbc_scraper/). To read the
comics as text, visit
[SMBC for the Blind](https://matthewdeanmartin.github.io/smbc_for_the_blind/), which is
built from this data.

## Quick start

```bash
uv sync
uv run smbc-scrape sync
```

## Commands

| Command | What it does |
| --- | --- |
| `sync` | Mirrors every page, comic image and bonus panel from smbc-comics.com |
| `transcribe` | Turns the images into scripts, descriptions and explanations |
| `dataset` | Exports the transcripts as flat CSV and Parquet tables |
| `wiki` | Fetches transcripts from smbc-wiki.com |
| `ohnorobot` | Fetches transcript snippets from Oh No Robot |

## Documentation

- [Installation](installation.md)
- [Usage](usage.md): each command and the normal workflow
- [Transcription](transcription.md): reading styles, costs and model choice
- [Comics benchmark](comics_bench.md): vision models compared
- [Dataset](dataset.md): tables, columns and runs
- [Difficulty](difficulty.md): which comics need a better model
- [Data explorer](explore.md): how the public charts are made
- [Data layout](data-layout.md): files on disk
- [Contributing](contributing.md)
- [Prior art](PRIOR_ART.md): other projects, copyright and permission
- [Similar websites](similar-websites.md)
- [Source material](source-material.md): where the data comes from
