.PHONY: help install dev test lint format run clean docker-build docker-run

# Default target
help:
	@echo "Available commands:"
	@echo "  install     - Install dependencies"
	@echo "  dev         - Install development dependencies"
	@echo "  test        - Run tests"
	@echo "  lint        - Run linting"
	@echo "  format      - Format code"
	@echo "  run         - Run the application"
	@echo "  clean       - Clean temporary files"
	@echo "  docker-build - Build Docker image"
	@echo "  docker-run  - Run with Docker"

# Installation
install:
	pip install -e .

dev:
	pip install -e ".[dev]"

# Testing
test:
	pytest

test-cov:
	pytest --cov=app --cov-report=html --cov-report=term

# Code quality
lint:
	flake8 app tests
	mypy app

format:
	black app tests
	isort app tests

format-check:
	black --check app tests
	isort --check-only app tests

# Development
run:
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

run-prod:
	uvicorn app.main:app --host 0.0.0.0 --port 8000

# Cleanup
clean:
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	rm -rf build/
	rm -rf dist/
	rm -rf .coverage
	rm -rf htmlcov/
	rm -rf .pytest_cache/
	rm -rf .mypy_cache/

# Docker
docker-build:
	docker build -t slow-ledg:latest .

docker-run:
	docker run -p 8000:8000 -v $(PWD)/data:/app/data slow-ledg:latest

# Development setup
setup-dev:
	pip install -e ".[dev]"
	cp .env.example .env
	mkdir -p data logs
	@echo "Development environment set up. Edit .env file as needed."