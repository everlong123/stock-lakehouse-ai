// Khai báo cấu trúc dự báo, khoảng bất định, đường cơ sở và số liệu kiểm chứng.
// Một điểm dự báo và giá thực tế nếu đã có.
export interface ForecastPoint {
  timestamp: string;
  actual: number | null;
  predicted: number;
  /**
   * The close of the session BEFORE the one being predicted.
   *
   * WHY IT IS CARRIED: it is the anchor of the naive persistence
   * baseline ("tomorrow equals today"), so the chart can draw the
   * baseline curve without recomputing it from a different data source.
   */
  reference_close?: number | null;
}

/**
 * The naive persistence baseline, scored on the same hold-out rows as
 * the model.
 *
 * WHY IT MATTERS: on a price series that behaves like a random walk,
 * "tomorrow's close equals today's close" is very hard to beat. A model
 * whose MAE equals this baseline has not learned anything, no matter how
 * good its curve looks.
 */
// Chỉ số đường cơ sở dự báo giá phiên sau bằng giá phiên trước.
export interface ForecastBaseline {
  available: boolean;
  name?: string;
  description?: string;
  sessions?: number;
  mae?: number | null;
  rmse?: number | null;
  mape?: number | null;
  directional_accuracy?: number | null;
  reason?: string;
}

/**
 * One band's two edges at one confidence level.
 *
 * WHY THE EDGES ARE ABSOLUTE PRICES
 * --------------------------------
 * The band is anchored on the model's own point estimate, so `low` and
 * `high` are prices the market could actually reach. The offsets are
 * also carried, because the frontend needs them to re-anchor the band
 * when the reader switches the chart to the "% change" view.
 */
// Biên giá tuyệt đối và độ lệch của một mức khoảng dự báo.
export interface ForecastBandLevel {
  lower_offset: number;
  upper_offset: number;
  low: number;
  high: number;
  center: number;
}

/** The band for one future session. */
// Khoảng bất định cho một phiên tương lai ở nhiều mức.
export interface ForecastBand {
  timestamp: string;
  horizon: number;
  predicted: number;
  levels: Record<string, ForecastBandLevel>;
  source?: string | null;
  spread_scale?: number | null;
  probability_above_anchor?: number | null;
  /**
   * The median residual, in price units.
   *
   * WHY IT IS CARRIED
   * -----------------
   * A large bias means the model is wrong in the SAME direction every
   * time - a systematic defect, not noise. When it is large enough, the
   * band does not even contain its own point estimate.
   */
  bias?: number | null;
  /** False when the band does not contain the model's own forecast. */
  contains_point_estimate?: boolean | null;
}

/** One replayed path built from measured hold-out residuals. */
// Kiểu ForecastScenario mô tả dữ liệu có các trường như name, label, source. TypeScript dùng mô tả này
// để kiểm tra cách truyền và đọc dữ liệu.
export interface ForecastScenario {
  name: string;
  label: string;
  source?: string;
  points: Array<{
    timestamp: string;
    predicted: number;
  }>;
}

/**
 * How the model's error spread compares with the naive baseline's.
 *
 * WHY IT IS SHOWN
 * ---------------
 * A band that is not narrower than the naive "tomorrow = today" band
 * means the model has added nothing, whatever the curve looks like.
 * Hiding this would make an honest but weak model look strong.
 */
// So sánh độ phân tán sai số của mô hình với đường cơ sở.
export interface ForecastBaselineComparison {
  available: boolean;
  model_residual_std?: number | null;
  baseline_residual_std?: number | null;
  ratio?: number | null;
  model_is_narrower?: boolean;
  verdict?: string;
  reason?: string;
}

/**
 * The empirical uncertainty band - the fan chart.
 *
 * WHY IT IS BUILT FROM MEASURED RESIDUALS
 * ---------------------------------------
 * The point forecast of a random-walk-like price is a straight line,
 * and a straight line alone implies a precision the model does not
 * have. This band says how wide the range of outcomes is, using the
 * model's OWN measured hold-out errors. It is NOT a simulated price
 * path and NOT a Gaussian assumption.
 */
