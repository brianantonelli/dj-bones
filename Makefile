SHELL = /bin/bash -c

.PHONY: help install test lint format type-check clean run dev ssh_pi sync_pi deploy_pi logs_pi status_pi stop_pi start_pi restart_pi deploy_ui

help:
	@echo "DJ Bones - Development Commands"
	@echo ""
	@echo "Local Development:"
	@echo "  make install      - Install dependencies and sync environment"
	@echo "  make test         - Run tests with coverage"
	@echo "  make lint         - Run linter (ruff)"
	@echo "  make format       - Format code with ruff"
	@echo "  make type-check   - Run type checking with mypy"
	@echo "  make clean        - Remove temporary files and caches"
	@echo "  make run          - Run the application"
	@echo "  make dev          - Run all checks (format, lint, type-check, test)"
	@echo ""
	@echo "Raspberry Pi Deployment:"
	@echo "  make ssh_pi       - SSH into Raspberry Pi"
	@echo "  make sync_pi      - Sync code to Raspberry Pi"
	@echo "  make deploy_pi    - Full deployment to Pi (sync + restart)"
	@echo "  make status_pi    - Check DJ Bones service status on Pi"
	@echo "  make logs_pi      - View DJ Bones logs on Pi (live tail)"
	@echo "  make stop_pi      - Stop DJ Bones service on Pi"
	@echo "  make start_pi     - Start DJ Bones service on Pi"
	@echo "  make restart_pi   - Restart DJ Bones service on Pi"
	@echo "  make deploy_ui    - Quick deploy UI files only (HTML/CSS/JS)"

install:
	uv sync

test:
	uv run pytest -v --cov=src/dj_bones --cov-report=term-missing --cov-report=html

lint:
	uv run ruff check src tests

format:
	uv run ruff format src tests
	uv run ruff check --fix src tests

type-check:
	uv run mypy src/dj_bones

clean:
	rm -rf .pytest_cache .mypy_cache .ruff_cache htmlcov .coverage
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	rm -f dj_bones.log

run:
	uv run dj-bones

dev: format lint type-check test
	@echo "All checks passed!"

ssh_pi:
	ssh dino@dino.local

sync_pi:
	rsync -avhr --exclude '.git' --exclude '.venv' --exclude '__pycache__' --exclude '.pytest_cache' --exclude 'htmlcov' ./ dino@dino.local:~/dj-bones/

deploy_pi:
	rsync -avz --exclude='.venv' --exclude='__pycache__' --exclude='.git' --exclude='htmlcov' --exclude='.pytest_cache' --exclude='.mypy_cache' --exclude='.ruff_cache' --exclude='*.pyc' --exclude='.coverage' --exclude='dj_bones.log' --exclude='test_*.py' --exclude='*_test.py' . dino@dino.local:~/dj-bones/
	ssh dino@dino.local "cd ~/dj-bones && /home/dino/.local/bin/uv sync"
	ssh dino@dino.local "sudo systemctl restart dj-bones"
	@echo "✅ Deployed! Check status with: make status_pi"
	@echo "📋 View logs with: make logs_pi"

status_pi:
	ssh dino@dino.local "sudo systemctl status dj-bones"

logs_pi:
	ssh dino@dino.local "sudo journalctl -u dj-bones -f"

stop_pi:
	ssh dino@dino.local "sudo systemctl stop dj-bones"

start_pi:
	ssh dino@dino.local "sudo systemctl start dj-bones"

restart_pi:
	ssh dino@dino.local "sudo systemctl restart dj-bones"

deploy_ui:
	rsync -avz src/dj_bones/web/static/ dino@dino.local:~/dj-bones/src/dj_bones/web/static/
	@echo "✅ UI deployed! Refresh your browser to see changes (no restart needed)"
