# Website

`make web-serve` builds SMBC for the Blind and serves it at <http://localhost:8080>.
The generator is `blind_smbc/generator.py`; the output is plain files in
`blind_smbc/dist/`.

## Principles

- **Reading order first.** The HTML order is the order it should be heard in: script,
  bonus panel, hover text, links to more comics, then the description and explanation.
  The two-column layout is only CSS.
- **Nothing hidden.** No accordions or tabs. Each part has a heading to jump to or past.
- **No JavaScript on comic pages.** Only search uses it, and without it the search form
  goes to DuckDuckGo limited to this site.
- **Every page can be found.** Each has its own title, description, canonical address and
  a plain link to it. There is a sitemap, an Atom feed, and schema.org data that credits
  the original comic and its author.

## Look

The styles are the [US Web Design System](https://designsystem.digital.gov/) with our own
theme, compiled to one small file. We use none of its JavaScript, so avoid components that
need it. Edit `blind_smbc/uswds/site.scss`, then run `make web-css`, which needs Node.
The compiled `static/site.css` is committed, so building the site does not.

Colors follow the reader's light or dark setting.

## Characters

`CHARACTERS` in the generator groups comics by who speaks. Speaker names are made up for
each comic, so only add names that mean the same everywhere, like God or Batman.

## Checking accessibility

`make test` checks headings, titles, descriptions, links and reading order. Before a big
change, also run [axe](https://github.com/dequelabs/axe-core) on one page of each kind, in
light and dark and at 320 pixels wide. On 2026-12-28 that found no problems on 11 kinds of
page. It has not been tried with a real screen reader yet.

## Publishing

Get the author's permission before publishing the transcripts or the site. Set
the repository's Pages source to GitHub Actions, then run **Deploy Blind SMBC Site
to GH Pages** manually from the Actions tab.

The workflow unpacks `blind_smbc/site-data.zip` into the runner's empty `out/`.
The archive contains `smbc_ground_truth.csv` and the accepted transcripts for each
run in `best.json`. It excludes comic images, raw responses and billing details.
Only the generated `blind_smbc/dist/` goes to Pages.

To reproduce the Pages build locally without overwriting your own runs, use a
separate directory for the bundled data.

```bash
uv run python -m zipfile -e blind_smbc/site-data.zip .cache/pages
uv run python blind_smbc/generator.py --data .cache/pages
```

After updating the comic index, transcripts or ranked runs, refresh the archive
from your local `out/` with `uv run python blind_smbc/package_data.py`. Include the
updated archive with the changes. Keep your original runs for research and backups.
