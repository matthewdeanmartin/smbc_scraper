# SMBC Scraper

`smbc_scraper` is a small, async-first toolkit for collecting SMBC comic data
from the official site and adjacent community sources.

The current CLI supports:

- `sync` to mirror every page, comic image and bonus panel from `smbc-comics.com`
- `transcribe` to turn the images into scripts, descriptions and explanations
- `wiki` for transcript scraping from `smbc-wiki.com`
- `ohnorobot` for transcript snippets driven by existing exports

The main outputs live in:

- `out\` for CSV, XLSX, and optional Parquet exports
- `data\html\...` for raw HTML snapshots
- `data\images\...` for main and votey panel images
- `.cache\` for cached HTTP responses

## Quick start

```bash
uv sync
uv run smbc-scrape sync
```

To transcribe, set `OPENROUTER_API_KEY` first. See [Transcription](transcription.md).

## Documentation map

- [Installation](installation.md) covers prerequisites and local setup.
- [Usage](usage.md) walks through each command and common workflows.
- [Transcription](transcription.md) explains the reading styles, costs and model
  choice.
- [Data layout](data-layout.md) documents outputs, filenames, and schemas.
- [Contributing](contributing.md) covers checks, docs tooling, and PR hygiene.
- [Prior art](PRIOR_ART.md) preserves and expands the project's existing link
  inventory.
- [Similar websites](similar-websites.md) explains the surrounding SMBC web
  ecosystem.
- [Source material](source-material.md) describes the upstream inputs and repo
  artifacts this project builds from.
