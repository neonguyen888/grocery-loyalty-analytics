#!/usr/bin/env bash
# Rebuild everything from scratch: download, load into Postgres, dbt build, reports.
set -euo pipefail
cd "$(dirname "$0")"
PY=${PYTHON:-.venv/bin/python}

$PY src/fetch_data.py
$PY src/load_postgres.py
# full refresh so a model change reaches old receipts too
"$(dirname "$PY")/dbt" build --full-refresh --project-dir dbt --profiles-dir dbt
$PY src/week0_checks.py > /dev/null
$PY src/q1_q3_report.py > /dev/null
$PY src/q4_q5_report.py > /dev/null
$PY src/export_powerbi.py
$PY src/charts.py
$PY powerbi/build_pbip.py
$PY -m pytest -q
echo "Done. See the reports/ folder."
