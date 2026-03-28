#!/usr/bin/env bash
set -euo pipefail

UV_BIN="uv"
if ! command -v "${UV_BIN}" >/dev/null 2>&1; then
  UV_BIN="uv.exe"
fi

"${UV_BIN}" sync --dev
"${UV_BIN}" run pytest
"${UV_BIN}" run python -m record_absence_poc.cli run all
"${UV_BIN}" run python -m record_absence_poc.cli validate

test -f README.md
test -f docs/examples/sample_manifest.json
test -f docs/examples/sample_case_summary.csv
test -f docs/examples/sample_disclosure_trajectory.csv

find . -path './.git' -prune -o -path './.venv' -prune -o -name '__pycache__' -type d -exec rm -rf {} +
find . -path './.git' -prune -o -path './.venv' -prune -o -name '.pytest_cache' -type d -exec rm -rf {} +
find . -path './.git' -prune -o -path './.venv' -prune -o -type f \( -name '*.pyc' -o -name '*.pyo' \) -exec rm -f {} +

if find . -path './.git' -prune -o -path './.venv' -prune -o -type d \( -name '__pycache__' -o -name '.pytest_cache' -o -name '.ipynb_checkpoints' \) -print | grep -q .; then
  echo "release check failed: junk directories found"
  exit 1
fi

if find . -path './.git' -prune -o -path './.venv' -prune -o -type f \( -name '*.pyc' -o -name '*.pyo' \) -print | grep -q .; then
  echo "release check failed: Python bytecode files found"
  exit 1
fi

echo "release check passed"
