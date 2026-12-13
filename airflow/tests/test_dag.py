"""DAG integrity: it imports cleanly and the tasks run in the right order. Runs in the Airflow venv."""
from pathlib import Path

from airflow.dag_processing.dagbag import DagBag

DAGS = Path(__file__).resolve().parents[1] / "dags"


def test_dag_imports_and_runs_tasks_in_order():
    bag = DagBag(dag_folder=str(DAGS))
    assert bag.import_errors == {}
    dag = bag.dags["grocery_replay"]  # parsed from the file, no metadata DB needed
    assert dag.get_task("load_day").downstream_task_ids == {"check_day"}
    assert dag.get_task("check_day").downstream_task_ids == {"dbt_build"}
    assert dag.max_active_runs == 1
