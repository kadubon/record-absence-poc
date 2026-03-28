#!/usr/bin/env bash
set -euo pipefail

uv run python -m record_absence_poc.cli export manifests
uv run python -m record_absence_poc.cli validate
