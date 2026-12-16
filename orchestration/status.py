"""Publish a minimal, read-only view of the local Airflow 2 scheduler."""
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError


# Điều kiện value quyết định nhánh nào cung cấp giá trị trả về.
def utc(value):
    return value.replace(tzinfo=timezone.utc).isoformat() if value else None


# Biến data giữ kết quả được chuyển về nơi gọi.
def snapshot(connection):
    query = connection.exec_driver_sql
    dag = "lakehouse_daily"
    now = datetime.now(timezone.utc)
    heartbeat = query(
        "SELECT MAX(latest_heartbeat) FROM job WHERE job_type='SchedulerJob' AND state='running'"
    ).scalar()
    healthy = heartbeat and (now - heartbeat.replace(tzinfo=timezone.utc)).total_seconds() < 30
    schedule = query("SELECT is_paused,is_active,next_dagrun_create_after FROM dag WHERE dag_id=%s", (dag,)).fetchone()
    run = query("SELECT run_id,state,start_date,end_date FROM dag_run WHERE dag_id=%s "
                "ORDER BY id DESC LIMIT 1", (dag,)).fetchone()
    data = {"observed_at": now.isoformat(), "scheduler": "healthy" if healthy else "unhealthy",
            "heartbeat": utc(heartbeat),
            "enabled": bool(schedule and schedule[1] and not schedule[0]),
            "next_run": utc(schedule[2]) if schedule else None, "tasks": {}}
    if run:
        data.update(run_id=run[0], state=run[1], started=utc(run[2]), finished=utc(run[3]))
        for name, state in query("SELECT task_id,state FROM task_instance WHERE dag_id=%s AND run_id=%s",
                                 (dag, run[0])):
            data["tasks"][name] = state or "pending"
    return data


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    target = Path("/status/airflow.json")
    engine = create_engine(Path("/reader/connection").read_text(), pool_pre_ping=True)
    while True:
        try:
            with engine.begin() as db:
                payload = snapshot(db)
            tmp = target.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload), encoding="utf-8")
            tmp.replace(target)
        except (SQLAlchemyError, OSError, ValueError) as exc:
            print(f"Airflow status unavailable: {exc}", flush=True)
        time.sleep(15)
