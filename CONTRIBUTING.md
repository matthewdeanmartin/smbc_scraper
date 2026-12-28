# Contributing

Thanks for caring enough about weird comic scraping to improve it. Fork it, send a change,
and please run the checks before opening a PR.

## Setup

You need Python 3.14 or newer, [uv](https://docs.astral.sh/uv/), and `make` for the
shortcuts. This is a repo-first tool, not a PyPI package.

```bash
git clone https://github.com/matthewdeanmartin/smbc_scraper
cd smbc_scraper
uv sync
uv run smbc-scrape --help
```

`uv sync` installs the development tools too.

To transcribe, put an [OpenRouter](https://openrouter.ai/) key in `.env`, which git
ignores:

```bash
OPENROUTER_API_KEY=your-key
```

## What is not in git

The images and pages in `data/` (2.5 GB) and the transcripts and tables in `out/` are not
in git. `make sync` downloads the first. Transcripts cost money to remake, so back up
`out/runs/`.

Without them you can still run the tests and work on the page in `explore/`, whose tables
are committed.

## Checks

```bash
make check       # Lint, type checks and tests
make spellcheck
make docs-build
```

After changing a workflow, run `gh actions-lock` to update `.github/workflows/actions.lock`.

## Conventions

- Scrapers are async and log with `loguru`.
- HTTP requests go through the rate-limited `HttpClient`: `get` caches, `fetch` does not.
- Export columns follow the field order of `ComicRow`.
- Finished runs in `out/runs/` are never edited. Start a new run name and add it to
  `best.json`.
- `smbc_scraper/sources/that_github_repo.py` is run directly and is not a CLI command.

## Docs

Keep `README.md` short and put details in `docs/`. Update both, and the `Makefile`, when a
command changes. `make docs-serve` previews the docs and `make explore-serve` the charts.

`docs/PRIOR_ART.md` is a hand-collected list: add to it, but don't remove links.
