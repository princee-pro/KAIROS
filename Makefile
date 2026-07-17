.PHONY: setup lint format typecheck test check demo

setup:
	uv sync --extra dev

lint:
	uv run ruff check .

format:
	uv run ruff format .

typecheck:
	uv run mypy

test:
	uv run pytest

check: lint typecheck test

demo:
	uv run python scripts/demo_replay.py

