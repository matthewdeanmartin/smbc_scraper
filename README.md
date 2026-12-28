# smbc_scraper

Collect raw data from SMBC comics for noble causes, such as machine learning or
creative side projects.

You here for the data? See the [`gold_data`](gold_data) folder.

## Install

Clone the repo and run `uv sync`. This is a repo-first tool, not a PyPI package.

## Use

The CLI entrypoint is `uv run smbc-scrape`.

- Fetch every comic, bonus panel and page not on disk yet:
  `uv run smbc-scrape sync`
- Turn the images into scripts, descriptions and joke explanations:
  `uv run smbc-scrape transcribe --max-cost 5`
- Build and browse the accessible site: `make web-serve`. See
  [GitHub Pages](docs/website.md#publishing) to build from the bundled transcripts.

See the docs for the full workflow:

- [`docs/installation.md`](docs/installation.md)
- [`docs/usage.md`](docs/usage.md)
- [`docs/transcription.md`](docs/transcription.md)
- [`docs/data-layout.md`](docs/data-layout.md)
- [`docs/contributing.md`](docs/contributing.md)
- [`docs/PRIOR_ART.md`](docs/PRIOR_ART.md)
- [`docs/similar-websites.md`](docs/similar-websites.md)
- [`docs/source-material.md`](docs/source-material.md)

`smbc_scraper\sources\that_github_repo.py` is still a direct-run helper rather
than a CLI subcommand.

## Contributing

Fork it, send a change, and please run the checks before opening a PR.
