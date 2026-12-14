#!/usr/bin/env bash
# Rebuild everything from scratch: download, load into Postgres, dbt build, reports.
set -euo pipefail
cd "$(dirname "$0")"
PY=${PYTHON:-.venv/bin/python}

$PY src/fetch_data.py
$PY src/load_postgres.py
# full refresh so model changes reach every row, not just new receipts
"$(dirname "$PY")/dbt" build --full-refresh --project-dir dbt --profiles-dir dbt
$PY -m pytest -q
$PY src/week0_checks.py > /dev/null
$PY src/q1_q3_report.py > /dev/null
echo "Done. See reports/week0_data_check.md and reports/q1_q3_findings.md"
