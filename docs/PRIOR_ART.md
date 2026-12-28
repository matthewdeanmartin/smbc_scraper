# Prior art

This file keeps the original project link list, but with a little structure and
commentary so it is useful as working context instead of just a scratchpad.

The goal is not to claim that every link is a direct dependency. Some are
datasets, some are search tools, some are viewers, and some are projects that
show how people have reused or extended SMBC material.

## Full datasets and mirrors

- <https://github.com/fricklerhandwerk/smbc>

This is the "that GitHub repo" dataset mentioned in the root README. In this
repo it remains adjacent source material rather than a first-class CLI command;
`smbc_scraper\sources\that_github_repo.py` is the direct-run helper for parsing
that style of markdown content.

## Download-all and scraper projects

- <https://github.com/sankalp-sangle/SMBC-Download>
- <https://github.com/baisakhic/smbc-comic-downloader>
- <https://github.com/HiiYL/smbc-comics-downloader> - Ruby implementation
- <https://github.com/chadharaghav/comic-scraper>

These projects are useful comparison points for archive downloading, image
fetching, and project scope. They mostly focus on "get every comic locally,"
while this repo also tries to normalize data into repeatable exports, keep raw
HTML, and support enrichment flows like wiki transcripts, Oh No Robot snippets,
and OCR output.

## Search engines and community lookup tools

- <https://vikramkashyap.com/smbc_search.php>
- <https://www.ohnorobot.com/index.php?comic=137>
- <https://smbc-wiki.com/index.php/Main_Page>

These sites matter because they solve adjacent problems:

- search by phrase or remembered snippet
- crowd-maintained transcript and metadata discovery
- alternate ways to find a comic when the official archive alone is not enough

In practice, this repo uses the same ecosystem for enrichment:

- `wiki` pulls transcript-oriented data from `smbc-wiki.com`
- `ohnorobot` uses existing exports to generate queries against Oh No Robot

## RSS, wallpaper, and viewer projects

- <https://github.com/smbc-rss-plus/smbc-rss-plus>
- <https://github.com/swopnilnep/smbc>
- <https://github.com/firebluetom/React-Native-SMBC-Comics>
- <https://github.com/mina86/emotional-hacking/tree/master> - includes display
  and aspect-ratio experimentation

These show another class of prior art: once people have reliable comic URLs and
images, they build readers, feeds, or custom presentation layers. That is a
helpful reminder that this repo's exports are not only for scraping, but also
for downstream browsing, indexing, and accessibility work.

## Projects inspired by SMBC

- <https://github.com/OpenBagTwo/MarketWatch>
- <https://github.com/Zirak/ConceptionConnection>
- <https://github.com/TomJB1/news-and-stocks-fun>
- <https://github.com/actozzo/FreedomNurbler>
- <https://github.com/likuilin/ticktacktoek>
- <https://github.com/rbarghou/django-kriegspiel-tick-tac-toe>
- <https://github.com/adamisom/smbc-fourier>
- <https://github.com/mikemxm/centimeter-encoding>

This last bucket is intentionally broad. Not every project here is a scraper or
dataset. The value is that it shows the wider "things people built because of
SMBC" landscape, which is useful when thinking about downstream consumers,
research directions, or fun side quests.

## Copyright and permission

SMBC is copyright Zach Weinersmith. There is no archive-wide open license, unlike xkcd.
Permission has been given project by project, and he has been friendly to fan projects
that help people find, read and understand the comic.

† marks claims from a December 2026 research chat that we could not confirm ourselves.
Everything else here was checked on 2026-12-28.

### What Zach has said

