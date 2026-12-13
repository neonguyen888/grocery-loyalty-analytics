#!/usr/bin/env bash
# Start Airflow locally, no Docker, with this repo's DAG. UI on http://localhost:8080
# (standalone prints the admin password on first start).
set -euo pipefail
cd "$(dirname "$0")/.."
export AIRFLOW_HOME="$PWD/airflow/.home" AIRFLOW__CORE__DAGS_FOLDER="$PWD/airflow/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=false PGHOST=${PGHOST:-localhost} PGDATABASE=${PGDATABASE:-grocery_loyalty}
export OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES  # macOS: let task processes fork
export PATH="$PWD/.venv-airflow/bin:$PATH"  # standalone starts its parts by calling `airflow`
exec airflow standalone
