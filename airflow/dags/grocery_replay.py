"""Daily pipeline: load one day of purchases, check it, then build and test the dbt marts.

The X5 data is a fixed file, so each run replays one past day (21 Nov 2018 to 18 Mar 2019)
as if it had just arrived. Run src/replay.py setup and a full dbt build once before the first run.
"""
import sys
from datetime import datetime
from pathlib import Path

import psycopg
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import dag, task

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
import replay  # noqa: E402


@dag(
    schedule="@daily",
    start_date=datetime(2018, 11, 21),
    end_date=datetime(2019, 3, 18),
    catchup=True,
    max_active_runs=1,  # days build on each other, so run them in order
    tags=["grocery"],
)
def grocery_replay():
    @task
    def load_day(ds=None) -> int:
        with psycopg.connect() as con:
            return replay.load_day(con, ds)

    @task
    def check_day(loaded: int, ds=None) -> None:
        """Count the day again from raw, independently of the load step."""
        with psycopg.connect() as con:
            in_raw = con.execute(f"select count(*) from raw.purchases where {replay.DAY}", {"day": ds}).fetchone()[0]
        if in_raw != loaded:
            raise ValueError(f"{ds}: loaded {loaded:,} rows but raw has {in_raw:,}")

    dbt_build = BashOperator(
        task_id="dbt_build",
        # fct_transactions and everything downstream, with their tests, for this day only
        bash_command=f"{ROOT}/.venv/bin/dbt build --select fct_transactions+ "
                     f"--vars '{{day: {{{{ ds }}}}}}' --project-dir {ROOT}/dbt --profiles-dir {ROOT}/dbt",
    )

    check_day(load_day()) >> dbt_build


grocery_replay()
