# Comics benchmark

Which vision model turns a comic into a correct script, and for how much? Run on
2026-12-28 through OpenRouter, with the same prompt and schema that
`smbc-scrape transcribe` uses.

**Winner: Muse Ember 1.1 at high effort.** It makes about half as many speaker
mistakes as GPT-6 Luna, the model to beat, for about 30% less. GPT-6.1 Terra is
more accurate still, at about 4.6 times the price.

## Results

20 comics with 162 hand-checked speaking lines. Sorted by average wrong speakers.

| Model | Effort | Wrong speakers, each run | Words missed | $ per 1,000 | $ for all 8,018 |
| --- | --- | --- | --- | --- | --- |
| GPT-6.2 Sol | low | 2, 2 | 0.2% | 11.45 | 92 |
| GPT-6.1 Terra | low | 2, 2 | 0.0% | 7.19 | 58 |
| Claude Sonnet 5.6 (a) | low | 3 | 0.1% | 21.97 | 176 |
| **Muse Ember 1.1** | **high** | **4, 3, 9** | **0.1%** | **1.57** | **13** |
| Muse Ember 1.1 | xhigh | 4, 7 | 0.2% | 2.02 | 16 |
| Muse Ember 1.1 | medium | 6, 10 | 0.2% | 1.01 | 8 |
| Gemini 3.8 Flash | low | 9 | 0.2% | 6.36 | 51 |
| Mistral 5 Flash (b) | high | 6, 15 | 0.1% | 2.58 | 21 |
| DeepSeek V4.1 Flash 1214 (b) | high | 11 | 3.2% | 2.13 | 17 |
| Qwen4 Max (b) | low | 11 | 0.0% | 11.76 | 94 |
| GPT-6 Luna (c) | high | 10, 11, 15 | 0.1% | 2.19 | 18 |
| Inkling 2 Small | high | 12 | 0.6% | 6.82 | 55 |
| Claude Haiku 5.5 (a) | medium | 15 | 0.1% | 1.85 | 15 |
| Muse Ember 1.1 | low | 16 | 0.1% | 0.69 | 6 |
| Claude Haiku 5.5 (a) | low | 17 | 0.3% | 1.05 | 8 |
| GPT-6 Luna Pro | high | 20 | 0.3% | 6.40 | 51 |
| MiniMax M3.1 Flash | high | 20 | 1.0% | 2.17 | 17 |
| Muse Glimmer 1.5 | high | 22 | 0.6% | 7.10 | 57 |
| GPT-6 Luna (a) | medium | 23 | 0.3% | 1.48 | 12 |
| GLM 5.3 Flash (b) | high | 25 | 1.5% | 0.79 | 6 |
| Qwen4 35B A3B | high | 28 | 0.9% | 1.42 | 11 |
| Qwen3.8 27B | medium | 31 | 0.3% | 3.40 | 27 |
| Kimi K3.2 Flash | high | 31 | 0.2% | 1.61 | 13 |
| GPT-6 Luna (a) | low | 33 | 0.7% | 0.91 | 7 |

- (a) From an earlier round, whose prompt gave every comic the wrong title.
- (b) One of the 20 comics failed, in the first run for Mistral.
- (c) The first of the three runs is from round (a).

Costs are what OpenRouter charged in each model's first run in the final round.
Repeat runs were often cheaper, because the images were already cached, but a real
run sees each comic once.

## What the numbers mean

- **Wrong speakers** is the number to watch. Every decent model reads the words.
  Giving a line to the wrong character is what ruins a joke.
- **Words missed** is against the words that at least four of six earlier runs
  agreed on.
- **The comics are harder than average.** Ten of the 20 were picked because models
  disagreed about them. Expect fewer mistakes per comic across the archive.
- **Small differences are noise.** The same model varied by up to nine mistakes
  between runs, and most models had only one run. Differences of three or four
  don't mean much.

## What we learned

- Reasoning effort matters more than anything in the prompt. Luna went from 33
  wrong at low to about 12 at high. Muse Ember levels off at high.
- Sol, Terra and Sonnet do well even at low effort. Higher was not tried.
- "Pro" did not help: Luna Pro cost three times as much as Luna and did worse.
- Making a model write down where each balloon's tail points did not help Luna.
- Jokes that depend on misspelling are at risk. Luna turned "exspired" into
  "expired" until the prompt told it not to.
- The same few lines beat nearly everyone, such as the first panel of `enhance-2`,
  where the balloon points at a woman and the angry man looks like the speaker.

## Muse Ember on hard comics

It also did the 52-comic test set, which has comics up to 10,000 pixels tall, charts
and very early drawings. All 52 succeeded, at $1.27 per 1,000. Compared with Sonnet it
missed text in two comics worth knowing about:

- `the-painting`: some tiny handwritten diary entries, which it listed under
  `uncertain`. Two other runs read them.
- `bah-4`: a promotional banner after the comic, which it chose to skip.

## Cheaper still

OpenRouter's batch mode costs half as much and is offered for Luna, Terra and Sol, but
not for Muse Ember. It takes only public image URLs, so it would need separate code,
and tall comics could not be cut up first. Terra in batch mode would be about $29
for everything. This was not tried.

## Run it again

`bench/key.json` holds the answer key and `bench/slugs.txt` the comics.

```bash
mkdir -p bench/out && cp out/smbc_ground_truth.csv bench/out/
uv run smbc-scrape --output-dir bench/out transcribe --model MODEL --effort high \
    --max-cost 0.25 --slugs-file bench/slugs.txt
uv run python bench/score.py -v bench/out/transcripts/*.jsonl
```

`-v` lists each wrong line. Read that list for a new model: a character name the
patterns in `key.json` don't recognise shows up as `?Name` and counts as wrong. Raw
answers from these runs are in `bench/out/`, which is not committed.
