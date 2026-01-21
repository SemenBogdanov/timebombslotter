.PHONY: test test-cov lint

test:
	pytest

test-cov:
	pytest --cov=. --cov-report=html

lint:
	flake8 . --max-line-length=100 --exclude=.venv,__pycache__


