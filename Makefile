.PHONY: setup ingest run eval test lint

setup:
	uv sync

ingest:
	uv run python -m epoche.kb.ingest

run:
	uv run epoche

eval:
	uv run python -m evals.run_baseline
	uv run python -m evals.run_graph

test:
	uv run pytest

lint:
	uv run ruff check src tests evals
