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
export function ForecastBaselinePanel({
  metrics,
  baseline,
}: {
  metrics: Record<string, number | null> | undefined;
  baseline: ForecastBaseline | null | undefined;
}) {
  if (!baseline?.available) {
    if (!baseline) return null;
    return (
      <div className="rounded border border-hairline bg-surface-2 p-4 text-small text-muted">
        {baseline.reason ?? "Không đủ dữ liệu hold-out để tính baseline mùa."}
      </div>
    );
  }

  // Lấy sai số tuyệt đối trung bình của mô hình và đường cơ sở để so sánh.
  const modelMae = metrics?.mae ?? null;
  const baselineMae = baseline.mae ?? null;
  const skill =
    modelMae != null && baselineMae != null && baselineMae > 0
      ? 1 - modelMae / baselineMae
      : null;

  // Chọn kết luận theo thông tin đánh giá hiện có.
  const verdict = (() => {
    if (skill === null) return null;
    if (skill > 0.05) {
      return {
        tone: "text-up",
        text: `Mô hình tốt hơn baseline mùa ${formatPercent(skill)}. Nó thực sự thêm thông tin so với cách đơn giản là "giá mai bằng giá hôm nay".`,
      };
    }
    if (skill < -0.05) {
      return {
        tone: "text-negative",
        text: `Mô hình TỆ hơn baseline mùa (${formatPercent(skill)}). Ở dữ liệu này, cách đơn giản là "giá mai bằng giá hôm nay" lại chính xác hơn mô hình.`,
      };
    }
    return {
      tone: "text-muted",
      text: `Mô hình gần như ngang bằng baseline mùa (${formatPercent(skill)}). Đường dự báo gần như thẳng là kết quả đúng của một chuỗi giá hành xử như ngẫu nhiên, không phải lỗi vẽ biểu đồ.`,
    };
  })();

  return (
    <div className="rounded border border-hairline bg-surface-2 p-4">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="font-display text-body font-semibold text-ink">
          So với baseline mùa (hôm nay = mai)
        </h3>
        {baseline.sessions ? (
          <span className="text-small text-muted">{baseline.sessions} phiên hold-out</span>
        ) : null}
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <div>
          <div className="label">MAE mô hình</div>
          <div className="font-mono text-body font-semibold tabular-nums text-ink">
            {formatNumber(modelMae)}
          </div>
        </div>
        <div>
          <div className="label">MAE baseline</div>
          <div className="font-mono text-body font-semibold tabular-nums text-ink">
            {formatNumber(baselineMae)}
          </div>
        </div>
        <div>
          <div className="label">Skill score (1 - MAE mô hình / MAE baseline)</div>
          <div className="font-mono text-body font-semibold tabular-nums text-ink">
            {skill === null ? "—" : formatPercent(skill)}
          </div>
        </div>
      </div>

      {verdict ? (
        <p className={`mt-3 text-small ${verdict.tone}`}>{verdict.text}</p>
      ) : null}
    </div>
  );
}
