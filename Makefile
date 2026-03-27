.PHONY: setup run test clean lint dev

setup:
	python -m pip install -r requirements.txt

run:
	python -m uvicorn src.app:app --host 0.0.0.0 --port 8000

dev:
	python -m uvicorn src.app:app --host 0.0.0.0 --port 8000 --reload

test:
	python -m pytest tests/ -v

lint:
	ruff check src/ tests/
	ruff format --check src/ tests/

format:
	ruff format src/ tests/

clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	rm -rf .pytest_cache .ruff_cache chroma_data/ uploads/
