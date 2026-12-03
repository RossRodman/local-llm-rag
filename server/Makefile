# Run from server/. Needs uv: https://docs.astral.sh/uv/
PORT ?= 8000
DB_PORT ?= 55432

.PHONY: install dev test test-db test-all lint format typecheck check

install:   ## Install the dependencies into .venv
	uv sync

dev:       ## The server with reload on http://localhost:$(PORT)
	uv run uvicorn app.main:create_app --factory --reload --port $(PORT)

test:      ## Tests (the integration tests skip without TEST_DATABASE_URL)
	uv run pytest

test-db:   ## Create the rag_test database in the Docker Compose Postgres (once)
	docker compose exec db createdb -U rag rag_test

test-all:  ## Tests, including the integration tests against rag_test
	TEST_DATABASE_URL=postgresql://rag:rag@localhost:$(DB_PORT)/rag_test uv run pytest

lint:      ## Ruff lint and format check
	uv run ruff check .
	uv run ruff format --check .

format:    ## Format and fix what Ruff can
	uv run ruff format .
	uv run ruff check --fix .

typecheck: ## mypy, strict
	uv run mypy app tests

check: lint typecheck test
