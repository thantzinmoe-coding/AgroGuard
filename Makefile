.PHONY: help dev stop verify db-up db-down docker-up docker-down docker-build \
        migrate migration test test-unit test-integration test-disease lint format

PYTHON ?= backend/agroguard/.venv/Scripts/python.exe
ifeq ($(wildcard $(PYTHON)),)
PYTHON := backend/agroguard/.venv/bin/python
endif
ifeq ($(wildcard $(PYTHON)),)
PYTHON := python
endif

help: ## Show available targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-18s %s\n", $$1, $$2}'

dev: ## Start local web, gateway, main API (:8000), and disease API (:8001)
	npm run start

stop: ## Stop any local processes listening on ports 4000, 5173, 8000, 8001
	npm run stop

verify: ## Run gateway end-to-end health checks against running services
	npm run verify

db-up: ## Start local Postgres/PostGIS, MongoDB, and Redis containers
	docker compose up -d postgres mongo redis

db-down: ## Stop local database and Redis containers
	docker compose stop postgres mongo redis

docker-up: ## Build and start full containerized stack (Postgres, MongoDB, API, Disease API)
	docker compose up --build

docker-down: ## Stop and remove compose containers
	docker compose down

docker-build: ## Build combined production Railway container image
	docker build -f docker/Dockerfile --target combined -t agroguard:latest .

migrate: ## Apply all Alembic migrations to head
	cd backend/agroguard && $(abspath $(PYTHON)) -m alembic upgrade head

migration: ## Create a new Alembic revision (usage: make migration msg="add_column")
	cd backend/agroguard && $(abspath $(PYTHON)) -m alembic revision --autogenerate -m "$(msg)"

test: ## Run all unit and integration tests for both FastAPI services
	cd backend/agroguard && $(abspath $(PYTHON)) -m pytest
	cd plant_disease_detection && $(abspath $(PYTHON)) -m pytest

test-unit: ## Run fast backend unit tests only (no DB required)
	cd backend/agroguard && $(abspath $(PYTHON)) -m pytest tests/unit

test-integration: ## Run backend integration tests
	cd backend/agroguard && $(abspath $(PYTHON)) -m pytest tests/integration

test-disease: ## Run plant_disease_detection tests
	cd plant_disease_detection && $(abspath $(PYTHON)) -m pytest

lint: ## Lint both services with ruff
	$(PYTHON) -m ruff check backend/agroguard/src backend/agroguard/tests backend/agroguard/alembic plant_disease_detection/src plant_disease_detection/tests

format: ## Format both services with ruff
	$(PYTHON) -m ruff format backend/agroguard/src backend/agroguard/tests backend/agroguard/alembic plant_disease_detection/src plant_disease_detection/tests
