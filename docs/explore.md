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
| `inside.json` | Panel counts by position, speaker comparisons, clue matches, repeated titles and example IDs |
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

## Inside the joke

Open `/inside.html` on the local server. The main page links to it above the calendar.
`smbc_scraper/inside.py` computes the four comparisons during the usual explorer build.
The only extra data file is `inside.json`. Its examples and title groups use zero-based
row numbers in `comics.json`, sorted by date and slug. Publish the files together.

- **Panel timing.** Reconstruct every position from the main panel count, including
  trailing panels with no line rows. For each length from two to eight, count each
  feature at most once per panel. A panel can have both a caption and a question.
  Under random ordering, a position is a uniform draw from that strip. The expected
  share is the mean across positions. The range covers the middle 95% of 5,000
  simulated draws of one position per comic (seed 19). It's a reference for one
  position at a time, with no adjustment for browsing multiple features.
- **Last words.** Sort main speech by line number, trim and lowercase labels and
  keep two-label conversations with no empty speaker. Each label in at least 50
  eligible strips gets a row. The gap is the closing share minus the opening share
  in percentage points. A speaker doing both contributes zero to the difference.
- **Bonus clues.** Starting in 2015, use strips with lettering in the main comic and
  bonus panel and a nonempty hover text. Years need at least two eligible comics.
  Fit TF-IDF on all eligible main strips, using lowercase ASCII letter sequences of
  length two or more and scikit-learn's English stop list. Each clue competes against
  the same year's eligible main strips. Only a unique highest cosine similarity to
  its own strip wins. Uniform guessing would yield one expected hit per year.
  The gap is hover accuracy minus bonus accuracy in percentage points. This measures
  lexical overlap. Clue length, visual references and synonyms can affect the result.
- **Repeat titles.** Group exact titles except empty strings and ISO dates. Compare
  all unordered pairs within each title, skipping pairs with either map topic
  unclassified. For each pair calculate the probability of the same topic under
  random draws from the two years' classified, named comics, without replacement
  in a single year. Average those probabilities over pairs. Frequent titles get
  more weight, and pairs sharing a comic are dependent.

Paired 95% intervals use 5,000 bootstrap draws (seed 42). Resampling the counts of
the three possible differences per comic (−1, 0, +1) is equivalent to resampling
whole comics for this statistic. The clue scores and candidate pools stay fixed.
These ranges describe variation across comics, assuming independent strips. They
don't measure model error. The archive itself is a census.

For the December 28, 2026 sensitivity check, rerun `panel_positions`, `speakers`
and `match_extras` on `2026-12-baseline` instead of `best`. Derive `year` from
`date` and align features by slug. Of 8,018 main scripts, 5,786 were identical
across these two exports. The baseline gave 98 wordless sixth panels in 391
seven-panel strips, 168 closings in 221 two-speaker strips with God, and
702 hover versus 570 bonus matches in 4,222 trials. These are a sensitivity
check on the choice of run. The title experiment already uses baseline topics.

Some headings and captions in `index.html` and `inside.html` state findings in words.
Reread them after a rebuild.

## Other questions worth testing

The calendar, topic trends, broad changes in length, era vocabulary, cast totals
and similarity map already cover the most direct archive-wide comparisons. The
homepage also suggests weekday effects, topic streaks and predicting the year.
These follow-ups use different comparisons.

| Question | A way to test it |
| --- | --- |
| Does a silent beat set up a shorter ending? | Match on strip length and year, then compare final word counts with and without a penultimate pause. |
| Who answers a question with a question? | Collapse consecutive lines by one speaker into turns. Compare replies after questions and statements, resampling whole strips. |
| Do the opening words return at the end? | Compare rare shared words between first and last panels versus first and random interior panels of the same length. |
| Are closing words distinctive? | Use paired first and final panel word presence, a minimum frequency and false discovery control across words. |
| Who passes the conversation to whom? | Compare speaker transitions against shuffled turns with the same cast and line counts. |
| Do captions hand off to dialogue? | Count transitions among captions, signs, thoughts, speech and sound, separately inside and across panels. |
| Does the bonus continue the conversation? | Track whether the final speaker returns in the bonus, controlling for cast size and generic labels. |
| How much does clue length explain? | Rerun the retrieval comparison with equal token budgets for both clues and report coverage. |
| Which words disappear and come back? | Rank long gaps between uses relative to randomized placements at the same overall frequency. |
| Do recurring titles drift away from their original topic? | Compare early and late pairs within each title and weight each title equally. |
| Which holidays have a vocabulary of their own? | Compare a holiday window to nearby weeks across years, holding out years for a replication. |
| How much lettering fits in a drawing? | Estimate words per megapixel within width and year bands and inspect extreme strips. |
| Can the artwork predict dialogue density? | Train on color, edges and aspect ratio, test on held-out years and compare with an era-only baseline. |
| How robust are the findings to transcription? | Repeat the comparisons on shared strips from two runs and flag changes in direction or size. |
