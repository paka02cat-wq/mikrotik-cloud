# Makefile for MikroTik MPESA Hotspot SaaS

.PHONY: help install run test seed db-init docker-up docker-down docker-logs

help:
	@echo "Available commands:"
	@echo "  install     - Install dependencies"
	@echo "  run         - Run the backend service"
	@echo "  test        - Run tests"
	@echo "  seed        - Seed the database with sample data"
	@echo "  db-init     - Initialize the database"
	@echo "  docker-up   - Start services with Docker Compose"
	@echo "  docker-down - Stop services with Docker Compose"
	@echo "  docker-logs - View Docker Compose logs"

install:
	pip install -r requirements.txt
	pip install -r requirements-dev.txt

run:
	cd backend && python start.py

test:
	cd backend && pytest -v

seed:
	cd backend && python scripts/seed.py

db-init:
	cd backend && python scripts/init_db.py

docker-up:
	docker-compose up -d

docker-down:
	docker-compose down

docker-logs:
	docker-compose logs -f