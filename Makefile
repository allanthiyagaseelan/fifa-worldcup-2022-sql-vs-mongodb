PY ?= python

.PHONY: install test lint clean-data documents run report all fresh

install:        ## editable install with dev tools
	$(PY) -m pip install -e ".[dev]"

test:
	$(PY) -m pytest --cov=fifa_wc2022 --cov-report=term-missing

lint:
	ruff check .

clean-data:     ## raw CSVs -> tidy tables + data-quality report
	fifa clean

documents:      ## tidy tables -> countries.json / stadiums.json
	fifa documents

run:            ## all ten questions on both engines, cross-checked
	fifa run

all: lint test run

fresh:
	rm -rf outputs data/clean .pytest_cache .ruff_cache .coverage
