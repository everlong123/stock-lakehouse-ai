"""Publish a minimal, read-only view of the local Airflow 2 scheduler."""
import json
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


def utc(value):
    return datetime.fromisoformat(value).replace(tzinfo=timezone.utc).isoformat() if value else None


def snapshot(db):
    dag = "lakehouse_daily"
    now = datetime.now(timezone.utc)
    heartbeat = db.execute("SELECT MAX(latest_heartbeat) FROM job WHERE job_type='SchedulerJob'").fetchone()[0]
    healthy = heartbeat and (now - datetime.fromisoformat(utc(heartbeat))).total_seconds() < 60
    schedule = db.execute("SELECT is_paused,is_active,next_dagrun_create_after FROM dag WHERE dag_id=?", (dag,)).fetchone()
    run = db.execute("SELECT run_id,state,start_date,end_date FROM dag_run WHERE dag_id=? "
                     "ORDER BY id DESC LIMIT 1", (dag,)).fetchone()
    data = {"observed_at": now.isoformat(), "scheduler": "healthy" if healthy else "unhealthy",
            "enabled": bool(schedule and schedule[1] and not schedule[0]),
            "next_run": utc(schedule[2]) if schedule else None, "tasks": {}}
    if run:
        data.update(run_id=run[0], state=run[1], started=utc(run[2]), finished=utc(run[3]))
        for name, state in db.execute("SELECT task_id,state FROM task_instance WHERE dag_id=? AND run_id=?",
                                      (dag, run[0])):
            data["tasks"][name] = state or "pending"
    return data


if __name__ == "__main__":
    target = Path("/status/airflow.json")
    while True:
        try:
            with closing(sqlite3.connect("file:/db/airflow.db?mode=ro", uri=True)) as db:
                db.execute("BEGIN")
                payload = snapshot(db)
            tmp = target.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload), encoding="utf-8")
            tmp.replace(target)
        except (sqlite3.Error, OSError, ValueError) as exc:
            print(f"Airflow status unavailable: {exc}", flush=True)
        time.sleep(15)
