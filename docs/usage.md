# Usage

```bash
uv run smbc-scrape --help
```

All subcommands share these options, given before the subcommand:

- `--output-dir` for exported files, default `out`
- `--data-dir` for raw HTML and downloaded images, default `data`
- `--cache-dir` for cached wiki and Oh No Robot responses, default `.cache`
- `--max-rate` for requests per second to the scraped site, default `4`
- `--log-level` with `DEBUG`, `INFO`, `WARNING`, or `ERROR`

## Normal workflow

```bash
make sync                    # new pages, images and bonus panels
make transcribe MAX_COST=1   # new transcripts, for at most about a dollar
```

Every step only does what is missing, so all of them are safe to repeat or
interrupt.

The [SMBC for the Blind repository](https://github.com/matthewdeanmartin/smbc_for_the_blind)
builds and publishes the accessible website from a snapshot of these exports.

## Command reference

### `sync`

Reads the list of all comics from the site's archive page, then fetches each page,
main image and bonus panel that is not on disk yet, and rewrites
`out/smbc_ground_truth.*`.

```bash
uv run smbc-scrape sync
uv run smbc-scrape sync --limit 20
```

It exits with status 1 and lists the failures if anything could not be fetched.
A few images are missing on the site itself, so those are reported every time.

This replaces the older `smbc`, `smbc-all`, `smbc-missing`, `smbc-rebuild`,
`smbc-update` and `smbc-images` commands. They walked `index.php?id=N`, which
puts the latest comic's title on every page and never says where the archive ends.

### `transcribe`

See [Transcription](transcription.md).

### `wiki`

Scrape transcript-oriented data from the `smbc-wiki.com` MediaWiki API.

```bash
uv run smbc-scrape wiki --start-id 1 --end-id 7645
```

This is useful for transcript enrichment and bonus text that may not be
captured directly from the official site.

### `ohnorobot`

Generate search queries from the titles in existing exports and pull transcript
snippets from Oh No Robot.

```bash
uv run smbc-scrape ohnorobot --limit 100
```

This command expects at least one of these to exist in `out/`:

- `smbc_ground_truth.csv`
- `smbc_wiki.csv`

## One direct-run helper

`smbc_scraper/sources/that_github_repo.py` is not wired into the CLI. It is a
separate helper for parsing markdown content from another SMBC-related dataset.
