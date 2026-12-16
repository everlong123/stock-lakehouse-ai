import { useI18n } from "@/lib/i18n";
// So sai số của mô hình và phương pháp tham chiếu để đánh giá mức cải thiện.
import { ForecastBaseline } from "@/types/forecasting";
import { formatNumber, formatPercent } from "@/utils/format";

/**
 * The model-vs-baseline comparison.
 *
 * WHY THIS EXISTS
 * ---------------
 * The user asked whether the forecast "looks like a straight line" is
 * normal. The honest answer needs a reference, and the reference is the
 * naive persistence baseline: "tomorrow's close equals today's close".
 *
 * A model is only interesting if it beats that. So this panel puts the
 * two numbers side by side and reports the skill score:
 *
 *     skill = 1 - MAE_model / MAE_baseline
 *
 * - skill = 0   -> the model is exactly as good as "tomorrow = today".
 * - skill > 0   -> the model adds information.
 * - skill < 0   -> the model is WORSE than doing nothing.
 *
 * The skill score is computed on the frontend because it depends on both
 * the model and the baseline, and the baseline is a property of the data
 * that every model shares.
 */
// React dùng phần JSX trả về để dựng giao diện của ForecastBaselinePanel. Phần tử ngoài cùng ở nhánh
// này là <div>.
export function ForecastBaselinePanel({
  metrics,
  baseline,
}: {
  metrics: Record<string, number | null> | undefined;
  baseline: ForecastBaseline | null | undefined;
}) {
  const vi = useI18n().locale === "vi";
  if (!baseline?.available) {
    if (!baseline) return null;
    return (
      <div className="rounded border border-hairline bg-surface-2 p-4 text-small text-muted">
        {vi ? "Chưa đủ dữ liệu để so sánh với phương pháp giữ nguyên giá." : baseline.reason ?? "Baseline unavailable."}
      </div>
    );
  }

  // Lấy sai số tuyệt đối trung bình của mô hình và đường cơ sở để so sánh.
  const modelMae = metrics?.mae ?? null;
  // Toán tử ?? dùng null khi baseline.mae có giá trị null hoặc undefined. Các giá trị như 0 vẫn được
  // giữ.
  const baselineMae = baseline.mae ?? null;
  const skill =
    modelMae != null && baselineMae != null && baselineMae > 0
      ? 1 - modelMae / baselineMae
      : null;
  const modelDir = metrics?.directional_accuracy ?? null;
  const naiveDir = baseline.directional_accuracy ?? null;

  // Chọn kết luận theo thông tin đánh giá hiện có.
  const difference = skill == null ? null : formatPercent(Math.abs(skill));
  const verdict = skill == null ? null : skill === 0
    ? (vi ? "Hai phương pháp có cùng MAE." : "Both methods have the same MAE.")
    : vi
      ? `Trên cùng tập kiểm tra, MAE của mô hình ${skill > 0 ? "thấp" : "cao"} hơn ${difference} so với phương pháp giữ nguyên giá.`
      : `On this test set, model MAE is ${difference} ${skill > 0 ? "lower" : "higher"} than the baseline.`;

  return (
    <div className="rounded border border-hairline bg-surface-2 p-4">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="font-display text-body font-semibold text-ink">
          {vi ? "Nếu giữ nguyên giá đóng cửa của phiên trước thì sao?" : "What if the next close equals the previous close?"}
        </h3>
        {baseline.sessions ? (
          <span className="text-small text-muted">{baseline.sessions} {vi ? "phiên kiểm tra" : "test sessions"}</span>
        ) : null}
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <div className="label">{vi ? "MAE · mô hình" : "Model MAE"}</div>
          <div className="font-mono text-body font-semibold tabular-nums text-ink">
            {formatNumber(modelMae)}
          </div>
        </div>
        <div>
          <div className="label">{vi ? "MAE · giữ nguyên giá" : "Baseline MAE"}</div>
          <div className="font-mono text-body font-semibold tabular-nums text-ink">
            {formatNumber(baselineMae)}
          </div>
        </div>
      </div>
      {modelDir != null || naiveDir != null ? (
        <p className="mt-3 text-small text-muted">
          {vi ? "Tỷ lệ đúng hướng của mô hình" : "Model direction accuracy"} {formatPercent(modelDir)} · {vi ? "Giữ nguyên giá" : "Baseline"} {formatPercent(naiveDir)}.
        </p>
      ) : null}

      {verdict ? (
        <p className="mt-3 text-small text-ink">{verdict}</p>
      ) : null}
    </div>
  );
}
