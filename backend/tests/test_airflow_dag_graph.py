"""Exercise the DAG definition offline, substituting only Airflow/Docker constructors."""
import runpy
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

DAG = Path(__file__).resolve().parents[2] / "orchestration" / "dags" / "lakehouse_daily.py"


def test_dag_file_orders_batch_jobs(monkeypatch):
    dag = MagicMock()
    tasks = {}
    edges = set()

    class Task:
        def __init__(self, **kwargs):
            self.id = kwargs["task_id"]
            tasks[self.id] = kwargs

        def __rshift__(self, other):
            edges.add((self.id, other.id))
            return other

    monkeypatch.setitem(sys.modules, "airflow", SimpleNamespace(DAG=dag))
    monkeypatch.setitem(sys.modules, "airflow.providers.docker.operators.docker",
                        SimpleNamespace(DockerOperator=Task))
    monkeypatch.setitem(sys.modules, "docker.types", SimpleNamespace(Mount=dict))
    monkeypatch.setenv("AUTO_PREDICT_ENABLED", "true")
    runpy.run_path(str(DAG))
    assert dag.call_args.kwargs["schedule"] == "30 8,21 * * 1-5"
    assert dag.call_args.kwargs["max_active_runs"] == 1
    assert edges == {("eod", job) for job in ("universe_forecast", "walk_forward", "quality_gate")}
    assert tasks["eod"]["environment"]["AUTO_PREDICT_ENABLED"] == "false"
    assert tasks["quality_gate"]["environment"]["BATCH_RUN_ID"] == "{{ run_id }}"
    assert "--no-train" in tasks["universe_forecast"]["command"]
    assert tasks["universe_forecast"]["trigger_rule"] == "all_done"
    assert tasks["quality_gate"]["trigger_rule"] == "all_done"
    assert tasks["walk_forward"]["trigger_rule"] == "all_success"