| Date | Project | His words | Source |
| --- | --- | --- | --- |
| 2021-05-25 | Transcribe SMBC | "Feel free! Sounds cool." | [Quoted by the project](https://github.com/fricklerhandwerk/smbc) |
| 2026-07-07 | SMBC Search | "Some lovely internet person made SMBC searchable: smbc-search.com" | [His post](https://bsky.app/profile/zachweinersmith.bsky.social/post/3mq2zfmbvo227) |
| 2026-12-28 | SMBC for the Blind | "Awesome" | [His post](https://bsky.app/profile/zachweinersmith.bsky.social/post/3n5qsxfyn2c2c) |

The last one quotes a post asking permission to leave
[SMBC for the Blind](https://matthewdeanmartin.github.io/smbc_for_the_blind/) up. That
site publishes scripts, picture descriptions and joke explanations. The exchange did not
mention comic images, bulk transcript downloads or training models, so ask again before
doing any of those.

Explain SMBC's About page also reports his permission.†

### Search, explanation and transcription projects

| Project | What it does | Permission or license |
| --- | --- | --- |
| [SMBC Search](https://smbc-search.com) ([source](https://github.com/hjorthjort/smbc-search)) | Searches dialogue, hover text, bonus panels and descriptions. Shows small blurred thumbnails so results don't replace the comic | Promoted by Zach. No software license |
| [Explain SMBC](https://www.explainsmbc.com/) | Wiki in the style of Explain xkcd, with AI-generated explanations of 7,776 comics† | Reports permission† |
| [Transcribe SMBC](https://fricklerhandwerk.github.io/smbc/) ([source](https://github.com/fricklerhandwerk/smbc)) | Volunteer transcripts in markdown | Permission quoted above. No license |
| [SMBC Wiki](https://smbc-wiki.com/index.php/Main_Page) | Machine transcripts with community editing. Started in 2022, restored in 2023† | None stated on its main page |
| [Oh No Robot](https://www.ohnorobot.com/index.php?comic=137) | Ryan North's transcript search, covering 2,393 SMBC episodes | Transcripts are copyright their owners |
| [Oh Yes Robot](https://ohyesrobot.ordoliberal.com) | Transcripts and descriptions, used as a source by SMBC Search | Unknown |
| [OCR spreadsheet](https://docs.google.com/spreadsheets/d/1CH3NX_xKOx-VIPZqp5GkCTHdS7QDsmg7w9Q71Z-aRT0) | [Machine transcript](https://www.reddit.com/r/SMBCComics/comments/dqyzhi/finding_smbc_comics_via_text) by Reddit user v4lue4dded, 2019 | None found |
| Vikram Kashyap's search | Older search engine, linked above | Unknown. It did not load |
| SMBC forum transcripts | A handful of strips transcribed by NeatNit | None found |

### Licenses of the download and viewer projects

A software license covers the code, not the comics it downloads. A public repository with
no license is not open source.

| Project | Software license |
| --- | --- |
| [HiiYL/smbc-comics-downloader](https://github.com/HiiYL/smbc-comics-downloader) | MIT |
| [chadharaghav/comic-scraper](https://github.com/chadharaghav/comic-scraper) | GPL-3.0 |
| [Dosage](https://github.com/webcomics/dosage) | MIT |
| SMBC-Download, smbc-comic-downloader, smbc-rss-plus, swopnilnep/smbc, React-Native-SMBC-Comics, emotional-hacking | None found |

Dosage, a downloader for many webcomics, sets a useful norm. It says it is for personal
use, warns against republishing strips, and tells artists how to opt out.

### One comic is Creative Commons

The [March 25, 2008 comic](https://commons.wikimedia.org/wiki/File:SMBC_comic_25_March_2008,_with_caption.png)
is on Wikimedia Commons under CC BY-SA 3.0, with permission on file there. Its bonus panel
is not included.

### Case law on indexing

These US cases are often cited for search and analysis of copyrighted work. This is
background, not legal advice.

| Case | Finding |
| --- | --- |
| *Kelly v. Arriba Soft*, 336 F.3d 811 (9th Cir. 2003) | Search engine thumbnails were fair use |
| *Perfect 10 v. Amazon.com*, 508 F.3d 1146 (9th Cir. 2007) | Google's thumbnails were likely fair use |
| *Authors Guild v. HathiTrust*, 755 F.3d 87 (2d Cir. 2014) | Full-text search, and access for print-disabled readers, were fair use |
| *Authors Guild v. Google*, 804 F.3d 202 (2d Cir. 2015) | Scanning books for search and short snippets was fair use |

The common thread is that an index points to a work and does not replace it. Hiding text
with CSS, or blurring an image, does not help if the full text is still sent to the
browser. The accessibility exemption in 17 U.S.C. § 121 only covers certain organizations,
so a fan site should not assume it applies.

### What this repo publishes

The [data explorer](explore.md) follows that thread. It publishes counts, titles, dates
and links to the original comics. It has no images, scripts, descriptions or explanations.

## Academic datasets

- [PixelHumor](https://github.com/Social-AI-Studio/PixelHumor), from
  [Humor in Pixels](https://arxiv.org/abs/2509.12248) (Findings of EMNLP 2025)

About 2,800 comics from seven series, SMBC among them, annotated to test how well
multimodal models understand online comics. Models put panels in the right order only 61%
of the time. The authors say the comics belong to their owners and that the work is for
research only. It is the closest academic relative of this repo's machine-written
transcripts and explanations.

## How this repo differs

Compared with the links above, `smbc_scraper` currently emphasizes:

- multiple upstreams instead of a single source
- normalized tabular exports in `out\`
- preserved HTML and image assets in `data\`
- incremental updates via `out\smbc_ground_truth_state.json`
- optional OCR and accessibility descriptions for saved images
