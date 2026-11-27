import { api, ApiEnvelope } from "@/api/client";
import {
  BacktestLimits,
  BacktestResult,
  MultiSymbolReport,
  WalkForwardResult,
} from "@/types/backtesting";

export async function runBacktest(payload: Record<string, unknown>) {
  const { data } = await api.post<ApiEnvelope<BacktestResult>>("/backtests/run", payload);
  return data.data;
}

/**
 * The walk-forward validation of ONE symbol, window by window.
 *
 * WHY THIS IS A SEPARATE CALL
 * ---------------------------
 * The single-symbol backtest answers "what happened on this stock", and
 * the multi-symbol report answers "does it work in general". This one
 * sits in between: it runs the SAME rolling windows on one symbol and
 * returns every window's own numbers, so the population median can be
 * traced back to a single out-of-sample slice.
 *
 * It is a separate endpoint rather than a mode of `/backtests/run`
 * because the response shape is different - the run returns an equity
 * curve, the walk-forward returns a list of windows.
 */
export async function runWalkForward(payload: Record<string, unknown>) {
  const { data } = await api.post<ApiEnvelope<WalkForwardResult>>(
    "/backtests/walk-forward",
    payload,
  );
  return data.data;
}

/**
 * The bounds and rules the server enforces.
 *
 * WHY THE FORM FETCHES THEM
 * -------------------------
 * The form has to refuse a value the server will refuse, and it has to
 * refuse it with the SAME rule. Two copies of the same bound drift
 * apart the moment one of them is edited - and then the form either
 * lets through a value the server rejects (HTTP 422 with no clue which
 * field was wrong) or blocks a value the server would accept.
 */
export async function fetchBacktestLimits(): Promise<BacktestLimits> {
  const { data } = await api.get<ApiEnvelope<BacktestLimits>>("/backtests/limits");
  return data.data;
}

export async function fetchBacktestHistory(symbol?: string) {
  const { data } = await api.get<ApiEnvelope<Record<string, unknown>[]>>("/backtests/history", {
    params: { symbol },
  });
  return data.data;
}

/**
 * The multi-symbol walk-forward report.
 *
 * The report is produced AHEAD OF TIME - by the nightly `walk-forward`
 * cron job, which stores it in the lakehouse's `backtests` layer - and
 * the endpoint only reads it. The run replays ~100 symbols over ~37
 * windows each, which takes ~75 seconds of CPU, far too slow for a
 * request handler.
 *
 * The endpoint returns `{ available: false, reason }` when the report
 * has not been produced yet, and the page shows that reason instead of
 * a placeholder.
 */
export async function fetchMultiSymbolReport(strategy: string) {
  const { data } = await api.get<ApiEnvelope<MultiSymbolReport>>(
    "/backtests/multi-symbol-report",
    { params: { strategy } },
  );
  return data.data;
}
