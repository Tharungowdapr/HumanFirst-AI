.PHONY: help setup dev dev-backend dev-frontend test test-backend test-frontend test-ml test-e2e lint typecheck migrate seed smoke ml-pipeline docker-up docker-down clean

PYTHON ?= python
NPM ?= npm

help:
	@echo "HumanFirst AI targets:"
	@echo "  setup        Install backend and frontend dependencies"
	@echo "  dev          Run backend (:8000) and frontend (:3000) in the foreground (two shells)"
	@echo "  test         Run backend, ML and frontend unit tests"
	@echo "  smoke        Exercise the running API end-to-end (requires make dev-backend)"
	@echo "  ml-pipeline  Preprocess -> features -> train -> evaluate -> export"
	@echo "  docker-up    Build and start the Compose stack"
	@echo "  migrate      Apply Alembic migrations"
	@echo "  seed         Seed demo accounts (also automatic on first startup)"

setup:
	$(PYTHON) -m pip install -e "./backend[dev]"
	cd frontend && $(NPM) install

dev-backend:
	cd backend && $(PYTHON) -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

dev-frontend:
	cd frontend && $(NPM) run dev

dev:
	@echo "Start these in separate terminals: make dev-backend  |  make dev-frontend"

test-backend:
	cd backend && $(PYTHON) -m pytest -q

test-ml:
	cd ml && $(PYTHON) -m pytest -q

test-frontend:
	cd frontend && $(NPM) test -- --runInBand

test-e2e:
	cd frontend && $(NPM) run test:e2e

test: test-backend test-ml test-frontend

coverage-backend:
	cd backend && $(PYTHON) -m pytest -q --cov=app --cov-report=term-missing --cov-report=html

coverage-ml:
	cd ml && $(PYTHON) -m pytest -q --cov=src --cov-report=term-missing --cov-report=html

coverage-frontend:
	cd frontend && $(NPM) test -- --runInBand --coverage --coverageReporters=text --coverageReporters=json-summary

coverage: coverage-backend coverage-ml coverage-frontend

lint:
	cd backend && $(PYTHON) -m ruff check app tests
	cd frontend && $(NPM) run lint

typecheck:
	cd frontend && $(NPM) run typecheck

migrate:
	cd backend && $(PYTHON) -m alembic upgrade head

seed:
	$(PYTHON) scripts/seed_demo_data.py

smoke:
	$(PYTHON) scripts/smoke_api.py

ml-pipeline:
	cd ml && $(PYTHON) src/preprocess.py && $(PYTHON) src/feature_engineering.py && $(PYTHON) src/train.py && $(PYTHON) src/evaluate.py && $(PYTHON) src/explain.py && $(PYTHON) src/export_model.py

docker-up:
	docker compose up --build

docker-down:
	docker compose down

clean:
	Remove-Item -Recurse -Force backend/app/__pycache__, frontend/.next, frontend/node_modules/.cache -ErrorAction SilentlyContinue
