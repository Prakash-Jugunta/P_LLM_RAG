.PHONY: install migrate api worker ui mcp test lint eval clean

VENV := .venv/bin
PYTHON := $(VENV)/python

install:
	python3 -m venv .venv
	$(VENV)/pip install --upgrade pip
	$(VENV)/pip install -e ".[dev]"

migrate:
	$(VENV)/alembic upgrade head

api:
	$(VENV)/uvicorn rag_platform.api.app:create_app --factory --host 0.0.0.0 --port 8000 --reload

worker:
	$(VENV)/celery -A rag_platform.ingestion.tasks:celery_app worker --loglevel=info

ui:
	$(VENV)/streamlit run src/rag_platform/ui/streamlit_app.py

mcp:
	$(PYTHON) -m rag_platform.mcp_server.server

test:
	$(VENV)/pytest

lint:
	$(VENV)/ruff check src eval tests

eval:
	$(PYTHON) -m eval.runner

clean:
	rm -rf .pytest_cache .ruff_cache src/*.egg-info
