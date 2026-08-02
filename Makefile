.PHONY: setup ingest run eval lint

setup:
	uv sync

ingest:
	uv run python -m epoche.kb.ingest

run:
	uv run epoche

eval:
	uv run python -m evals.run_baseline
	uv run python -m evals.run_graph

lint:
	uv run ruff check src evals
