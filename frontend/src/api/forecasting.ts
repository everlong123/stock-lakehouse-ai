import { api, ApiEnvelope } from "@/api/client";
import {
  AccuracyResponse,
  ForecastResponse,
  ModelMetrics,
  PublishedForecastResponse,
  VerifiedPublications,
} from "@/types/forecasting";

// Gửi cấu hình huấn luyện mô hình tới máy chủ.
// Gửi cấu hình đã chọn cho tác vụ huấn luyện trên máy chủ.
export async function trainModel(payload: Record<string, unknown>) {
  const { data } = await api.post<ApiEnvelope<Record<string, unknown>>>("/forecast/train", payload);
  return data.data;
}

// Dấu | liệt kê các giá trị hợp lệ của PathMethod. Mỗi lần dùng chỉ chọn một giá trị trong danh sách.
export type PathMethod = "direct" | "recursive" | "persistence" | "arima" | "lstm";

// Kiểu ReplayWindow mô tả dữ liệu có các trường như origin, anchor, paths. TypeScript dùng mô tả này
// để kiểm tra cách truyền và đọc dữ liệu.
interface ReplayWindow {
  origin: string;
  anchor: number;
  paths: Record<"direct" | "recursive" | "persistence", number[]> & Partial<Record<"arima" | "lstm", number[]>>;
  dates: string[];
  actual: number[] | null;
}

// Kiểu ReplayReport mô tả dữ liệu có các trường như model_versions, unavailable_models, data_version.
// TypeScript dùng mô tả này để kiểm tra cách truyền và đọc dữ liệu.
interface ReplayReport {
  model_versions: Record<string, string | null>;
  unavailable_models: Record<string, string>;
  data_version: string | null;
  windows: ReplayWindow[];
  latest: ReplayWindow | null;
  latest_reason: string | null;
  skipped: Array<{ origin: string; reason: string }>;
  scores: Array<{ method: PathMethod; mae_by_step: number[]; daily_direction_accuracy: number }>;
}

// return chuyển giá trị của biểu thức data.data về chỗ gọi fetchPathReplay.
export async function fetchPathReplay(symbol: string) {
  const { data } = await api.get<ApiEnvelope<ReplayReport>>(`/forecast/path-replay/${encodeURIComponent(symbol)}`);
  return data.data;
}

// Tính dự báo mới cho mã và mô hình; mặc định dự báo 5 phiên.
// Lấy kết quả dự báo theo mã, mô hình và số phiên cần tính.
export async function predictModel(symbol: string, model_name: string, horizon = 5) {
  const { data } = await api.post<ApiEnvelope<ForecastResponse>>(
    "/forecast/predict",
    { symbol, model_name, horizon },
  );
  return data.data;
}

// Lấy các chỉ số mô hình và đường cơ sở để so sánh.
export async function compareModels(symbol: string) {
  const { data } = await api.get<ApiEnvelope<{ models: ModelMetrics[]; baseline?: ModelMetrics | null; comparison_scope?: string; note: string }>>(`/forecast/compare/${symbol}`);
  return data.data;
}

/**
 * The verified forecasts: what the system predicted, and what happened.
 *
 * WHY THIS IS SEPARATE FROM `/forecast/predict`: the predict endpoint
 * returns a fresh computation for the chart, including the model's
 * backtest history. This one returns only the forecasts that were
 * PUBLISHED and then CHECKED against a real close - the evidence that
 * the system works outside the training set.
 */
// Lấy dự báo đã đối chiếu thực tế; bộ lọc mã và mô hình là tùy chọn.
// Tải kết quả đã đối chiếu trong giới hạn mẫu được yêu cầu.
export async function fetchVerifiedPublications(symbol: string): Promise<VerifiedPublications> {
  const { data } = await api.get<ApiEnvelope<VerifiedPublications>>(
    `/forecast/verified/${encodeURIComponent(symbol)}`,
  );
  return data.data;
}

// return chuyển giá trị của biểu thức data.data về chỗ gọi fetchForecastAccuracy.
export async function fetchForecastAccuracy(
  symbol?: string,
  modelName?: string,
  limit = 180,
): Promise<AccuracyResponse> {
  const params: Record<string, string | number> = { limit };
  if (symbol) params.symbol = symbol;
  if (modelName) params.model_name = modelName;
  const { data } = await api.get<ApiEnvelope<AccuracyResponse>>("/forecast/accuracy", { params });
  return data.data;
}

/**
 * The forecasts the system PUBLISHED for one symbol, one row per model.
 *
 * WHY THIS IS NOT `/forecast/predict`: the predict endpoint computes a
 * fresh forecast for the chart. This one reads the rows the nightly batch
 * wrote, so the numbers are exactly the ones the system committed to
 * before the session opened - the same rows the accuracy report later
 * scores.
 */
// Đọc dự báo đã công bố từ đợt xử lý trước, không tính dự báo mới.
// Tải các dự báo đã công bố để đối chiếu giữa nhiều mô hình.
export async function fetchPublishedForecasts(
  symbol: string,
): Promise<PublishedForecastResponse> {
  const { data } = await api.get<ApiEnvelope<PublishedForecastResponse>>(
    `/forecast/published/${symbol}`,
  );
  return data.data;
}
