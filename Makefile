.PHONY: help setup install run clean clear-cache clear-llm-cache clear-paper-cache clear-mypubs clear-all lint format check test test-config show-report latest stats test

# Default target
help:
	@echo "Research Summary Service (RSS) - Available Make Targets"
	@echo "========================================================"
	@echo ""
	@echo "Setup & Installation:"
	@echo "  make setup          - Install dependencies with uv (alias: install)"
	@echo "  make install        - Alias for setup"
	@echo ""
	@echo "Running:"
	@echo "  make run            - Execute the daily literature report"
	@echo ""
	@echo "Cache Management:"
	@echo "  make clear-cache    - Clear paper-level cache (per-URL analyses)"
	@echo "  make clear-llm-cache - Clear batch-level LLM prompt cache"
	@echo "  make clear-mypubs   - Clear publications and publication summary cache"
	@echo "  make clear-all      - Clear all caches and processed URLs"
	@echo "  make clean          - Alias for clear-all"
	@echo ""
	@echo "Code Quality:"
	@echo "  make lint           - Run ruff linter"
	@echo "  make format         - Format code with ruff"
	@echo "  make check          - Run both linting and formatting checks"
	@echo ""
	@echo "Reports:"
	@echo "  make show-report    - Show latest HTML report as plain text (alias: latest)"
	@echo "  make latest         - Alias for show-report"
	@echo "  make stats          - Show cache statistics"
	@echo ""
	@echo "Utilities:"
	@echo "  make test-config    - Validate configuration files"
	@echo "  make test          - Run test suite"
	@echo "  make help           - Show this help message"

# Setup and installation
setup:
	@echo "Installing dependencies with uv..."
	uv sync

install: setup

# Run the reporter
run:
	@echo "Running Research Summary Service..."
	uv run python src/main.py

# Cache management
clear-paper-cache:
	@echo "Clearing paper-level cache..."
	@rm -f data/paper_cache.json
	@echo "Paper cache cleared."

clear-llm-cache:
	@echo "Clearing LLM batch-level cache..."
	@rm -rf data/llm_cache/
	@echo "LLM cache cleared."

clear-mypubs:
	@echo "Clearing publications and publication summary cache..."
	@rm -f data/publications.json
	@rm -f data/publication_summary.json
	@echo "Publications cache cleared."

clear-all:
	@echo "Clearing all caches and processed URLs..."
	@rm -f data/paper_cache.json
	@rm -f data/processed.json
	@rm -f data/publications.json
	@rm -rf data/llm_cache/
	@echo "All caches cleared."

clean: clear-all

# Code quality
lint:
	@echo "Running ruff linter..."
	uv run ruff check src/

format:
	@echo "Formatting code with ruff..."
	uv run ruff format src/

check:
	@echo "Running linting and format checks..."
	uv run ruff check src/
	uv run ruff format --check src/

# Reports and statistics
show-report:
	@if [ -z "$$(ls -t reports/rss_*.html 2>/dev/null | head -n1)" ]; then \
		echo "No reports found in reports/ directory."; \
	else \
		LATEST=$$(ls -t reports/rss_*.html | head -n1); \
		echo "Latest report: $$LATEST"; \
		echo ""; \
		echo "================================================="; \
		python3 -c "from bs4 import BeautifulSoup; import sys; soup = BeautifulSoup(open('$$LATEST'), 'html.parser'); print(soup.get_text())"; \
	fi

latest: show-report

stats:
	@echo "Research Summary Service Cache Statistics"
	@echo "========================================="
	@echo ""
	@python3 -c "from src.paper_cache import get_cache_stats; import json; stats = get_cache_stats(); print(json.dumps(stats, indent=2))"
	@echo ""
	@if [ -f data/processed.json ]; then \
		echo "Processed URLs: $$(python3 -c 'import json; print(len(json.load(open(\"data/processed.json\"))))' 2>/dev/null || echo 0)"; \
	else \
		echo "Processed URLs: 0"; \
	fi
	@if [ -d data/llm_cache ]; then \
		echo "LLM batch cache entries: $$(ls data/llm_cache/*.json 2>/dev/null | wc -l | tr -d ' ')"; \
	else \
		echo "LLM batch cache entries: 0"; \
	fi
	@if [ -d reports ]; then \
		echo "Saved reports: $$(ls reports/rss_*.html 2>/dev/null | wc -l | tr -d ' ')"; \
	else \
		echo "Saved reports: 0"; \
	fi

# Configuration testing
test-config:
	@echo "Validating configuration..."
	@uv run python -c "from src.config import load_config; config, env = load_config(); print('✓ Configuration loaded successfully'); print(f'✓ Monitoring {len(config.feeds)} feeds'); print(f'✓ Using {config.llm.provider} ({config.llm.model})')"

# Testing
test:
	@echo "Running test suite..."
	uv run pytest tests/ -v
