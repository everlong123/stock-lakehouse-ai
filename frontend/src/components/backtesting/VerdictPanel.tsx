import { ArrowDown, ArrowUp, Minus } from "lucide-react";
import { BacktestVerdict, WalkForwardVerdict } from "@/types/backtesting";
import { Details } from "@/components/common/Details";
import { formatNumber, formatPercent } from "@/utils/format";
import { useI18n, t, Locale } from "@/lib/i18n";
import { metricLabel } from "@/utils/backtestLabels";

/**
 * The paired comparison: the strategy against buy-and-hold.
 *
 * WHY THE PAGE DOES NOT SHOW TWO BLOCKS OF METRICS
 * ------------------------------------------------
 * The old page showed the strategy's eight metrics, then a SEPARATE
 * block of four baseline metrics. The reader had to subtract them by
 * hand to find the one thing they came for: did the timing add anything
 * over simply holding the stock?
 *
 * This component shows that one thing FIRST, as a sentence, and then
 * gives the reader the rows that produced it - each row carrying both
 * sides and the difference, so the arithmetic is visible but not
 * required.
 *
 * WHY THE DRAWDOWN ROW IS IN THE SAME TABLE
 * ------------------------------------------
 * The drawdown is the honest counterweight to the return. A strategy
 * that returns less but risks less is a DIFFERENT claim from one that
 * simply performs worse, and hiding the drawdown would make the
 * comparison one-sided.
 */
