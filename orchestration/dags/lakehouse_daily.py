"""Daily lakehouse batch: three independent consumers of the EOD refresh.

Jobs are the same entrypoints cron used (`scripts/run_scheduled_job.py`).
Airflow only orders them, retries, and shows the graph. Work runs in a
*new* container from `stock-lakehouse-backend`, not inside the API process.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta

from airflow import DAG
from airflow.providers.docker.operators.docker import DockerOperator
from docker.types import Mount


BATCH_IMAGE = os.environ.get("AIRFLOW_BATCH_IMAGE", "stock-lakehouse-backend:latest")
# Tra 'AIRFLOW_BATCH_NETWORK' trong os.environ. Nếu thiếu khóa, BATCH_NETWORK nhận
# 'stock-lakehouse-ai_app_net'.
BATCH_NETWORK = os.environ.get("AIRFLOW_BATCH_NETWORK", "stock-lakehouse-ai_app_net")
# Tra 'HOST_MODELS_DIR' trong os.environ. Nếu thiếu khóa, HOST_MODELS_DIR nhận ''.
HOST_MODELS_DIR = os.environ.get("HOST_MODELS_DIR", "")
# Tra 'HOST_LOGS_DIR' trong os.environ. Nếu thiếu khóa, HOST_LOGS_DIR nhận ''.
HOST_LOGS_DIR = os.environ.get("HOST_LOGS_DIR", "")
# Tra 'MINIO_HOST_IP' trong os.environ. Nếu thiếu khóa, MINIO_HOST_IP nhận '172.18.0.1'.
MINIO_HOST_IP = os.environ.get("MINIO_HOST_IP", "172.18.0.1")

BATCH_ENV = {
    "APP_ENV": "production",
    "TZ": "UTC",
    # Use the Compose MySQL host instead of the settings default (localhost).
    "DATABASE_URL": "",
    "MYSQL_HOST": "mysql",
    "MYSQL_PORT": "3306",
    "MYSQL_USER": "root",
    "MYSQL_PASSWORD": "123456",
    "MYSQL_DATABASE": "stock_lakehouse",
    "STORAGE_BACKEND": "minio",
    "MINIO_ENDPOINT": "minio:9000",
    "MINIO_ACCESS_KEY": "minioadmin",
    "MINIO_SECRET_KEY": "minioadmin",
    "DATA_SOURCE": "multi_source",
    "LOG_LEVEL": "INFO",
    "AUTO_REFRESH_ENABLED": "false",
    "ORCHESTRATOR": "airflow",
    # Only universe_forecast publishes in this DAG.
    "AUTO_PREDICT_ENABLED": "false",
}


# Tạo danh sách thư mục mô hình và nhật ký mà container tác vụ có thể truy cập từ máy chủ.
def _mounts() -> list[Mount]:
    mounts: list[Mount] = []
    if HOST_MODELS_DIR:
        mounts.append(Mount(source=HOST_MODELS_DIR, target="/app/data/models", type="bind"))
    if HOST_LOGS_DIR:
        mounts.append(Mount(source=HOST_LOGS_DIR, target="/app/logs", type="bind"))
    return mounts


# Tạo một tác vụ Airflow chạy lệnh Python trong container backend. Dấu * trước args trải từng đối số thành
# một phần tử của lệnh.
def _job(task_id: str, args: list[str], trigger_rule: str = "all_success") -> DockerOperator:
    return DockerOperator(
        task_id=task_id,
        trigger_rule=trigger_rule,
        image=BATCH_IMAGE,
        command=["python", "scripts/run_scheduled_job.py", *args],
        docker_url="unix://var/run/docker.sock",
        network_mode=BATCH_NETWORK,
        auto_remove="success",
        mount_tmp_dir=False,
        mounts=_mounts(),
        environment={**BATCH_ENV, "BATCH_RUN_ID": "{{ run_id }}"},
        extra_hosts={"minio": MINIO_HOST_IP},
        tty=False,
    )


with DAG(
    dag_id="lakehouse_daily",
    description="EOD lakehouse: ingest, forecast, quality gate, walk-forward",
    start_date=datetime(2026, 1, 1),
    schedule="30 8,21 * * 1-5",
    catchup=False,
    max_active_runs=1,
    default_args={
        "owner": "anchor",
        "retries": 1,
        "retry_delay": timedelta(minutes=10),
    },
    tags=["lakehouse", "eod"],
) as dag:
    eod = _job("eod", ["eod"])
    universe_forecast = _job(
        "universe_forecast",
        ["universe-forecast", "--model", "linear_regression,arima,lstm", "--no-train"],
        # Per-symbol checks still allow healthy symbols after a partial EOD failure.
        trigger_rule="all_done",
    )
    # Audit the bars even if forecasts fail. Keep forecast a leaf so
    # a successful audit cannot mask its failure in the DAG result.
    quality_gate = _job("quality_gate", ["quality-gate"], trigger_rule="all_done")
    walk_forward = _job(
        "walk_forward",
        ["walk-forward", "--strategy", "ma_crossover,rsi_strategy", "--per-exchange", "8"],
    )

    # Trong Airflow, toán tử >> khai báo quan hệ trước sau. Tác vụ bên phải phụ thuộc vào trạng thái
    # của tác vụ bên trái.
    eod >> universe_forecast
    eod >> quality_gate
    global_forecast = _job("global_forecast", ["global-forecast"])
    quality_gate >> global_forecast
    eod >> walk_forward


with DAG(
    dag_id="lakehouse_global_retrain",
    description="Refresh Global LSTM on the first Saturday of the month (UTC)",
    schedule="0 2 * * 6#1",
    is_paused_upon_creation=False,
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    tags=["lakehouse", "training"],
) as retrain_dag:
    _job("train_and_activate", ["global-retrain"])
