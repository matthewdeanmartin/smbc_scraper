# smbc_scraper

Collect raw data from SMBC comics for noble causes, such as machine learning or
creative side projects.

- **Want charts?** [SMBC by the numbers](https://matthewdeanmartin.github.io/smbc_scraper/)
  has a word explorer, a map of every comic and tables to download. It lives in
  [`explore`](explore).
- **Want older scraped data?** See the [`gold_data`](gold_data) folder.
- **Want to read the comics as text?** Visit
  [SMBC for the Blind](https://matthewdeanmartin.github.io/smbc_for_the_blind/).

## Use

Clone the repo, install [uv](https://docs.astral.sh/uv/) and run `uv sync`. Then:

```bash
# Fetch every comic not on disk yet
uv run smbc-scrape sync
# Turn new images into scripts and explanations
uv run smbc-scrape transcribe --new --run 2027 --max-cost 5
# Export the best transcripts as flat tables
uv run smbc-scrape dataset --run best
```

`transcribe` needs an OpenRouter API key and costs money. Add its run name to `best.json`
when you are happy with it. [CONTRIBUTING.md](CONTRIBUTING.md)
covers setup, keys and checks.

## Learn more

- [Usage](docs/usage.md): every command
- [Transcription](docs/transcription.md): how images become text, and what it costs
- [Dataset](docs/dataset.md): the tables and their columns
- [Data explorer](docs/explore.md): how the charts are made
- [Data layout](docs/data-layout.md): files on disk
- [Prior art](docs/PRIOR_ART.md): other SMBC projects, copyright and permission

## SMBC for the Blind

[smbc_scraper](https://github.com/matthewdeanmartin/smbc_scraper) provided the data for
[SMBC for the Blind](https://github.com/matthewdeanmartin/smbc_for_the_blind), which turns
every comic into text for screen readers. Zach Weinersmith was asked for permission to
leave it up, and [he replied](https://bsky.app/profile/zachweinersmith.bsky.social/post/3n5qsxfyn2c2c):

[![Bluesky post by Zach Weinersmith saying "Awesome". It quotes Matthew Martin: "I generated SMBC for the blind, I'm requesting permission to leave it up. Thinking of doing SMBC for the deaf next."](docs/images/zach-weinersmith-awesome.png)](https://bsky.app/profile/zachweinersmith.bsky.social/post/3n5qsxfyn2c2c)

SMBC is copyright [Zach Weinersmith](https://www.smbc-comics.com). This is a fan project.
