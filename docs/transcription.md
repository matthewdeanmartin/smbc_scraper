# Transcription

`smbc-scrape transcribe` sends each comic, its bonus panel, and its hover text to
a vision model in one request, and stores the answer as structured data.

## Three reading styles

| Style | Source | For |
| --- | --- | --- |
| Script | `panels`, `votey_panels` | Hearing the comic: `Man: I hate Mondays.` |
| Description | `description` | Knowing what it looks like |
| Explanation | `explanation` | Having read it and still not getting it |

The script leads because it keeps the comic's timing. Its stage directions are
limited to what the joke needs.

## Running it

Set `OPENROUTER_API_KEY` in `.env`, then:

```bash
uv run smbc-scrape transcribe --run 2027 --new --max-cost 5
uv run smbc-scrape transcribe --max-cost 1 --slugs-file some-slugs.txt
```

- `--max-cost` is required. The run stops starting new comics at that amount.
- Each comic is saved as it arrives. Run the command again to continue.
- Failed or cut-off answers are reported, not saved, so the next run retries them.
- A comic is redone if its bonus panel was downloaded after it was transcribed.
- `--run` names a protected set of results in `out/runs/`. See [Dataset](dataset.md#runs).
  Without it, answers go to a scratch file per model in `out/transcripts/`.

Comics taller than 1,700 pixels are cut between panels first, because vision APIs
shrink tall images until the lettering is unreadable.

## Model choice

The default is Muse Ember 1.1 at high effort, about $1.60 per 1,000 comics. See the
[comics benchmark](comics_bench.md) for 18 models compared.

It still gives some lines to the wrong character, and results vary between runs.
