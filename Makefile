ifneq (,$(wildcard ./.env))
    include .env
    export
endif

SCRAPER := uv run smbc-scrape
DOCS_FILES := README.md docs

.PHONY: help install test lint mypy ty check docs docs-build docs-serve format-md spellcheck sync transcribe dataset wiki ohnorobot explore explore-serve

help:
	@echo "Data:"
	@echo "  make sync                      - Fetch every page and image we don't have yet"
	@echo "  make transcribe RUN=2027 MAX_COST=1 - Transcribe comics no trusted run has. Add RUN to best.json"
	@echo "  make wiki START_ID=1 END_ID=7645"
	@echo "  make ohnorobot LIMIT=100"
	@echo "  make dataset                   - Export the best transcripts as flat CSV and Parquet tables"
	@echo "  make explore                   - Rebuild the public data explorer tables from the datasets"
	@echo "Development:"
	@echo "  make install | test | lint | mypy | ty | check"
	@echo "  make docs-build | docs-serve | explore-serve | format-md | spellcheck"

install:
	uv sync

test:
	uv run pytest

lint:
	uv run ruff check .

mypy:
	uv run mypy smbc_scraper test

ty:
	uv run ty check smbc_scraper test

check: lint mypy ty test

docs: docs-build

docs-build:
	uv run mkdocs build --strict

docs-serve:
	uv run mkdocs serve

format-md:
	uv run mdformat $(DOCS_FILES)

spellcheck:
	uv run codespell README.md docs

sync:
	$(SCRAPER) sync

transcribe:
	$(SCRAPER) transcribe --new --run "$(RUN)" --max-cost "$(MAX_COST)"

dataset:
	$(SCRAPER) dataset --run best

explore:
	uv run python -m smbc_scraper.explore

explore-serve:
	uv run python -m http.server 8080 --bind 127.0.0.1 --directory explore

wiki:
	$(SCRAPER) wiki --start-id "$(START_ID)" --end-id "$(END_ID)"

ohnorobot:
	$(SCRAPER) ohnorobot --limit "$(LIMIT)"