// Khoảng bất định thực nghiệm được xây dựng từ sai số đo được.
export interface ForecastUncertainty {
  available: boolean;
  reason?: string;
  anchor_close?: number | null;
  anchor_timestamp?: string | null;
  residual_samples?: number | null;
  bands?: ForecastBand[];
  scenarios?: ForecastScenario[];
  levels?: Record<string, ForecastBandLevel>;
  probability_above_anchor?: number | null;
  band_source?: string | null;
  volatility_scaled?: boolean | null;
  spread_scale?: number | null;
  bias?: number | null;
  contains_point_estimate?: boolean | null;
  baseline_comparison?: ForecastBaselineComparison | null;
  interpretation?: string;
}

// Kết quả dự báo, chỉ số đánh giá và khoảng bất định tùy chọn.
export interface ForecastResponse {
  symbol: string;
  model_name: string;
  horizon: number;
  metrics: Record<string, number | null>;
  /**
   * Where the displayed metrics came from:
   * - "chart_holdout" - recomputed over exactly the history shown on the
   *   chart, so the number describes the curve below it.
   * - "training_split" - the metrics recorded when the model was trained.
   */
  metrics_source?: "chart_holdout" | "training_split" | "unavailable_independent_evaluation";
  /** The naive persistence baseline over the same rows. */
  baseline?: ForecastBaseline | null;
  /** The empirical uncertainty band around the forecast. */
  uncertainty?: ForecastUncertainty | null;
  parameters?: Record<string, unknown> | string | null;
  predictions: ForecastPoint[];
  forecast_available?: boolean;
  forecast_reason?: string | null;
}

// Các chỉ số đánh giá và tham số của một mô hình.
export interface ModelMetrics {
  model_name: string;
  mae?: number | null;
  rmse?: number | null;
  mape?: number | null;
  directional_accuracy?: number | null;
  parameters?: Record<string, unknown> | string | null;
}

/**
 * One forecast that has been verified against the real close.
 *
 * This is a DIFFERENT measurement from `ModelMetrics`. Those describe the
 * model's accuracy on a historical hold-out split - a backtest. These
 * describe what happened to the forecasts this system actually published:
 * the predicted close was written down before the session, and the actual
 * close was read from the lakehouse after it.
 */
// Dự báo đã công bố và đối chiếu với giá đóng cửa thực tế.
export interface VerifiedForecast {
  symbol: string;
  model_name: string;
  /** The trading session the forecast was about. */
  target_session: string;
  /** The close the forecast was anchored on. */
  reference_close: number | null;
  predicted_close: number;
  /** The real close of the target session. */
  actual_close: number;
  abs_error: number | null;
  /** The relative error, as a fraction (0.01 = 1%). */
  error_pct: number | null;
  /** 1 when the direction matched, 0 when it did not. */
  direction_correct: number | null;
  source: string | null;
  scored_at?: string | null;
}

// Kiểu PublicationEvaluation mô tả dữ liệu có các trường như verified, session_count, first_session.
// TypeScript dùng mô tả này để kiểm tra cách truyền và đọc dữ liệu.
export interface PublicationEvaluation {
  verified: number;
  session_count: number;
  first_session: string | null;
  last_session: string | null;
  mae: number | null;
  baseline_mae: number | null;
  mae_skill: number | null;
  direction_hits: number;
  direction_count: number;
  direction_sessions: number;
  directional_accuracy: number | null;
  always_up_hits: number;
  always_up_directional_accuracy: number | null;
  median_error_pct: number | null;
}

// Kiểu VerifiedPublications mô tả dữ liệu có các trường như symbol, forecast_scope, gold_version.
// TypeScript dùng mô tả này để kiểm tra cách truyền và đọc dữ liệu.
export interface VerifiedPublications {
  symbol: string;
  forecast_scope: "next_session";
  gold_version: string | null;
  excluded: { timing: number; price: number; no_settled_close: number; issuer?: number; reference?: number; revised_reference?: number };
  series: Array<VerifiedForecast & {
    prediction_id: number;
    created_at: string;
    target_open_at: string;
    input_gold_version: string;
    actual_received_at: string;
    actual_cutoff_at: string;
    actual_source: string;
    baseline_abs_error: number;
    model_version: string | null;
    horizon: number | null;
  }>;
  summary: PublicationEvaluation;
  per_model: Array<PublicationEvaluation & { model_name: string }>;
}

