.PHONY: help install run migrate makemigrations test lint format worker beat kafka-consumer docker-up docker-down

PYTHON := .venv/bin/python
PYTEST := .venv/bin/pytest
RUFF := .venv/bin/ruff
CELERY := .venv/bin/celery

help:
	@echo "Available commands:"
	@echo "  make install         - Create venv and install dependencies"
	@echo "  make run             - Run Django development server"
	@echo "  make makemigrations  - Generate database migrations"
	@echo "  make migrate         - Apply database migrations"
	@echo "  make test            - Run pytest test suite"
	@echo "  make lint            - Run Ruff linter"
	@echo "  make format          - Format code with Ruff"
	@echo "  make worker          - Start Celery worker"
	@echo "  make beat            - Start Celery beat scheduler"
	@echo "  make kafka-consumer  - Start Kafka consumer command"
	@echo "  make docker-up       - Start full stack with Docker Compose"
	@echo "  make docker-down     - Stop Docker Compose stack"

install:
	python3 -m venv .venv
	.venv/bin/pip install --upgrade pip
	.venv/bin/pip install -e ".[dev]"

run:
	$(PYTHON) manage.py runserver 0.0.0.0:8000

makemigrations:
	$(PYTHON) manage.py makemigrations

migrate:
	$(PYTHON) manage.py migrate

test:
	$(PYTEST)

lint:
	$(RUFF) check .

format:
	$(RUFF) format .

worker:
	$(CELERY) -A config worker --loglevel=info

beat:
	$(CELERY) -A config beat --loglevel=info

kafka-consumer:
	$(PYTHON) manage.py consume_kafka

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down -v
