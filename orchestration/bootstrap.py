"""Prepare Airflow's own MySQL schema and import completed local runs once."""

import os
import secrets
import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path

import MySQLdb


# Trong thân hàm có lời gọi cursor.execute trong khối xử lý.
def provision(cursor, user, path, privileges):
    if not path.exists():
        password = secrets.token_hex(24)
        cursor.execute("CREATE USER IF NOT EXISTS %s@'%%' IDENTIFIED BY %s", (user, password))
        # The local config volume may have been recreated while MySQL persisted.
        cursor.execute("ALTER USER %s@'%%' IDENTIFIED BY %s", (user, password))
        tmp = path.with_suffix(".tmp")
        tmp.write_text(f"mysql+mysqldb://{user}:{password}@mysql/airflow?charset=utf8mb4")
        tmp.replace(path)
    cursor.execute(f"GRANT {privileges} ON airflow.* TO %s@'%%'", (user,))


# Trong thân hàm có lời gọi cursor.execute('SELECT 1 FROM dag_run LIMIT 1').
def import_history(cursor):
    legacy = Path("/legacy/airflow.db")
    cursor.execute("SELECT 1 FROM dag_run LIMIT 1")
    if cursor.fetchone() or not legacy.is_file():
        return
    with closing(sqlite3.connect(f"file:{legacy}?mode=ro", uri=True)) as source:
        source.execute("BEGIN")
        active = source.execute("SELECT run_id FROM dag_run WHERE state IN ('running','queued')").fetchall()
        if active:
            # A stopped scheduler can hand over a pending retry without a live worker.
            resume = os.environ.get("RESUME_RETRY_RUN")
            states = {row[0] for row in source.execute(
                "SELECT state FROM task_instance WHERE run_id=?", (resume,)
            )}
            if active != [(resume,)] or states != {"success", "up_for_retry"}:
                raise RuntimeError("Finish the active SQLite DAG run before switching to MySQL")
        cursor.execute("SELECT version_num FROM alembic_version")
        if cursor.fetchone() != source.execute("SELECT version_num FROM alembic_version").fetchone():
            raise RuntimeError("Airflow schema revisions differ")
        # Airflow creates the default log templates during its own migration.
        for table in ("dag", "dag_run", "task_instance", "task_instance_history", "task_fail",
                      "task_reschedule", "xcom", "rendered_task_instance_fields", "log"):
            # Airflow's CLI has already written audit events in the new database.
            # No other table references these event IDs.
            projection = "*"
            if table == "log":
                projection = ", ".join(
                    f'"{name}"' for _, name, *_ in source.execute("PRAGMA table_info(log)") if name != "id"
                )
            rows = source.execute(f"SELECT {projection} FROM {table}")
            columns = ", ".join(f"`{column[0]}`" for column in rows.description)
            params = ", ".join(["%s"] * len(rows.description))
            records = rows.fetchall()
            if records:
                cursor.executemany(f"INSERT INTO `{table}` ({columns}) VALUES ({params})", records)
            print(f"Imported {table}: {len(records)}", flush=True)


# Trong thân hàm có lời gọi subprocess.run trong khối xử lý.
def main():
    os.umask(0o077)
    connection = Path("/config/connection")
    with closing(MySQLdb.connect(host="mysql", user="root", passwd=os.environ.pop("MYSQL_ROOT_PASSWORD"))) as db:
        with db.cursor() as cursor:
            cursor.execute("CREATE DATABASE IF NOT EXISTS airflow CHARACTER SET utf8mb4 COLLATE utf8mb4_bin")
            provision(cursor, "airflow_local", connection, "ALL PRIVILEGES")
            provision(cursor, "airflow_monitor", Path("/reader/connection"), "SELECT")
    os.environ["AIRFLOW__DATABASE__SQL_ALCHEMY_CONN"] = connection.read_text()
    subprocess.run(["airflow", "db", "migrate"], check=True)
    from sqlalchemy import create_engine

    with closing(create_engine(connection.read_text()).raw_connection()) as db:
        with db.cursor() as cursor:
            import_history(cursor)
        db.commit()


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
