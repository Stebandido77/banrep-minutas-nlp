# One environment for everything: Python 3.12 with .[dev,notebook,nlp] (README, D41).
# Activate it, or call make with PY=<path to its python>.
PY ?= python

.PHONY: doctor install test lint audit format scrape parse preprocess features pandemic function-words core-v2 rebuild label-tables votes nlp-tables terms textstats figures notebook analyze report clean

install:
	$(PY) -m pip install -e ".[dev,notebook,nlp]"
	$(PY) -m spacy download es_core_news_md

# Checks the single environment: Python 3.12, every extra, the spaCy model (D41)
DOCTOR_ARGS ?=
doctor:
	$(PY) scripts/doctor.py $(DOCTOR_ARGS)

test:
	$(PY) -m pytest

lint:
	$(PY) -m ruff check .
	$(PY) -m ruff format --check .

format:
	$(PY) -m ruff check --fix .
	$(PY) -m ruff format .

scrape:
	$(PY) -m banrep_minutas.cli scrape

parse:
	$(PY) -m banrep_minutas.cli parse

preprocess:
	$(PY) -m banrep_minutas.cli preprocess

features:
	$(PY) -m banrep_minutas.cli features

pandemic:
	$(PY) -m banrep_minutas.cli pandemic

function-words:
	$(PY) -m banrep_minutas.cli function-words

votes:
	$(PY) -m banrep_minutas.cli votes

core-v2:
	$(PY) -m banrep_minutas.cli core-v2

# Principal core (v2) and v1 side by side: metrics, analysis and merged tables (D39)
rebuild:
	$(PY) -m banrep_minutas.cli rebuild

# Period (antes/soto/después) and pandemic columns in the published tables (D40)
label-tables:
	$(PY) -m banrep_minutas.cli label-tables

# PyTorch and the Spanish spaCy model, in the same environment (extra nlp; D37, D41)
nlp-tables:
	HF_HUB_DISABLE_XET=1 PYTHONHASHSEED=42 $(PY) -m banrep_minutas.cli nlp-tables

terms:
	$(PY) -m banrep_minutas.cli terms

textstats:
	$(PY) -m banrep_minutas.cli textstats

figures:
	$(PY) -m banrep_minutas.cli figures

notebook:
	$(PY) -m jupyter nbconvert --to notebook --execute --inplace notebooks/01_analisis_completo.ipynb
	$(PY) -m banrep_minutas.cli clean-notebook notebooks/01_analisis_completo.ipynb

# No local absolute paths or user names in versioned files (also a test)
audit:
	$(PY) -m banrep_minutas.cli audit-paths

analyze:
	$(PY) -m banrep_minutas.cli analyze

report:
	$(PY) -m banrep_minutas.cli report

clean:
	rm -rf .pytest_cache .ruff_cache .mypy_cache build dist *.egg-info
	find . -name "__pycache__" -type d -prune -exec rm -rf {} +
