# Data explorer

[SMBC by the numbers](https://matthewdeanmartin.github.io/smbc_scraper/) is a public page
of charts for general readers. It is plain HTML, CSS and JavaScript in `explore/`, with no
build step and no outside requests.

```bash
make dataset        # Only after new transcripts
make explore        # Rebuild explore/tables/ from out/datasets/
make explore-serve  # http://localhost:8080
```

`out/` is not in git, so the tables are built on a machine that has it and committed. The
**Deploy data explorer** workflow then publishes the folder. It runs by hand from the
Actions tab.

## What is published

Counts, titles, dates and links. Never dialogue, hover text, descriptions, explanations
or images. Words in fewer than 5 comics and phrases in fewer than 10 are left out. See
[Prior art](PRIOR_ART.md#copyright-and-permission) for the reasons.

| File in `explore/tables/` | Contents |
| --- | --- |
| `comics.csv` | One row per comic, with its topic and measurements |
| `word_counts.csv` | Comics using each word or phrase, by year |
| `summary.json` | Everything behind the story charts, with 95% ranges |
| `words.json`, `comics.json` | The same data as the CSVs, plus map positions and closest relatives, for the page |

## How the numbers are made

- **Topic shares** match the word lists in `THEMES` against the lettering, bonus panels
  included. "God" leaves out exclamations: they are more than half of all mentions.
- **Words of each period** are ranked by how unusual their share of comics is, with rare
  words held back.
- **Map topics, positions and relatives** come from the joke explanations. They use only
  the baseline run, because the best transcripts mix two models with different writing
  styles. Topics are named by hand in `TOPICS`. If a rebuild finds different topics, it
  stops and prints them so the names can be updated.
- **Dates** are the site's own. Some comics were posted late in batches, such as 13 on
  2025-03-05, so an empty day is not always a missed day.

Some headings and captions in `index.html` state findings in words. Reread them after a
rebuild.
