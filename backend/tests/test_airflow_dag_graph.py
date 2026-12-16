"""Exercise the DAG definition offline, substituting only Airflow/Docker constructors."""
import runpy
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

DAG = Path(__file__).resolve().parents[2] / "orchestration" / "dags" / "lakehouse_daily.py"


# Bài kiểm thử yêu cầu tasks['walk_forward']['trigger_rule'] bằng 'all_success'.
def test_dag_file_orders_batch_jobs(monkeypatch):
    dag = MagicMock()
    tasks = {}
    edges = set()

    # class tạo kiểu đối tượng Task với các thuộc tính và thao tác được khai báo bên dưới.
    class Task:
        # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.id.
        def __init__(self, **kwargs):
            self.id = kwargs["task_id"]
            tasks[self.id] = kwargs

        # Biến other giữ kết quả được chuyển về nơi gọi.
        def __rshift__(self, other):
            edges.add((self.id, other.id))
            return other

    monkeypatch.setitem(sys.modules, "airflow", SimpleNamespace(DAG=dag))
    monkeypatch.setitem(sys.modules, "airflow.providers.docker.operators.docker",
                        SimpleNamespace(DockerOperator=Task))
    monkeypatch.setitem(sys.modules, "docker.types", SimpleNamespace(Mount=dict))
    monkeypatch.setenv("AUTO_PREDICT_ENABLED", "true")
    runpy.run_path(str(DAG))
    # Trong biểu thức tạo schedules, call lần lượt nhận từng phần tử của dag.call_args_list.
    schedules = {call.kwargs["dag_id"]: call.kwargs for call in dag.call_args_list}
    assert schedules["lakehouse_daily"]["schedule"] == "30 8,21 * * 1-5"
    assert schedules["lakehouse_global_retrain"]["schedule"] == "0 2 * * 6#1"
    assert all(config["max_active_runs"] == 1 for config in schedules.values())
    assert edges == {("eod", "universe_forecast"), ("eod", "walk_forward"),
                     ("eod", "quality_gate"), ("quality_gate", "global_forecast")}
    assert tasks["global_forecast"]["command"][-1] == "global-forecast"
    assert tasks["train_and_activate"]["command"][-1] == "global-retrain"
    assert tasks["eod"]["environment"]["AUTO_PREDICT_ENABLED"] == "false"
    assert tasks["quality_gate"]["environment"]["BATCH_RUN_ID"] == "{{ run_id }}"
    assert "--no-train" in tasks["universe_forecast"]["command"]
    assert tasks["universe_forecast"]["trigger_rule"] == "all_done"
    assert tasks["quality_gate"]["trigger_rule"] == "all_done"
    assert tasks["walk_forward"]["trigger_rule"] == "all_success"
