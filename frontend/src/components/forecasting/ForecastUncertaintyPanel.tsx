// Trình bày khoảng bất định quanh đường dự báo theo các mức backend trả về.
import { ForecastUncertainty } from "@/types/forecasting";
import { formatNumber, formatPercent } from "@/utils/format";

/**
 * The uncertainty panel - what the fan chart on the chart above says.
 *
 * WHY THIS EXISTS
 * ---------------
 * The user asked whether the flat forecast line is realistic. The
 * honest answer has two halves:
 *
 * 1. The flat line IS the honest point forecast. On a price series
 *    that behaves like a random walk, the conditional mean is flat, so
 *    a flat line is the correct output, not a broken chart.
 * 2. But a flat line alone implies a precision the model does not
 *    have. What is missing is the WIDTH of the range of outcomes.
 *
 * This panel reports that width, and - crucially - compares it with
 * the naive baseline's width. A band that is not narrower than the
 * baseline band means the model has added nothing, and the panel says
 * so rather than letting the shaded area look impressive.
 *
 * WHY THE NUMBERS COME FROM MEASURED RESIDUALS
 * ---------------------------------------------
 * Every number here is read off the model's OWN hold-out errors. No
 * price path was simulated, no distribution was assumed. The band is
 * the empirical quantile of real mistakes the model has already made.
 */
export function ForecastUncertaintyPanel({
  uncertainty,
}: {
  uncertainty: ForecastUncertainty | null | undefined;
}) {
  if (!uncertainty) return null;

  if (!uncertainty.available) {
    return (
      <div className="rounded border border-hairline bg-surface-2 p-4 text-small text-muted">
        {uncertainty.reason ?? "Chưa đủ dữ liệu hold-out để dựng dải bất định thực nghiệm."}
      </div>
    );
  }

  // Lấy các mức khoảng dự báo và thông tin so sánh liên quan.
  const levels = uncertainty.levels ?? {};
  const comparison = uncertainty.baseline_comparison;
  const probability = uncertainty.probability_above_anchor;
  const anchor = uncertainty.anchor_close;

  // The headline band: the level the chart is showing by default. The
  // chart owns the level, but the panel needs one number to describe,
  // so it uses the widest reported level - the one that says how much
  // room there really is.
  // Ưu tiên khoảng 95%, sau đó đến 80% và 50% khi thiếu dữ liệu.
  const headline = levels.p95 ?? levels.p80 ?? levels.p50;
  const bandWidth = headline ? headline.high - headline.low : null;

  const verdict = (() => {
    if (!comparison?.available) {
      return {
        tone: "text-muted",
        text:
          comparison?.reason ??
          "Chưa đủ dữ liệu để so bề rộng dải với đường cơ sở mùa.",
      };
    }
    const ratioText = comparison.ratio != null ? `${comparison.ratio.toFixed(2)}×` : "—";
    if (comparison.model_is_narrower) {
      return {
        tone: "text-up",
        text: `${comparison.verdict} Bề rộng dải của mô hình chỉ bằng ${ratioText} bề rộng dải của baseline mùa.`,
      };
    }
    if (comparison.ratio != null && comparison.ratio > 1.05) {
      return {
        tone: "text-negative",
        text: `${comparison.verdict} Bề rộng dải của mô hình bằng ${ratioText} bề rộng dải của baseline mùa.`,
      };
    }
    return {
      tone: "text-muted",
      text: `${comparison.verdict} Bề rộng dải của mô hình bằng ${ratioText} bề rộng dải của baseline mùa, nên vùng tô bóng trên biểu đồ là độ rộng ngang với việc "giá mai bằng giá hôm nay".`,
    };
  })();

  return (
    <div className="rounded border border-hairline bg-surface-2 p-4">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="font-display text-body font-semibold text-ink">
          Dải bất định thực nghiệm (fan chart)
        </h3>
        {uncertainty.residual_samples ? (
          <span className="text-small text-muted">
            {uncertainty.residual_samples} sai số đo được trên tập hold-out
          </span>
        ) : null}
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <div className="label">Giá mốc (đóng cửa cuối)</div>
          <div className="font-mono text-body font-semibold tabular-nums text-ink">
            {formatNumber(anchor)}
          </div>
        </div>
        <div>
          <div className="label">Xác suất đóng cửa CAO hơn giá mốc</div>
          <div className="font-mono text-body font-semibold tabular-nums text-ink">
            {probability === null || probability === undefined ? "—" : formatPercent(probability)}
          </div>
        </div>
        <div>
          <div className="label">Bề rộng dải 95%</div>
          <div className="font-mono text-body font-semibold tabular-nums text-ink">
            {bandWidth === null ? "—" : formatNumber(bandWidth)}
          </div>
        </div>
        <div>
          <div className="label">Bề rộng dải so với baseline mùa</div>
          <div className="font-mono text-body font-semibold tabular-nums text-ink">
            {comparison?.available && comparison.ratio != null
              ? `${comparison.ratio.toFixed(2)}×`
              : "—"}
          </div>
        </div>
      </div>

      {/* The three bands, spelled out. The reader can see the fan open up
          without having to hover the chart. */}
      {["p50", "p80", "p95"].some((key) => levels[key]) ? (
        <div className="mt-4 overflow-x-auto">
          <table className="table">
            <thead>
              <tr>
                <th>Mức tin cậy</th>
                <th>Cạnh dưới</th>
                <th>Cạnh trên</th>
                <th>Độ rộng</th>
              </tr>
            </thead>
            <tbody>
              {["p50", "p80", "p95"].map((key) => {
                const level = levels[key];
                if (!level) return null;
                return (
                  <tr key={key}>
                    <td>{key.replace("p", "")}%</td>
                    <td className="font-mono tabular-nums">{formatNumber(level.low)}</td>
                    <td className="font-mono tabular-nums">{formatNumber(level.high)}</td>
                    <td className="font-mono tabular-nums">
                      {formatNumber(level.high - level.low)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : null}

      <p className={`mt-3 text-small ${verdict.tone}`}>{verdict.text}</p>

      {/* The bias warning. A model with a large systematic error does not
          get to hide behind a wide, symmetric-looking band. */}
      {uncertainty.contains_point_estimate === false ? (
        <p className="mt-2 border-l-2 border-negative pl-3 text-small text-negative">
          Lưu ý: mô hình có sai số có hệ thống (thiên lệch trung vị{" "}
          {formatNumber(uncertainty.bias)} so với giá dự báo), nên dải bất định không
          bao trọn điểm dự báo của chính nó. Dải vẫn là sai số thực nghiệm, nhưng
          cần đọc cùng độ lệch này thay vì coi dải là trung tâm quanh giá dự báo.
        </p>
      ) : null}

      <p className="mt-2 text-small text-muted">
        {uncertainty.interpretation ??
          "Dải bất định dựng từ sai số thực nghiệm của chính mô hình trên tập hold-out, không phải đường giá mô phỏng."}
        {uncertainty.volatility_scaled && uncertainty.spread_scale != null
          ? ` Bề rộng đã được nhân với hệ số ${uncertainty.spread_scale} theo quy tắc căn bậc hai của thời gian, vì tầng hold-out chưa đủ quan sát cho tầm nhìn xa hơn 1 phiên.`
          : ""}
      </p>
    </div>
  );
}
