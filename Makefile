.PHONY: setup lint format typecheck test frontend-setup frontend-check check demo demo-simulator demo-walk-forward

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

frontend-setup:
	cd frontend && npm install

frontend-check:
	cd frontend && npm run typecheck && npm run build

check: lint typecheck test frontend-check

demo:
	uv run python scripts/demo_replay.py

demo-simulator:
	uv run python scripts/demo_simulator.py

demo-walk-forward:
	uv run python scripts/demo_walk_forward.py
