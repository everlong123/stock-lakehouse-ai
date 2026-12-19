"""Manual acceptance DAG. Each run has a private catalog and local lake under logs."""

import os
from datetime import datetime, timedelta
from pathlib import PurePosixPath

from airflow import DAG
from airflow.providers.docker.operators.docker import DockerOperator
from docker.types import Mount


def replay(stage, sample):
    logs = PurePosixPath(os.environ["HOST_LOGS_DIR"])
    return DockerOperator(
        task_id=stage,
        image=os.environ.get("AIRFLOW_BATCH_IMAGE", "stock-lakehouse-backend:latest"),
        entrypoint="python",
        command=["-m", "scripts.rehearse_daily", "--stage", stage, *(["--sample"] if sample else [])],
        docker_url="unix://var/run/docker.sock",
        network_mode=os.environ.get("AIRFLOW_BATCH_NETWORK", "stock-lakehouse-ai_app_net"),
        extra_hosts={"minio": os.environ.get("MINIO_HOST_IP", "host-gateway")},
        mounts=[
            Mount(
                source=str(logs.parent / name),
                target=f"/app/{name}",
                type="bind",
                read_only=name != "logs",
            )
            for name in ("app", "scripts", "logs")
        ]
        + [Mount(source="stock_lakehouse_replay_data", target="/app/data", type="volume")],
        environment={
            "MINIO_ENDPOINT": "minio:9000",
            "REPLAY_RUN_ID": "{{ run_id }}",
            "STORAGE_BACKEND": "local",
            "AUTO_REFRESH_ENABLED": "false",
            "AUTO_PREDICT_ENABLED": "false",
            "TZ": "UTC",
        },
        mount_tmp_dir=False,
        auto_remove="success",
        execution_timeout=timedelta(hours=2),
    )


def build_replay(sample=False):
    with DAG(
        dag_id="lakehouse_replay_sample" if sample else "lakehouse_replay_966",
        schedule=None,
        start_date=datetime(2026, 1, 1),
        catchup=False,
        max_active_runs=1,
        is_paused_upon_creation=False,
        default_args={"retries": 1, "retry_delay": timedelta(minutes=2)},
        tags=["lakehouse", "acceptance"],
    ) as dag:
        initialize = replay("initialize", sample)
        tail = replay("silver", sample)
        for group in ("vn", "us", "international", "crypto"):
            initialize >> replay("ingest_" + group, sample) >> tail
        for stage in ("reconcile", "freeze", "gold", "quality_gate", "commit_snapshot", "serving"):
            tail = tail >> replay(stage, sample)
    return dag


if os.environ.get("HOST_LOGS_DIR"):
    sample_dag = build_replay(sample=True)
    dag = build_replay()
