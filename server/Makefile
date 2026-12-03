# Run from server/. Needs uv: https://docs.astral.sh/uv/
PORT ?= 8000

.PHONY: install dev test lint format typecheck check

install:   ## Install the dependencies into .venv
	uv sync

dev:       ## The server with reload on http://localhost:$(PORT)
	uv run uvicorn app.main:create_app --factory --reload --port $(PORT)

test:      ## Tests (the integration tests skip without TEST_DATABASE_URL)
	uv run pytest

lint:      ## Ruff lint and format check
	uv run ruff check .
	uv run ruff format --check .

format:    ## Format and fix what Ruff can
	uv run ruff format .
	uv run ruff check --fix .

typecheck: ## mypy, strict
	uv run mypy app tests

check: lint typecheck test
