"""Read-only session audit. Never replace a missing historical input with today's quote."""

from datetime import UTC, datetime, timedelta

import pandas as pd
import sqlalchemy as sa

from app.core.constants import currency_for_symbol
from app.database.models.prediction import Prediction
from app.lakehouse import catalog, contracts, gold_schema
from app.lakehouse.bronze import symbol_prefix
from app.lakehouse.exchange_timezone import session_days
from app.lakehouse.gold import GoldLayer
from app.lakehouse.parquet_manager import filter_keys_by_window

BARS = ("open", "high", "low", "close", "adj_close", "volume")
FEATURES = ("sma_20", "sma_50", "rsi_14", "macd", "market_return", "atr", "obv")
QUALITY = (
    "source_count",
    "record_count",
    "missing_count",
    "error_count",
    "duplicate_count",
    "same_bar_count",
    "quality_status",
    "rule_version",
    "quarantine",
)


def history(symbol, layer):
    """Only approved versions or those referenced by a publication can be replayed."""
    choices, incidents = {}, []
    if catalog.enabled():
        m, b = catalog.members, catalog.batches
        with catalog.database().connect() as conn:
            query = (
                sa.select(
                    m.c.version, m.c.snapshot, m.c.details, m.c.decision, b.c.committed, b.c.started
                )
                .join(b, b.c.id == m.c.snapshot)
                .where(m.c.symbol == symbol)
                .order_by(b.c.started.desc())
                .limit(100)
            )
            for row in conn.execute(query).mappings():
                details = row["details"]
                ingest = details.get("ingest") or {}
                info = {
                    "snapshot": row["snapshot"],
                    "decision": row["decision"],
                    "started": row["started"],
                    "issues": details.get("issues", []),
                    "warnings": details.get("warnings", []),
                    "missing": details.get("missing", []),
                    "updated_rows": (details.get("ingest") or {}).get("updated_rows"),
                }
                if row["decision"] != "PASS" or info["updated_rows"]:
                    incidents.append(info)
                if row["version"] and row["committed"] and row["decision"] in ("PASS", "WARNING"):
                    choices.setdefault(
                        row["version"],
                        {
                            **info,
                            "kind": "snapshot",
                            "published_at": row["committed"].replace(tzinfo=UTC),
                            "gold_at": details.get("gold_at"),
                            "checksum": details.get("checksum"),
                            "mode": details.get("mode"),
                            "timing": {
                                k: ingest.get(k) for k in ("received_at", "bronze_at", "silver_at")
                            }
                            if not details.get("carried_from")
                            else {},
                        },
                    )
            # Older installations kept the Gold version on the forecast before the SQL catalog existed.
            if not sa.inspect(conn).has_table(Prediction.__tablename__):
                return _versions(layer, symbol, choices, incidents)
            for version in conn.scalars(
                sa.select(Prediction.data_version)
                .where(Prediction.symbol == symbol, Prediction.data_version.is_not(None))
                .distinct()
                .order_by(Prediction.data_version.desc())
                .limit(60)
            ):
                choices.setdefault(version, {"kind": "forecast"})
    return _versions(layer, symbol, choices, incidents)


def _versions(layer, symbol, choices, incidents):
    if not layer.snapshot:
        current = layer._published(symbol).get("version")
        if current:
            choices[current] = {"kind": "current"}
        # Local mode also supports a standalone archive without MySQL.
        for key in layer.storage.list_objects("gold", "_committed/"):
            # Local storage uses full filesystem paths. MinIO returns relative keys.
            parts = str(key).replace("\\", "/").split("/")
            if len(parts) >= 3 and parts[-3] == "_committed" and parts[-1] == symbol + ".json":
                choices.setdefault(parts[-2], {"kind": "archive"})
    else:
        current = layer.versions.get(symbol)
    if current and current not in choices:
        choices[current] = {"kind": "current", "snapshot": layer.snapshot}
    versions = sorted(choices, reverse=True)
    if current in choices:
        versions.remove(current)
        versions.insert(0, current)
    return {
        "current": current,
        "versions": [dict(version=v, **choices[v]) for v in versions[:100]],
        "incidents": incidents[:30],
    }


def values(row, fields):
    return {
        k: float(row[k]) if pd.notna(row.get(k)) and abs(float(row[k])) < float("inf") else None
        for k in fields
    }


def select_day(frame, symbol, day):
    if frame.empty:
        return frame
    frame = frame.assign(timestamp=pd.to_datetime(frame.timestamp, utc=True))
    return frame.loc[frame.symbol.eq(symbol) & session_days(frame).eq(day)]