// React dùng phần JSX trả về để dựng giao diện của VerdictPanel. Phần tử ngoài cùng ở nhánh này là
// <section>.
export function VerdictPanel({
  verdict,
  currency,
  className = "",
}: {
  verdict: BacktestVerdict | WalkForwardVerdict | null | undefined;
  currency?: string;
  className?: string;
}) {
  if (!verdict) return null;

  const { locale } = useI18n();
  // Nhận diện kết quả walk-forward qua trường số cửa sổ so sánh.
  const isWalkForward = "windows_compared" in verdict;
  const headline = buildVerdictHeadline(verdict, locale);

  /*
    THE TEXT AROUND THE NUMBERS IS TRANSLATED
    ------------------------------------------
    The table headers and the two explanatory sentences used to be
    Vietnamese literals. That is the mirror image of the trade-history
    bug: the page could switch to English, and this block stayed in
    Vietnamese while everything around it switched.

    The headline itself is rebuilt from the server's `headline_key` and
    `headline_params`; the server's Vietnamese sentence is the fallback.
    The row labels are looked up by their machine key for the same reason.
  */
  return (
    <section className={`rounded-lg border border-hairline bg-surface p-4 ${className}`}>
      <div className="label mb-2">
        {t(isWalkForward ? "backtest.verdict_label_wf" : "backtest.verdict_label_bt", locale)}
      </div>
      <p className="max-w-4xl text-body text-ink">{headline}</p>

      {verdict.rows.length ? (
        <Details title={locale === "vi" ? "So sánh từng chỉ số với mua rồi giữ" : "Compare metrics against buy and hold"}>
        <div className="mt-4 overflow-x-auto rounded border border-hairline">
          <table className="table">
            <thead>
              <tr>
                <th>{t("backtest.col_metric", locale)}</th>
                <th className="text-right">{t("backtest.col_strategy", locale)}</th>
                <th className="text-right">{t("backtest.col_benchmark", locale)}</th>
                <th className="text-right">{t("backtest.col_difference", locale)}</th>
                <th className="text-right">{t("backtest.col_assessment", locale)}</th>
              </tr>
            </thead>
            <tbody>
              {verdict.rows.map((row) => (
                <tr key={row.label}>
                  {/*
                    THE ROW LABEL IS LOOKED UP BY ITS MACHINE KEY.
                    ---------------------------------------------
                    The server sends a Vietnamese `label` ("Tổng lợi nhuận")
                    because it is the source of truth for WHICH metrics are
                    compared. It also sends `metric_key` ("total_return"),
                    which is language-neutral, so the page can show the row
                    in the reader's language. The server label stays as the
                    fallback for a key the page does not know.
                  */}
                  <td className="text-ink">
                    {metricLabel(row.metric_key, row.label, locale)}
                  </td>
                  <td className="text-right font-mono tabular-nums">
                    {formatVerdictValue(row.label, row.strategy, currency, false, row.metric_key)}
                  </td>
                  <td className="text-right font-mono tabular-nums text-muted">
                    {formatVerdictValue(row.label, row.benchmark, currency, false, row.metric_key)}
                  </td>
                  <td
                    className={`text-right font-mono tabular-nums ${
                      row.better ? "text-up" : "text-negative"
                    }`}
                  >
                    {formatVerdictValue(row.label, row.difference, currency, true, row.metric_key)}
                  </td>
                  <td className="text-right">
                    <span
                      className={`inline-flex items-center gap-1 font-mono text-label font-semibold ${
                        row.better ? "text-up" : "text-negative"
                      }`}
                    >
                      {row.better ? <ArrowUp size={12} /> : <ArrowDown size={12} />}
                      {t(row.better ? "backtest.verdict_better" : "backtest.verdict_worse", locale)}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        </Details>
      ) : null}

      {isWalkForward ? (
        <p className="mt-3 text-small text-muted">
          {t("backtest.verdict_wf_summary", locale)
            .replace("{won}", String(verdict.windows_won))
            .replace("{compared}", String(verdict.windows_compared))}
          {verdict.overfitting_ratio != null ? (
            <>
              {" "}
              {t("backtest.verdict_wf_ratio", locale).replace(
                "{ratio}",
                verdict.overfitting_ratio.toFixed(2),
              )}
            </>
          ) : null}
        </p>
      ) : (
        <p className="mt-3 text-small text-muted">
          {t("backtest.verdict_bt_summary", locale)
            .replace("{exposure}", (verdict.exposure * 100).toFixed(0))
            .replace("{trades}", String(verdict.trades))
            .replace("{sessions}", String(verdict.sessions))}
          {" "}
          {t(
            verdict.exposure < 0.5
              ? "backtest.verdict_exposure_low"
              : "backtest.verdict_exposure_high",
            locale,
          )}
        </p>
      )}
    </section>
  );
}

/**
 * Rebuild the verdict sentence in the reader's language.
 *
 * WHY THE SERVER SENDS A KEY AND THE NUMBERS, NOT A SENTENCE
 * -----------------------------------------------------------
 * The verdict builder knows WHICH claim it is making and WHAT the
 * numbers are. It does not know what language the reader speaks. So it
 * sends a `headline_key` ("backtest.headline_beats") plus the
 * `headline_params` that fill the sentence, and the page assembles the
 * sentence in the active locale.
 *
 * The server's own Vietnamese sentence is still returned as `headline`,
 * and it is used as the fallback - both when the key is unknown (an
 * older server, or a new claim the page has no translation for yet) and
 * when a parameter is missing. That way a missing translation degrades
 * to a readable sentence instead of an empty box.
 */
// Tạo câu kết luận từ khóa thông điệp và các giá trị tương ứng.
// Tạo câu tóm tắt từ kết luận đánh giá để đọc nhanh trước khi xem các số liệu.
function buildVerdictHeadline(
  verdict: BacktestVerdict | WalkForwardVerdict,
  locale: Locale,
): string {
  const key = verdict.headline_key;
  const params = verdict.headline_params;

  if (!key || !params) return verdict.headline;

  let sentence = t(key, locale);
  // `t` returns the KEY ITSELF when there is no translation for it, so a
  // key that comes back unchanged means this page does not know the
  // claim yet - fall back to the server's own sentence.
  if (sentence === key) return verdict.headline;

  const filled = { ...params };
  // The GAP IS A NUMBER PLUS A KIND, NOT A PHRASE.
  //
  // The server knows the difference is 806 percentage points, or that it
  // is under one point (a near tie). The UNIT and the near-tie wording
  // belong to the language that has to say them, so the server sends the
  // number and the kind, and the page phrases them.
  if (filled.gap_kind === "tied") {
    filled.gap = t("backtest.headline_gap_tied", locale);
  } else if (filled.gap_kind === "points") {
    filled.gap = t("backtest.headline_gap_points", locale).replace("{gap}", filled.gap ?? "");
  }
  delete filled.gap_kind;

  for (const [name, value] of Object.entries(filled)) {
    sentence = sentence.replace(`{${name}}`, value);
  }

  // A placeholder that survived the filling means the server sent a
  // claim this page does not fully understand - fall back to the server's
  // sentence rather than printing a sentence with a raw "{gap}" in it.
  if (sentence.includes("{")) return verdict.headline;

  return sentence;
}

/**
 * How a verdict number is written.
 *
 * The drawdown is a NEGATIVE fraction, so it is shown as a percentage
 * like every other return; the difference of two drawdowns is also a
 * percentage. Everything else in these rows is a return or a Sharpe
 * ratio.
 *
 * WHY THE ROW IS IDENTIFIED BY ITS KEY, NOT ITS LABEL
 * ---------------------------------------------------
 * The old code decided "is this the Sharpe row?" by searching the label
 * text for "sharpe". That worked only while the label was English
 * ("Sharpe"). With a Vietnamese label the check still passed by luck
 * ("Sharpe kiểm tra"), but the moment a row is renamed the formatter
 * silently starts writing a Sharpe ratio as a percentage.
 *
 * The machine key is stable, so the decision no longer depends on the
 * wording at all.
 */
// Chọn cách định dạng phù hợp với kiểu chỉ số đang hiển thị.
function formatVerdictValue(
  label: string,
  value: number,
  _currency?: string,
  isDifference = false,
  metricKey?: string,
): string {
  if (!Number.isFinite(value)) return "—";
  const isSharpe =
    metricKey != null
      ? metricKey.includes("sharpe")
      : label.toLowerCase().includes("sharpe");
  if (isSharpe) {
    return isDifference
      ? `${value > 0 ? "+" : ""}${value.toFixed(2)}`
      : value.toFixed(2);
  }
  return formatPercent(value);
}

/**
 * The neutral mark, used where a difference is exactly zero.
 *
 * WHY THIS EXISTS: an arrow on a zero difference would claim a
 * direction that is not there.
 */
// React dùng phần JSX trả về để dựng giao diện của FlatMark. Phần tử ngoài cùng ở nhánh này là
// <Minus>.
export function FlatMark() {
  return <Minus size={12} />;
}

/** The number of the metric row, formatted the same way as the verdict. */
// Định dạng giá trị để hiển thị trong phần kết quả mô phỏng.
export function formatVerdictNumber(value: number | null | undefined, _currency?: string): string {
  if (value == null || !Number.isFinite(value)) return "—";
  return formatNumber(value);
}
