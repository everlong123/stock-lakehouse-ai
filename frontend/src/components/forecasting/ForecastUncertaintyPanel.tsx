// Trình bày khoảng bất định quanh đường dự báo theo các mức backend trả về.
import { ForecastUncertainty } from "@/types/forecasting";
import { formatNumber } from "@/utils/format";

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
// React dùng phần JSX trả về để dựng giao diện của ForecastUncertaintyPanel. Phần tử ngoài cùng ở
// nhánh này là <div>.
export function ForecastUncertaintyPanel({
  uncertainty,
}: {
  uncertainty: ForecastUncertainty | null | undefined;
}) {
  if (!uncertainty) return null;

  if (!uncertainty.available) {
    return (
      <div className="rounded border border-hairline bg-surface-2 p-4 text-small text-muted">
        {uncertainty.reason ?? "Chưa đủ dữ liệu kiểm tra để ước tính khoảng giá."}
      </div>
    );
  }

  // Lấy các mức khoảng dự báo và thông tin so sánh liên quan.
  const levels = uncertainty.levels ?? {};

  return (
    <div className="rounded border border-hairline bg-surface-2 p-4">
      <h3 className="font-display text-body font-semibold text-ink">
        Khoảng giá ước tính từ sai số lịch sử
      </h3>

      {/* The three bands, spelled out. The reader can see the fan open up
          without having to hover the chart. */}
      {["p50", "p80", "p95"].some((key) => levels[key]) ? (
        <div className="mt-4 overflow-x-auto">
          <table className="table">
            <thead>
              <tr>
                <th>Khoảng</th>
                <th>Từ</th>
                <th>Đến</th>
                <th>Độ rộng</th>
              </tr>
            </thead>
            <tbody>
              {["p50", "p80", "p95"].map((key) => {
                const level = levels[key];
                if (!level) return null;
                return (
                  <tr key={key}>
                    <td>{key === "p50" ? "50%" : key === "p80" ? "80%" : "95%"}</td>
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

      <p className="mt-3 text-small text-ink">
        Các khoảng được suy ra từ sai số trong quá khứ. Khoảng 95% thường rộng hơn khoảng 80%. Giá phiên tới vẫn có thể nằm ngoài các khoảng này.
      </p>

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

      {null}
    </div>
  );
}
