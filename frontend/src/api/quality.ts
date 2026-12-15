import { api, ApiEnvelope } from "@/api/client";

/**
 * The data quality gate's verdict.
 *
 * WHY A DEDICATED TYPE
 * --------------------
 * The gate reports seven checks, each with its own status, and the page
 * renders them as a checklist. A `Record<string, unknown>` would make every
 * field access a cast, and the casts are where a typo becomes a silently
 * wrong number on screen.
 */
// Kết quả một phép kiểm tra, gồm số lượng và chi tiết vi phạm.
export interface QualityCheck {
  status: "passed" | "warning" | "failed" | "unavailable";
  checked: number;
  failed: number;
  warned: number;
  reason: string;
  offenders: string[];
  details: Record<string, unknown>;
}

// Tổng hợp kết luận, các phép kiểm tra và lịch sử cổng chất lượng.
export interface QualityGateSummary {
  verdict: "passed" | "warning" | "failed" | "unavailable" | "unknown";
  checked_at: string | null;
  airflow_run_id?: string | null;
  elapsed_seconds?: number;
  provider_batch_size?: number;
  universe_size?: number;
  checks: Record<string, QualityCheck>;
  history: Array<{ checked_at: string | null; verdict: string }>;
  verdict_trend?: "improving" | "degrading" | "flat";
  note?: string;
}

/** The gate's stored snapshot. It does not run the gate. */
// Đọc kết quả chất lượng đã lưu mà không chạy kiểm tra mới.
// Đọc kết quả chất lượng đã lưu gần nhất để hiển thị ngay trên trang hệ thống.
export async function fetchQualityGate(): Promise<QualityGateSummary> {
  const { data } = await api.get<ApiEnvelope<QualityGateSummary>>("/quality/gate");
  return data.data;
}

type QualityGateRun = Pick<QualityGateSummary, "verdict" | "checked_at" | "checks" | "provider_batch_size"> & {
  scope: "universe" | "selected";
  symbols_count: number;
};

/**
 * Run the gate now and return the fresh snapshot.
 *
 * This is the manual counterpart of the nightly job. It costs a provider
 * round-trip per symbol in the batch, so the button shows a pending state
 * for as long as it takes.
 */
// Chạy kiểm tra chất lượng; danh sách mã lọc là tùy chọn.
// Yêu cầu chạy lại phép kiểm tra trên phạm vi mã được chọn.
export async function runQualityGate(symbols?: string): Promise<QualityGateRun> {
  const { data } = await api.post<ApiEnvelope<QualityGateRun>>("/quality/gate/run", null, {
    timeout: 900000,
    params: symbols ? { symbols } : {},
  });
  return data.data;
}
