import { t, Locale } from "@/lib/i18n";

// return chuyển giá trị của biểu thức fallback về chỗ gọi strategyName.
export function strategyName(id: string, fallback: string, locale: Locale): string {
  if (id === "ma_crossover") return t("backtest.term_ma", locale);
  if (id === "rsi_strategy") return t("backtest.term_rsi", locale);
  return fallback;
}

/**
 * Look up a server-provided label in the reader's language.
 *
 * WHY THE SERVER SENDS A KEY ALONGSIDE THE TEXT
 * ----------------------------------------------
 * The backtest catalog (backend/app/backtesting/strategy_catalog.py) and
 * the verdict builder (backend/app/backtesting/engine.py) write their
 * labels in Vietnamese, because that is the language of the project. The
 * page, however, can be read in either Vietnamese or English.
 *
 * The server therefore sends a stable, language-neutral key next to the
 * text ("short_window", "total_return", "ma_crossover"), and the page
 * turns that key into the reader's wording.
 *
 * WHY THE FALLBACK MATTERS
 * ------------------------
 * A missing translation must degrade to a READABLE sentence, not to an
 * empty label or a raw key. So:
 *
 *   - `t()` returns the key itself when there is no translation, and
 *     that is how we detect "the page does not know this one yet";
 *   - in that case the server's own text is used instead;
 *   - a third strategy, or a new metric added to the verdict, therefore
 *     shows up immediately in the server's wording rather than breaking.
 */

/** The strategy's one-sentence description, in the reader's language. */
// Tạo khóa dịch từ mã chiến lược; dùng nội dung máy chủ khi chưa có bản dịch.
export function strategySummary(
  strategyId: string,
  serverSummary: string,
  locale: Locale,
): string {
  const key = `backtest.strategy_${strategyId}_summary`;
  const translated = t(key, locale);
  if (translated === key) return serverSummary;
  return translated;
}

/** A strategy parameter's label, in the reader's language. */
// Tra cứu nhãn tham số theo khóa và ngôn ngữ đang chọn.
export function parameterLabel(
  parameterKey: string,
  serverLabel: string,
  locale: Locale,
): string {
  const key = `backtest.param_${parameterKey}`;
  const translated = t(key, locale);
  if (translated === key) return serverLabel;
  return translated;
}

/** A strategy parameter's one-line help text, in the reader's language. */
// Tra cứu hướng dẫn tham số, giữ nội dung máy chủ làm phương án dự phòng.
// Tìm hướng dẫn nhập tham số bằng ngôn ngữ của giao diện.
export function parameterHelp(
  parameterKey: string,
  serverHelp: string,
  locale: Locale,
): string {
  const key = `backtest.param_${parameterKey}_help`;
  const translated = t(key, locale);
  if (translated === key) return serverHelp;
  return translated;
}

/** A verdict row's name, in the reader's language. */
// Thiếu khóa hoặc bản dịch thì giữ nguyên tên chỉ số từ máy chủ.
// Chuyển mã định danh chỉ số thành nhãn dễ đọc ở bảng kết quả.
export function metricLabel(
  metricKey: string | undefined,
  serverLabel: string,
  locale: Locale,
): string {
  if (!metricKey) return serverLabel;
  const key = `backtest.metric_${metricKey}`;
  const translated = t(key, locale);
  if (translated === key) return serverLabel;
  return translated;
}