/** The aggregate over the verified forecasts. */
// Thống kê tổng hợp sai số và độ chính xác hướng dự báo.
export interface AccuracySummary {
  /** How many forecasts have been verified. */
  verified: number;
  /** Mean absolute error, in the symbol's own price unit. */
  mae: number | null;
  /** Mean relative error, as a fraction. */
  mean_error_pct: number | null;
  /**
   * The MEDIAN of the absolute relative error.
   *
   * This is the number that describes a TYPICAL verified forecast. The
   * mean is dragged around by a few rows whose forecast is off by orders
   * of magnitude - a price-level model fitted across a reverse-split
   * scale break once produced a forecast of 242,751 against a reference
   * of 0,072 - so both are reported and neither is hidden.
   */
  median_error_pct?: number | null;
  /**
   * The Weighted Absolute Percentage Error, as a percentage.
   *
   * `sum(|error|) / sum(reference) * 100`. It normalises by the total
   * reference value instead of the row count, so a symbol quoted at 0,07
   * cannot weigh as much as one quoted at 100.
   */
  wape?: number | null;
  /**
   * How many verified rows were LEFT OUT of the clean figures because
   * their forecast price could not exist on an exchange - a negative
   * price, or one more than 100x away from its own reference.
   *
   * They are counted, never silently dropped: a report that hides them
   * would hide the very failure it exists to surface.
   */
  excluded_impossible?: number;
  /** Share of forecasts whose direction matched, 0-1. */
  directional_accuracy: number | null;
  first_session: string | null;
  last_session: string | null;
}

// Danh sách dự báo đã kiểm chứng và các thống kê tổng hợp.
export interface AccuracyResponse {
  publication_timing?: { published_scored: number; timing_unknown: number; published_late: number; verified_before_target: number };
  series: VerifiedForecast[];
  summary: AccuracySummary;
  /**
   * The aggregate over the forecasts the system actually PUBLISHED before
   * the session opened - the strongest evidence, and reported separately
   * from the backfilled rows.
   */
  published_summary?: AccuracySummary;
  per_model?: Array<AccuracySummary & { model_name: string }>;
  reason?: string | null;
}

/**
 * One forecast the system PUBLISHED for a session, as it was written down
 * before that session opened.
 *
 * WHY THIS EXISTS ALONGSIDE `VerifiedForecast`: a `VerifiedForecast` is a
 * row that has already been scored, so it carries the outcome. A
 * `PublishedForecast` may or may not have been scored yet, but it always
 * carries the model's HISTORICAL accuracy, so a reader can weigh the
 * number before the session happens.
 */
// Dự báo đã công bố; kết quả thực tế chỉ có sau khi đối chiếu.
export interface PublishedForecast {
  input_session?: string | null;
  input_features?: string[] | null;
  input_data_end?: string | null;
  input_window?: number | null;
  model_name: string;
  target_session: string | null;
  reference_close: number | null;
  predicted_close: number;
  predicted_return: number | null;
  horizon: number | null;
  source: string | null;
  source_layer: string | null;
  model_version: string | null;
  data_version: string | null;
  created_at: string | null;
  /** Present once the session has happened and the score was written. */
  actual_close?: number | null;
  abs_error?: number | null;
  error_pct?: number | null;
  direction_correct?: number | null;
}

/**
 * A model that has been trained for a symbol, with the metrics measured
 * on its historical hold-out split.
 */
// Chỉ số đánh giá lịch sử của một mô hình đã huấn luyện.
export interface TrainedModelMetric {
  model_name: string;
  mae?: number | null;
  rmse?: number | null;
  mape?: number | null;
  directional_accuracy?: number | null;
  trained_at?: string | null;
}

// Dự báo công bố và danh sách mô hình đã huấn luyện cho một mã.
export interface PublishedForecastResponse {
  reason_code?: string;
  symbol: string;
  target_closed?: boolean | null;
  target_session: string | null;
  forecasts: PublishedForecast[];
  /**
   * Every model that has been trained for this symbol, including the ones
   * that published no forecast for this session. Reported separately so
   * "the model exists but did not publish" is never confused with "the
   * model does not exist".
   */
  trained_models: TrainedModelMetric[];
  reason?: string | null;
}
