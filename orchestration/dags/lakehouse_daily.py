"""Daily lakehouse batch: validate and commit one snapshot before consuming it.

Jobs are the same entrypoints cron used (`scripts/run_scheduled_job.py`).
Airflow only orders them, retries, and shows the graph. Work runs in a
*new* container from `stock-lakehouse-backend`, not inside the API process.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta
from pathlib import PurePosixPath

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
# Docker resolves the host gateway for each batch container, without a fixed bridge IP.
MINIO_HOST_IP = os.environ.get("MINIO_HOST_IP", "host-gateway")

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
    "ANCHOR_CATALOG": "1",
    # Only universe_forecast publishes in this DAG.
    "AUTO_PREDICT_ENABLED": "false",
}


# Tạo danh sách thư mục mô hình và nhật ký mà container tác vụ có thể truy cập từ máy chủ.
def _source_mounts(*folders: str) -> list[Mount]:
    """Compose đặt logs cạnh app trong backend. Chỉ đọc thư mục cần thiết, không gắn .env."""
    if not HOST_LOGS_DIR:
        return []
    root = PurePosixPath(HOST_LOGS_DIR).parent
    return [Mount(source=str(root / folder), target=f"/app/{folder}", type="bind", read_only=True)
            for folder in folders]


def _mounts() -> list[Mount]:
    mounts: list[Mount] = []
    if HOST_MODELS_DIR:
        mounts.append(Mount(source=HOST_MODELS_DIR, target="/app/data/models", type="bind"))
    if HOST_LOGS_DIR:
        mounts.append(Mount(source=HOST_LOGS_DIR, target="/app/logs", type="bind"))
    # Entrypoint chạy Alembic trước mỗi job. Phải nhận ra phiên bản MySQL do API vừa nâng cấp.
    return mounts + _source_mounts("alembic", "app", "scripts")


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
        environment={**BATCH_ENV, "BATCH_RUN_ID": "{{ run_id }}",
                     "ANCHOR_PIN_RUN": "{{ run_id }}" if args[0] in {
                         "universe-forecast", "global-forecast", "walk-forward", "settle", "serving"
                     } else ""},
        extra_hosts={"minio": MINIO_HOST_IP},
        tty=False,
    )


with DAG(
    dag_id="lakehouse_daily",
    description="EOD ingest, reconcile, validate, publish snapshot and run consumers",
    start_date=datetime(2026, 1, 1),
    schedule="30 8,21 * * *",
    catchup=False,
    max_active_runs=1,
    default_args={
        "owner": "anchor",
        "retries": 1,
        "retry_delay": timedelta(minutes=10),
        "retry_exponential_backoff": True,
        "max_retry_delay": timedelta(minutes=30),
    },
    tags=["lakehouse", "eod"],
) as dag:
    initialize = _job("initialize", ["stage", "--stage", "initialize"])
    silver = _job("silver", ["stage", "--stage", "silver"])
    for group in ("vn", "us", "international", "crypto"):
        name = "ingest_" + group
        initialize >> _job(name, ["stage", "--stage", name]) >> silver
    tail = silver
    for name in ("reconcile", "freeze", "gold", "quality_gate", "commit_snapshot"):
        stage = _job(name, ["stage", "--stage", name])
        tail >> stage
        tail = stage
    tail >> _job("universe_forecast", [
        "universe-forecast", "--model", "linear_regression,arima,lstm", "--no-train"])
    tail >> _job("global_forecast", ["global-forecast"])
    tail >> _job("settle", ["settle"])
    tail >> _job("serving", ["serving"])
    tail >> _job("walk_forward", [
        "walk-forward", "--strategy", "ma_crossover,rsi_strategy", "--per-exchange", "8"])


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


# 19:15 UTC là 02:15 sáng hôm sau tại Việt Nam. Đánh giá độc lập với lịch nạp giá.
with DAG(
    dag_id="anchor_agent_quality",
    description="Offline agent checks and anonymous feedback counts",
    schedule="15 19 * * *",
    start_date=datetime(2026, 1, 1),
    is_paused_upon_creation=False,
    catchup=False,
    max_active_runs=1,
    tags=["anchor", "agent"],
) as agent_quality_dag:
    # Chạy riêng để dữ liệu giả trong bài kiểm tra không bao giờ lọt vào phiên chat.
    DockerOperator(
        task_id="evaluate_agent",
        image=BATCH_IMAGE,
        entrypoint="python",
        command=["-m", "scripts.agent_quality"],
        docker_url="unix://var/run/docker.sock",
        network_mode=BATCH_NETWORK,
        auto_remove="success",
        mount_tmp_dir=False,
        mounts=_source_mounts("app", "scripts", "tests/fixtures"),
        # DATABASE_URL rỗng để SQLAlchemy dùng địa chỉ mysql của mạng Compose.
        environment={"DATABASE_URL": "", "LLM_PROVIDER": "local", "GEMINI_API_KEY": "", "ANCHOR_E5": "0",
                     "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"},
        private_environment={k: v for k, v in BATCH_ENV.items() if k.startswith("MYSQL_")},
        execution_timeout=timedelta(minutes=10),
        do_xcom_push=False,
    )