def upstream(store, manifest, symbol, day, row):
    stamp = row.timestamp
    silver_ref = bronze_ref = None
    for start, end, silver, bronze in manifest.get("input_ranges", []):
        if pd.Timestamp(start) <= stamp <= pd.Timestamp(end):
            silver_ref, bronze_ref = silver, bronze
            break
    result = {}
    if not silver_ref:
        # Legacy Gold saved a set of input manifests, not a row-level mapping.
        # Match both the original receipt and the exact manifest before using live Silver.
        frame = store.read_prefix_window(
            "silver", symbol_prefix(symbol), stamp.date(), stamp.date()
        )
        match = select_day(frame, symbol, day)
        if len(match) != 1:
            return {**result, "lineage_reason": "legacy_session_not_unique"}
        item = match.iloc[0]
        silver_ref = item.get("silver_manifest")
        if (
            not isinstance(silver_ref, str)
            or silver_ref not in (manifest.get("silver_inputs") or {}).get("versions", [])
            or item.timestamp != stamp
            or pd.isna(item.get("ingestion_time"))
            or pd.isna(row.get("ingestion_time"))
            or item.get("ingestion_time") != row.get("ingestion_time")
            or values(item, BARS) != values(row, BARS)
        ):
            return {**result, "lineage_reason": "legacy_input_mismatch"}
        bronze_ref = item.get("bronze_version")
        result["matched_legacy"] = True
    if not silver_ref or not store.exists("silver", silver_ref):
        return {**result, "lineage_reason": "silver_manifest_missing"}
    quality = store.read_json("silver", silver_ref)
    result["silver"] = {"manifest": silver_ref, **{k: quality.get(k) for k in QUALITY}}
    if (
        not isinstance(bronze_ref, str)
        or bronze_ref not in (quality.get("bronze_inputs") or {}).get("versions", [])
        or not store.exists("bronze", bronze_ref)
    ):
        return {**result, "lineage_reason": "bronze_reference_missing"}
    raw = select_day(store.read_parquet("bronze", bronze_ref), symbol, day)
    if raw.empty:
        return {**result, "lineage_reason": "bronze_session_missing"}
    result["bronze"] = {
        "partition": bronze_ref,
        "checksum": contracts.digest(raw),
        "count": len(raw),
        "observations": [values(r, BARS) for _, r in raw.tail(10).iterrows()],
    }
    return result


def _linked_forecasts(symbol, version):
    """Look up only an already approved version, even on pre-catalog installations."""
    from app.database.session import check_database_connection

    if not catalog.enabled() and not check_database_connection():
        return None
    try:
        with catalog.database().connect() as conn:
            if not sa.inspect(conn).has_table(Prediction.__tablename__):
                return None
            query = (
                sa.select(Prediction.model_name, Prediction.target_session, Prediction.input_data_end)
                .where(Prediction.symbol == symbol, Prediction.data_version == version)
                .order_by(Prediction.target_session.desc())
                .limit(20)
            )
            return [dict(row) for row in conn.execute(query).mappings()]
    except sa.exc.SQLAlchemyError:
        # A ledger outage does not invalidate the independently verified Gold trace.
        return None


def trace(symbol, version=None, day=None):
    layer = GoldLayer()
    result = history(symbol, layer)
    result.update(symbol=symbol, currency=currency_for_symbol(symbol))
    version = version or result["current"]
    if not version:
        return result
    entry = next((v for v in result["versions"] if v["version"] == version), None)
    if entry is None:
        raise LookupError("Unpublished or unknown version")
    key = f"_manifests/{version}/{symbol}.json"
    if not layer.storage.exists("gold", key):
        return {**result, "unavailable": True, "lineage_reason": "gold_manifest_missing"}
    manifest = layer.storage.read_json("gold", key)
    if manifest.get("version") != version:
        raise LookupError("Version mismatch")
    keys = sorted(manifest["partitions"])
    selected = filter_keys_by_window(keys, day - timedelta(days=1), day) if day else keys[-2:]
    frame = layer._read_manifest(manifest, selected) if selected else pd.DataFrame()
    if day is None and not frame.empty:
        day = session_days(frame).max()
    result.update(
        session=day,
        selected=entry,
        run_id=manifest.get("run_id"),
        contract=manifest.get("contract"),
        partitions=len(keys),
    )
    match = select_day(frame, symbol, day)
    if len(match) != 1:
        result["matches"] = len(match)
        result["lineage_reason"] = "duplicate_session" if len(match) else "session_not_in_version"
        return result
    row = match.iloc[0]
    partition = filter_keys_by_window(selected, row.timestamp.date(), row.timestamp.date())
    result.update(
        source=row.get("source"),
        bar_at=row.timestamp,
        received_at=row.get("ingestion_time"),
        prices=values(row, BARS),
        indicators=values(row, FEATURES),
        gold_partition=manifest["partitions"][partition[0]] if len(partition) == 1 else None,
        row_checksum=contracts.digest(match),
        schema=gold_schema.describe(frame)["fields"],
    )
    result["inputs"] = {k: v for k, v in gold_schema.LINEAGE.items() if k in frame.columns}
    result.update(upstream(layer.storage, manifest, symbol, day, row))
    result["forecasts"] = _linked_forecasts(symbol, version)
    result["queried_at"] = datetime.now(UTC)
    return result
