UV ?= uv
UVX ?= uvx

.DEFAULT_GOAL := help
.PHONY: help install install-dev install-notebook install-browser update lock test test-verbose test-cov test-browser lint fmt fmt-check \
        typecheck check ci eval notebook shell build env clean docker-check

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

install: ## Install project dependencies and the project itself (editable)
	$(UV) sync --frozen

install-dev: ## Install dependencies including the dev toolchain
	$(UV) sync --frozen --group dev

install-notebook: ## Install dependencies including the notebook toolchain
	$(UV) sync --frozen --group notebook

update: ## Update dependencies to the latest allowed versions
	$(UV) sync --upgrade

lock: ## Regenerate uv.lock
	$(UV) lock

test: ## Run the test suite
	$(UV) run --frozen --group dev pytest

test-verbose: ## Run the test suite with verbose output
	$(UV) run --frozen --group dev pytest -v

test-cov: ## Run the test suite with coverage and the coverage gate
	$(UV) run --frozen --group dev pytest --cov=agent_learning_coach --cov-report=term-missing --cov-fail-under=90

test-browser: ## Run the UI tests in a real browser (needs the browser group + Chromium)
	$(UV) run --frozen --group dev --group browser pytest tests/test_ui_browser.py

install-browser: ## Install the browser group and the Chromium binary the UI tests need
	$(UV) sync --frozen --group dev --group browser
	$(UV) run --frozen --group browser playwright install chromium

lint: ## Lint the code (ruff from the dev dependency group)
	$(UV) run --frozen --group dev ruff check .

fmt: ## Format the code (ruff from the dev dependency group)
	$(UV) run --frozen --group dev ruff format .

fmt-check: ## Check formatting without writing changes
	$(UV) run --frozen --group dev ruff format --check .

typecheck: ## Type-check the code (mypy from the dev dependency group)
	$(UV) run --frozen --group dev mypy src tests examples

eval: ## Run the evaluation suite (behavior acceptance; non-zero on failure)
	$(UV) run --frozen --group dev python examples/reliability_report.py
	$(UV) run --frozen --group dev python examples/agent_evaluation.py
	$(UV) run --frozen --group dev python examples/learning_evaluation.py

check: fmt-check lint typecheck test eval ## Run formatting check, lint, type check, tests and the evaluation suite

ci: fmt-check lint typecheck test-cov eval build ## Run the local checks CI runs (the browser suite, the PostgreSQL leg and the Docker job have their own targets)


notebook: ## Start JupyterLab
	$(UV) run --frozen --group notebook jupyter lab

shell: ## Start an interactive Python shell with the project installed
	$(UV) run --frozen python

build: ## Build the wheel and sdist
	$(UV) build

env: ## Create .env from .env.example if it does not exist
	@if [ ! -f .env ]; then cp .env.example .env && echo "created .env from .env.example"; \
	else echo ".env already exists, left unchanged"; fi

docker-check: ## Verify the deployment in real containers (build, start, restart, read back)
	@bash scripts/docker_check.sh

clean: ## Remove caches and build artifacts
	rm -rf .pytest_cache build dist
	find . -path ./.venv -prune -o -type d -name __pycache__ -prune -exec rm -rf {} +
	find . -path ./.venv -prune -o -type d -name '*.egg-info' -prune -exec rm -rf {} +
