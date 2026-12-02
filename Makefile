.PHONY: setup dev-backend dev-frontend worker test evals lint typecheck migrate docker-up docker-down

setup:
	uv sync --extra dev
	cd frontend && npm install

dev-backend:
	uv run uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000

worker:
	uv run arq backend.app.workers.tasks.WorkerSettings

dev-frontend:
	cd frontend && npm run dev

test:
	uv run pytest backend/tests -v

evals:
	uv run pytest evals -v

lint:
	uv run ruff check backend evals
	cd frontend && npm run lint

typecheck:
	uv run mypy backend/app

migrate:
	uv run alembic -c backend/alembic.ini upgrade head

docker-up:
	docker compose -f infra/docker-compose.yml up --build

docker-down:
	docker compose -f infra/docker-compose.yml down
