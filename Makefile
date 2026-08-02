.PHONY: setup ingest run eval trace lint

setup:
	uv sync

ingest:
	uv run python -m epoche.kb.ingest

# make run FILE=/tmp/complaint.txt
run:
	uv run epoche $(FILE)

# scored baseline pass over all 20 eval cases
eval:
	uv run python -m evals.run_baseline --all

# make trace ID=C-017 -- run one case through the graph and print its trace URL
trace:
	uv run python -m evals.run_graph --id $(ID)

lint:
	uv run ruff check src evals
