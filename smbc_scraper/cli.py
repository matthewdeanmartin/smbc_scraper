"""Command line: mirror the site, transcribe it, export the dataset."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from dotenv import load_dotenv
from loguru import logger
from rich.console import Console

from smbc_scraper.best import load_best
from smbc_scraper.core.http import HttpClient
from smbc_scraper.core.logging import setup_logging
from smbc_scraper.dataset import build_dataset
from smbc_scraper.export import load_comics, save_comics
from smbc_scraper.sources.ohnorobot import OhNoRobotScraper
from smbc_scraper.sources.smbc import SmbcScraper
from smbc_scraper.sources.smbc_wiki import SmbcWikiScraper
from smbc_scraper.transcribe import (
    DEFAULT_EFFORT,
    DEFAULT_MODEL,
    Transcriber,
    find_comics,
    get_api_key,
    open_run,
    openrouter_client,
    transcripts_path,
)

console = Console()
COMICS = "smbc_ground_truth"


def positive_int(value: str) -> int:
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("must be > 0")
    return number


def positive_float(value: str) -> float:
    number = float(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("must be > 0")
    return number


async def run_sync(args: argparse.Namespace) -> bool:
    client = HttpClient(cache_dir=args.cache_dir, rate_limit=args.max_rate)
    try:
        rows, report = await SmbcScraper(client, args.data_dir).sync(
            load_comics(args.output_dir / f"{COMICS}.csv"),
            limit=args.limit,
            concurrency=args.concurrency,
        )
    finally:
        await client.close()
    save_comics(rows, args.output_dir, COMICS)
    console.print(
        f"Archive lists {report.archive_total} comics; {len(rows)} known here.\n"
        f"Fetched {report.pages_fetched} pages and {report.images_fetched} images.\n"
        f"{len(report.no_votey)} comics have no bonus panel."
    )
    for label, items in (
        ("Pages", report.failed_pages),
        ("Images", report.failed_images),
    ):
        if items:
            console.print(f"[red]{label} that failed ({len(items)}):[/red] {items}")
    return not (report.failed_pages or report.failed_images)


async def run_transcribe(args: argparse.Namespace) -> bool:
    rows = load_comics(args.output_dir / f"{COMICS}.csv")
    if args.slugs_file:
        wanted = args.slugs_file.read_text(encoding="utf-8").split()
        by_slug = {row.slug: row for row in rows}
        if unknown := [slug for slug in wanted if slug not in by_slug]:
            raise ValueError(f"Unknown slugs in {args.slugs_file}: {unknown}")
        rows = [by_slug[slug] for slug in wanted]
    if args.new:
        known = load_best(args.output_dir)
        rows = [row for row in rows if row.slug not in known]
    comics = find_comics(rows, args.data_dir)[::-1]  # newest first
    if args.limit:
        comics = comics[: args.limit]
    if args.run:
        output = open_run(
            args.output_dir,
            args.run,
            args.model,
            args.effort,
            args.output_dir / f"{COMICS}.csv",
        )
    else:
        output = transcripts_path(args.output_dir, args.model, args.effort)
    async with openrouter_client(get_api_key()) as client:
        report = await Transcriber(client, args.model, args.effort).run(
            comics,
            output,
            max_cost=args.max_cost,
            concurrency=args.concurrency,
            redo=args.redo,
        )
    console.print(
        f"Transcribed {report.done} comics for ${report.cost_usd:.4f} into {output}"
    )
    if report.failed:
        console.print(f"[red]Failed ({len(report.failed)}):[/red] {report.failed}")
    if report.stopped:
        console.print(f"[red]Stopped early: {report.stopped}[/red]")
    return not (report.failed or report.stopped)


async def run_dataset(args: argparse.Namespace) -> bool:
    tables = build_dataset(args.output_dir, args.data_dir, args.run, args.compare)
    for name, table in tables.items():
        console.print(f"{name}: {len(table)} rows, {len(table.columns)} columns")
    console.print(f"Written to {args.output_dir / 'datasets' / args.run}")
    return True


async def run_wiki(args: argparse.Namespace) -> bool:
    client = HttpClient(cache_dir=args.cache_dir, rate_limit=args.max_rate)
    try:
        rows = await SmbcWikiScraper(client).scrape_id_range(args.start_id, args.end_id)
    finally:
        await client.close()
    save_comics(rows, args.output_dir, "smbc_wiki")
    return True


async def run_ohnorobot(args: argparse.Namespace) -> bool:
    client = HttpClient(cache_dir=args.cache_dir, rate_limit=args.max_rate)
    try:
        rows = await OhNoRobotScraper(client).scrape(
            input_dir=args.output_dir, limit=args.limit
        )
    finally:
        await client.close()
    save_comics(rows, args.output_dir, "ohnorobot")
    return True


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="smbc-scrape", description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("out"))
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--cache-dir", type=Path, default=Path(".cache"))
    parser.add_argument(
        "--max-rate",
        type=positive_float,
        default=4.0,
        help="Requests per second to the scraped site.",
    )
    parser.add_argument(
        "--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"]
    )
    commands = parser.add_subparsers(dest="command", required=True)

    sync = commands.add_parser(
        "sync", help="Fetch every page and image missing from the local mirror."
    )
    sync.add_argument(
        "--limit", type=positive_int, help="Fetch at most this many comics."
    )
    sync.add_argument("--concurrency", type=positive_int, default=4)
    sync.set_defaults(func=run_sync)

    transcribe = commands.add_parser(
        "transcribe", help="Turn comic images into transcripts with a vision model."
    )
    transcribe.add_argument(
        "--run",
        help="Name of a run to start or continue in out/runs, like 2026-12-baseline.",
    )
    transcribe.add_argument("--model", default=DEFAULT_MODEL)
    transcribe.add_argument(
        "--effort",
        default=DEFAULT_EFFORT,
        choices=["none", "low", "medium", "high", "xhigh", "max"],
        help="Reasoning effort.",
    )
    transcribe.add_argument(
        "--max-cost",
        type=positive_float,
        required=True,
        help="Stop after spending about this many US dollars.",
    )
    transcribe.add_argument(
        "--slugs-file", type=Path, help="Only these comics, one slug per line."
    )
    transcribe.add_argument(
        "--new",
        action="store_true",
        help="Only comics that no run in best.json has.",
    )
    transcribe.add_argument(
        "--limit", type=positive_int, help="Only the newest N comics."
    )
    transcribe.add_argument("--concurrency", type=positive_int, default=8)
    transcribe.add_argument(
        "--redo", action="store_true", help="Also redo comics already transcribed."
    )
    transcribe.set_defaults(func=run_transcribe)

    dataset = commands.add_parser(
        "dataset", help="Export a run as flat CSV and Parquet tables."
    )
    dataset.add_argument(
        "--run", required=True, help="Run to export, or 'best' to follow best.json."
    )
    dataset.add_argument(
        "--compare",
        nargs="*",
        default=[],
        metavar="RUN",
        help="Other runs to compare speakers with.",
    )
    dataset.set_defaults(func=run_dataset)

    wiki = commands.add_parser("wiki", help="Scrape transcripts from smbc-wiki.com.")
    wiki.add_argument("--start-id", type=positive_int, required=True)
    wiki.add_argument("--end-id", type=positive_int, required=True)
    wiki.set_defaults(func=run_wiki)

    ohnorobot = commands.add_parser(
        "ohnorobot", help="Scrape transcript snippets from ohnorobot.com."
    )
    ohnorobot.add_argument("--limit", type=positive_int, default=100)
    ohnorobot.set_defaults(func=run_ohnorobot)
    return parser


def main() -> None:
    load_dotenv()
    args = build_parser().parse_args()
    setup_logging(args.log_level)
    try:
        ok = asyncio.run(args.func(args))
    except KeyboardInterrupt:
        console.print("[red]Cancelled. Finished work is saved.[/red]")
        sys.exit(130)
    except Exception as exc:
        logger.opt(exception=True).debug("Traceback:")
        console.print(f"[red]{type(exc).__name__}: {exc}[/red]")
        sys.exit(1)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
