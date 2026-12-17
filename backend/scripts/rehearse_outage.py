"""Run only through rehearse_outage.sh on a disposable, isolated MySQL."""

import json
import os
from time import monotonic, sleep

import sqlalchemy as sa

from app.lakehouse import catalog


def check(engine, expected):
    assert catalog.resolve(engine) == (expected, {"AAPL": expected})


def main():
    engine = sa.create_engine(
        sa.URL.create(
            "mysql+pymysql",
            username="probe",
            password=os.environ["MYSQL_PASSWORD"],
            host="outage-db",
            database="outage",
        ),
        pool_pre_ping=True,
        connect_args={"connect_timeout": 2, "read_timeout": 5},
    )
    for _ in range(90):
        try:
            with engine.connect() as conn:
                conn.execute(sa.text("SELECT 1"))
            break
        except sa.exc.OperationalError:
            sleep(2)
    catalog.metadata.create_all(engine)
    with engine.begin() as conn:
        conn.execute(catalog.head.insert().values(id=1))

    def publish(key):
        row = dict(symbol="AAPL", instrument="US:AAPL", version=key, decision="PASS", details={})
        catalog.publish(engine, key, [row], {"symbols": ["AAPL"]})

    initial, _ = catalog.begin(engine, "baseline")
    publish(initial)
    check(engine, initial)
    next_key, _ = catalog.begin(engine, "retry")
    print("READY_FOR_STOP", flush=True)
    start = monotonic()
    failures = 0
    while monotonic() - start < 480:
        try:
            check(engine, initial)
        except (sa.exc.OperationalError, sa.exc.InterfaceError):
            failures += 1
            if failures == 1:
                first = monotonic()
            last = monotonic()
        else:
            if failures and monotonic() - first >= 295:
                break
        sleep(5)
    if failures < 2 or last - first < 285:
        raise RuntimeError("Did not observe a sustained outage")
    check(engine, initial)
    publish(next_key)
    check(engine, next_key)
    publish(next_key)
    check(engine, next_key)
    print(
        json.dumps(
            dict(
                scope="Private MySQL 8.4 Docker stop/start, 5-second polling",
                failed_reads=failures,
                first_to_last_failure_s=round(last - first, 2),
                recovery_s=round(monotonic() - first, 2),
                old_snapshot_intact=True,
                pending_batch_retried=True,
                idempotent=True,
            )
        )
    )


if __name__ == "__main__":
    main()
