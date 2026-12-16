"""Audit every scored forecast's direction label via MySQL.

WHAT THIS CHECKS
----------------
1. Stored ``direction_correct`` matches: sign(predicted - reference) vs
   sign(actual - reference). Flat actual sessions are excluded (NULL).
2. How often consecutive rows on the table look opposite on a chart
   (forecast 10→11 down, actual 10→11 up) while the later row is still
   labelled correctly vs its own prior close. That is not a scoring bug.
3. Optional ``--gold``: ``reference_close`` vs previous Gold bar (sample).

Does not rewrite rows. Use ``repair_prediction_scores.py --apply`` if (1) fails.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


# Khi gọi _sign, giá trị truyền vào được gắn với move theo chữ ký hàm.
def _sign(move: float) -> int:
    if move > 0:
        return 1
    if move < 0:
        return -1
    return 0


# Điều kiện pred_dir == act_dir quyết định nhánh nào cung cấp giá trị trả về.
def _recompute(predicted: float, actual: float, reference: float | None) -> int | None:
    if reference is None:
        return None
    try:
        reference = float(reference)
        predicted = float(predicted)
        actual = float(actual)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(reference) or reference == 0:
        return None
    pred_dir = _sign(predicted - reference)
    act_dir = _sign(actual - reference)
    if act_dir == 0:
        return None
    return 1 if pred_dir == act_dir else 0


# Vòng for lấy lần lượt từng phần tử trong rows và gán vào row để xử lý.
def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", action="store_true")
    parser.add_argument("--gold-limit", type=int, default=40)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=13307)
    parser.add_argument("--user", default="root")
    parser.add_argument("--password", default="123456")
    parser.add_argument("--database", default="stock_lakehouse")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    try:
        conn = pymysql.connect(
            host=args.host,
            port=args.port,
            user=args.user,
            password=args.password,
            database=args.database,
            connect_timeout=10,
            read_timeout=120,
            cursorclass=pymysql.cursors.DictCursor,
        )
    except pymysql.err.OperationalError as exc:
        print(f"Cannot reach MySQL at {args.host}:{args.port} - {exc}")
        sys.exit(2)

    mismatches: list[dict] = []
    consecutive_chart_vs_row: list[dict] = []
    missing_reference = 0
    by_key: dict[tuple[str, str], list[dict]] = defaultdict(list)

    with conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, symbol, model_name, target_session, predicted_close,
                       actual_close, reference_close, direction_correct
                FROM predictions
                WHERE actual_close IS NOT NULL
                ORDER BY symbol, model_name, target_session
                """
            )
            rows = list(cur.fetchall())

    scored = len(rows)
    for row in rows:
        expected = _recompute(row["predicted_close"], row["actual_close"], row["reference_close"])
        stored = row["direction_correct"]
        if stored is not None:
            stored = int(stored)
        if stored != expected:
            mismatches.append(
                {
                    "id": row["id"],
                    "symbol": row["symbol"],
                    "model": row["model_name"],
                    "target_session": str(row["target_session"]),
                    "predicted": row["predicted_close"],
                    "actual": row["actual_close"],
                    "reference": row["reference_close"],
                    "stored_direction": stored,
                    "recomputed_direction": expected,
                }
            )
        if row["reference_close"] is None:
            missing_reference += 1
        by_key[(row["symbol"], row["model_name"])].append(row)

    # items() lấy từng cặp khóa và giá trị của by_key để gán vào ((symbol, model), series).
    for (symbol, model), series in by_key.items():
        for prev, cur in zip(series, series[1:]):
            forecast_step = _sign(float(cur["predicted_close"]) - float(prev["predicted_close"]))
            actual_step = _sign(float(cur["actual_close"]) - float(prev["actual_close"]))
            if forecast_step == 0 or actual_step == 0:
                continue
            chart_agree = forecast_step == actual_step
            row_ok = cur["direction_correct"]
            if row_ok is not None:
                row_ok = int(row_ok)
            if (not chart_agree) and row_ok == 1:
                consecutive_chart_vs_row.append(
                    {
                        "symbol": symbol,
                        "model": model,
                        "from": str(prev["target_session"]),
                        "to": str(cur["target_session"]),
                        "forecast_from": prev["predicted_close"],
                        "forecast_to": cur["predicted_close"],
                        "actual_from": prev["actual_close"],
                        "actual_to": cur["actual_close"],
                        "row_direction_on_to": row_ok,
                        "reference_on_to": cur["reference_close"],
                    }
                )

    gold_checked = 0
    gold_reference_mismatch: list[dict] = []
    if args.gold:
        from app.lakehouse.gold import GoldLayer
        from app.services.forecast_scoring import _closes_by_session

        gold = GoldLayer()
        seen_symbols: list[str] = []
        for symbol, _model in sorted(by_key):
            if symbol in seen_symbols:
                continue
            if len(seen_symbols) >= args.gold_limit:
                break
            seen_symbols.append(symbol)
            try:
                frame = gold.read(symbol)
            except Exception as exc:  # noqa: BLE001
                gold_reference_mismatch.append({"symbol": symbol, "error": str(exc)})
                continue
            closes = _closes_by_session(frame)
            days = sorted(closes)
            # Trong biểu thức tạo prior, i lần lượt nhận từng phần tử của range(1, len(days)).
            prior = {days[i]: closes[days[i - 1]] for i in range(1, len(days))}
            for (_sym, _mod), series in by_key.items():
                if _sym != symbol:
                    continue
                for row in series:
                    gold_checked += 1
                    day = row["target_session"]
                    if not isinstance(day, date):
                        continue
                    expected_ref = prior.get(day)
                    if expected_ref is None or row["reference_close"] is None:
                        continue
                    if not math.isclose(
                        float(row["reference_close"]),
                        float(expected_ref),
                        rel_tol=1e-4,
                        abs_tol=1e-4,
                    ):
                        gold_reference_mismatch.append(
                            {
                                "symbol": symbol,
                                "model": row["model_name"],
                                "target_session": day.isoformat(),
                                "stored_reference": row["reference_close"],
                                "gold_prior_close": expected_ref,
                            }
                        )

    report = {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "scored_rows": scored,
        "symbol_model_series": len(by_key),
        "direction_formula_mismatches": len(mismatches),
        "missing_reference": missing_reference,
        "consecutive_chart_opposite_but_row_correct": len(consecutive_chart_vs_row),
        "gold_checked_rows": gold_checked if args.gold else None,
        "gold_reference_mismatches": len(gold_reference_mismatch) if args.gold else None,
        "note": (
            "Direction is vs the prior close on THAT row, not vs the previous "
            "row on the chart. consecutive_chart_opposite_but_row_correct is "
            "expected and is not a scoring bug."
        ),
        "mismatch_samples": mismatches[:30],
        "chart_confusion_samples": consecutive_chart_vs_row[:20],
        "gold_mismatch_samples": gold_reference_mismatch[:20] if args.gold else [],
    }
    text = json.dumps(report, indent=2, ensure_ascii=False, default=str)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    # Trong biểu thức tạo summary, (k, v) lần lượt nhận từng phần tử của report.items(). Phần if giữ lại
    # các phần tử thỏa điều kiện.
    summary = {k: v for k, v in report.items() if not k.endswith("samples") and k != "note"}
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(report["note"])
    if mismatches:
        print("FAIL: stored direction_correct disagrees with the formula.")
        sys.exit(1)
    print("OK: every scored row's direction matches the formula.")


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
