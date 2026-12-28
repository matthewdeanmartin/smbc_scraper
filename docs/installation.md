# Installation

You need Python 3.14 or newer and [uv](https://docs.astral.sh/uv/). Run it from a clone:
it is not published as a package.

```bash
git clone https://github.com/matthewdeanmartin/smbc_scraper
cd smbc_scraper
uv sync
uv run smbc-scrape --help
```

Only `transcribe` needs an API key: set `OPENROUTER_API_KEY` in the environment or in
`.env`. See [Transcription](transcription.md).

To change the code, see
[CONTRIBUTING.md](https://github.com/matthewdeanmartin/smbc_scraper/blob/main/CONTRIBUTING.md).
