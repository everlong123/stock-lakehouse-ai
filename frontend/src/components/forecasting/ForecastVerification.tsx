import { useState } from "react";
import { Select } from "@/components/ui/select";
import { useQuery } from "@tanstack/react-query";
import { fetchVerifiedPublications } from "@/api/forecasting";
import { compareForecasts, MIN_FORECAST_DATES, showForecastRate } from "@/utils/forecastComparison";
import { Details } from "@/components/common/Details";
import { errorMessage } from "@/api/client";
import { VerifiedForecastChart } from "@/components/charts/VerifiedForecastChart";
import { ErrorState } from "@/components/common/ErrorState";
import { MetricCard } from "@/components/dashboard/MetricCard";
import { useI18n } from "@/lib/i18n";
import { MODELS } from "@/utils/constants";
import { formatNumber, formatPercent, formatPrice } from "@/utils/format";

const vietnamTime = new Intl.DateTimeFormat("vi-VN", {
  timeZone: "Asia/Ho_Chi_Minh", dateStyle: "short", timeStyle: "medium",
});

// Chuyển tên mô hình dùng trong dữ liệu sang nhãn hiển thị cho người đọc.
function modelLabel(name: string) {
  return MODELS.find((item) => item.id === name)?.label ?? name;
}

// Kiểu ForecastVerificationProps mô tả dữ liệu có các trường như symbol, currency, compact. TypeScript
// dùng mô tả này để kiểm tra cách truyền và đọc dữ liệu.
interface ForecastVerificationProps {
  symbol: string;
  currency?: string | null;
  compact?: boolean;
}

// Hiển thị kết quả đối chiếu dự báo đã công bố với giá thật của cùng mã.
export function ForecastVerification({ symbol, currency, compact }: ForecastVerificationProps) {
  const vi = useI18n().locale === "vi";
  const [chartModel, setChartModel] = useState("");
  // useQuery quản lý việc tải dữ liệu. queryKey nhận diện kết quả trong bộ nhớ đệm, queryFn là hàm
  // được gọi để lấy dữ liệu.
  const query = useQuery({
    queryKey: ["verified-publications", symbol],
    queryFn: () => fetchVerifiedPublications(symbol), retry: 1, staleTime: 60_000,
  });

  if (query.isError) return <ErrorState message={errorMessage(query.error, vi ? "Không đọc được dữ liệu đối chiếu." : "Could not load verification.")} onRetry={() => query.refetch()} />;
  if (!query.data) return <p className="text-small text-muted">{vi ? `Đang đối chiếu dự báo của ${symbol}…` : `Verifying ${symbol} forecasts…`}</p>;

  const { summary, series, excluded, gold_version, per_model } = query.data;
  const sessionCount = summary.session_count;
  const singleSession = sessionCount === 1;
  const directionCount = `${summary.direction_hits}/${summary.direction_count}`;
  if (compact) return <MetricCard
    label={vi ? `Đối chiếu sau công bố · ${symbol}` : `Published results · ${symbol}`}
    value={showForecastRate(summary.direction_sessions) ? formatPercent(summary.directional_accuracy) : (vi ? "Chưa đủ dữ liệu" : "Insufficient data")}
    hint={vi ? `${sessionCount} phiên · ${directionCount} lượt đúng hướng. Không phải xác suất phiên tới.` : `${sessionCount} sessions · ${directionCount} direction hits. Not next-session probability.`}
  />;

  const excludedCount = Object.values(excluded).reduce((total, count) => total + (count ?? 0), 0);
  const { closer, compared } = compareForecasts(per_model ?? []);
  const charts = [...new Set(series.map(row => row.model_name))].map(model => {
    const rows = series.filter(row => row.model_name === model);
    return { model, rows, sessions: new Set(rows.map(row => row.target_session)).size };
  }).filter(chart => chart.sessions >= 2);
  const selectedChart = charts.find(chart => chart.model === chartModel) ?? charts[0];
  return (
    <div className="space-y-5">
      {selectedChart && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <label className="flex min-w-0 flex-wrap items-center gap-2 text-small font-semibold">
              {vi ? "Mô hình" : "Model"}
              <Select value={selectedChart.model} onChange={event => setChartModel(event.target.value)}>
                {charts.map(({ model }) => <option key={model} value={model}>{modelLabel(model)}</option>)}
              </Select>
            </label>
            <span className="text-small text-muted">
              {selectedChart.sessions} {vi ? "phiên đã đối chiếu" : "verified sessions shown"}
            </span>
          </div>
          <VerifiedForecastChart data={selectedChart.rows} currency={currency} />
        </div>
      )}
      <div className="border-l-[3px] border-primary bg-primary/5 px-4 py-3">
        <h3 className="font-medium text-ink">{!compared
          ? (vi ? "Chưa đủ dữ liệu để đánh giá" : "Too little data to assess accuracy")
          : (vi ? `${closer}/${compared} mô hình có sai số trung bình thấp hơn cách lấy giá phiên trước làm dự báo.`
            : `${closer} of ${compared} models had lower mean absolute error than using the previous close.`)}</h3>
        <p className="mt-2 max-w-3xl text-small text-muted">{sessionCount === 0
          ? (vi ? "Chưa có dự báo đủ điều kiện đối chiếu với giá thật." : "No forecasts can be matched to a verified close yet.")
          : singleSession
            ? (vi ? `Chỉ có một phiên đã đối chiếu (${summary.first_session}). Cần thêm phiên để đánh giá độ ổn định.` : `Only one session (${summary.first_session}) has verified results. More sessions are needed.`)
            : (vi ? `Đã đối chiếu ${summary.verified} dự báo trên ${sessionCount} phiên. Có ${summary.direction_sessions} phiên biến động giá.` : `${summary.verified} forecasts verified across ${sessionCount} sessions. Prices moved on ${summary.direction_sessions} dates.`)}</p>
        <p className="mt-2 max-w-3xl text-small text-muted">{vi
          ? `Với mỗi mô hình, Anchor cần ít nhất ${MIN_FORECAST_DATES} phiên để so sánh sai số trung bình (MAE) với cách dùng giá phiên trước. Tỷ lệ dự báo đúng chiều tăng giảm chỉ hiện khi có đủ ${MIN_FORECAST_DATES} phiên thay đổi giá. Mỗi phiên chỉ tính một lần.`
          : `Each model needs ${MIN_FORECAST_DATES} dates for MAE skill and ${MIN_FORECAST_DATES} moving dates for direction rates. Multiple forecasts on one date count as one session. Early rates may vary widely.`}</p>
      </div>

      {(per_model?.length ?? 0) > 0 && <Details title={vi ? "Cách tính sai số và kết quả từng mô hình" : "Error calculations and model results"}>
        <p className="text-small text-muted">{vi ? "MAE là mức chênh lệch tuyệt đối trung bình giữa dự báo và giá thật. Số càng nhỏ, dự báo càng sát. Mốc so sánh là giá đóng cửa phiên trước." : "MAE is the average absolute difference between predicted and actual closes. Lower is better. The benchmark uses the previous close."}</p>
        <div className="overflow-x-auto rounded border border-hairline bg-surface">
          <table className="table financial-table">
            <caption className="px-4 py-3 text-left text-small text-muted">{vi ? "Giá trị bổ sung so với giữ nguyên giá tham chiếu" : "Added value versus the unchanged reference close"}</caption>
            <thead><tr>{[vi ? "Mô hình" : "Model", vi ? "Phiên" : "Sessions", "MAE",
              vi ? "MAE giữ nguyên giá" : "Unchanged-price MAE", vi ? "Cải thiện MAE" : "MAE improvement",
              vi ? "Đúng hướng" : "Direction hits", vi ? "Luôn dự báo tăng" : "Always-up benchmark"]
              .map((label) => <th scope="col" key={label}>{label}</th>)}</tr></thead>
            <tbody>{per_model.map((row) => <tr key={row.model_name}>
              <th scope="row" className="font-medium">
                {modelLabel(row.model_name)}
                <span className="mt-1 block whitespace-nowrap text-label font-normal text-muted">{row.first_session} – {row.last_session}</span>
              </th>
              <td className="tabular-nums">{row.session_count}</td>
              <td className="tabular-nums">{formatPrice(row.mae, currency)}</td>
              <td className="tabular-nums">{formatPrice(row.baseline_mae, currency)}</td>
              <td className="tabular-nums">{!showForecastRate(row.session_count) || row.mae_skill == null ? "—" : `${row.mae_skill > 0 ? "+" : ""}${formatPercent(row.mae_skill)}`}</td>
              <td className="whitespace-nowrap tabular-nums">{row.direction_hits}/{row.direction_count}{showForecastRate(row.direction_sessions) && ` (${formatPercent(row.directional_accuracy)})`}</td>
              <td className="whitespace-nowrap tabular-nums">{row.always_up_hits}/{row.direction_count}{showForecastRate(row.direction_sessions) && ` (${formatPercent(row.always_up_directional_accuracy)})`}</td>
            </tr>)}</tbody>
          </table>
        </div>
        <div className="max-w-3xl space-y-2 text-small text-muted">
          <p>{vi ? "Cải thiện MAE = 1 − MAE mô hình / MAE giữ nguyên giá. Dương là sai số thấp hơn; âm là kém hơn. Không tính khi MAE giữ nguyên giá bằng 0. Số liệu ít phiên chưa chứng minh lợi thế ổn định." : "MAE improvement = 1 − model MAE / unchanged-price MAE. Positive means lower error; negative means worse. Undefined when baseline MAE is zero. Few sessions do not establish a stable edge."}</p>
          <p>{vi ? "Đúng hướng bỏ qua phiên có giá thực tế bằng tham chiếu; dự báo đứng giá trong phiên tăng/giảm được tính sai. Benchmark luôn tăng dùng cùng mẫu số, không mặc định 50%. Các mô hình có thể có tập phiên khác nhau: không dùng bảng này để xếp hạng trực tiếp." : "Direction excludes unchanged actual closes; flat forecasts on moving sessions count as misses. The always-up benchmark uses the same denominator, not an assumed 50%. Models may cover different sessions: this is not a direct ranking."}</p>
        </div>
      </Details>}

      <details className="rounded border border-hairline bg-surface p-4">
        <summary className="cursor-pointer font-medium text-ink">{vi ? `Lịch sử đối chiếu (${formatNumber(summary.verified, 0)} dự báo)` : `Verified history (${formatNumber(summary.verified, 0)} forecasts)`}</summary>
        {series.length === 0 ? <p className="mt-3 text-small text-muted">{vi ? "Chưa có kết quả đủ điều kiện." : "No eligible results yet."}</p> : <>
          {series.length < summary.verified && <p className="mt-3 text-small text-muted">{vi ? `Đang hiển thị ${series.length}/${summary.verified} lượt. Thống kê dùng toàn bộ lượt đủ điều kiện, không chỉ các dòng bên dưới.` : `Showing ${series.length}/${summary.verified} rows. Statistics use all eligible rows, not just the displayed detail.`}</p>}
          <div className="mt-3 overflow-x-auto"><table className="table financial-table pinned">
            <thead><tr>{[vi ? "Phiên" : "Session", vi ? "Mô hình" : "Model", vi ? "Tham chiếu" : "Reference",
              vi ? "Dự báo" : "Forecast", vi ? "Đóng cửa" : "Actual close", vi ? "Sai số mô hình" : "Model error",
              vi ? "Sai số giữ nguyên" : "Baseline error", vi ? "Hướng" : "Direction", vi ? "Truy vết" : "Lineage"]
              .map((column) => <th scope="col" key={column}>{column}</th>)}</tr></thead>
            <tbody>{[...series].reverse().map((row) => <tr key={row.prediction_id}>
              <td>{row.target_session}</td><td>{modelLabel(row.model_name)}</td>
              <td>{formatPrice(row.reference_close, currency)}</td><td>{formatPrice(row.predicted_close, currency)}</td>
              <td>{formatPrice(row.actual_close, currency)}</td><td>{formatPrice(row.abs_error, currency)}</td>
              <td>{formatPrice(row.baseline_abs_error, currency)}</td>
              <td>{row.direction_correct == null ? (vi ? "Giá thực tế đứng" : "Actual flat") : row.direction_correct ? (vi ? "Đúng" : "Hit") : (vi ? "Sai" : "Miss")}</td>
              <td><details><summary className="cursor-pointer">#{row.prediction_id}</summary>
                <div className="mt-2 w-56 whitespace-normal break-words text-small">
                  <p>{vi ? "Công bố" : "Published"}: {vietnamTime.format(new Date(row.created_at))} (UTC+7)</p>
                  <p>{vi ? "Mở phiên" : "Session open"}: {vietnamTime.format(new Date(row.target_open_at))} (UTC+7)</p>
                  <p>{vi ? "Ngưỡng chốt" : "Settlement cutoff"}: {vietnamTime.format(new Date(row.actual_cutoff_at))} (UTC+7)</p>
                  <p>{vi ? "Nhận nến" : "Received"}: {vietnamTime.format(new Date(row.actual_received_at))} (UTC+7) · {row.actual_source}</p>
                  <p className="break-all">{vi ? "Mô hình lúc công bố" : "Published model"}: {row.model_version ?? "—"}</p>
                  <p className="break-all">Gold: {row.input_gold_version}</p>
                </div>
              </details></td>
            </tr>)}</tbody>
          </table></div>
        </>}
      </details>

      <details className="text-small text-muted">
        <summary className="cursor-pointer font-medium text-primary">{vi ? `Nguồn dữ liệu và điều kiện đối chiếu (${excludedCount} lượt chưa đủ điều kiện)` : `Data and eligibility (${excludedCount} ineligible rows)`}</summary>
        <div className="mt-2 max-w-3xl space-y-2">
          <p>{vi ? "Chỉ tính dự báo ghi trước giờ mở phiên, có giá tham chiếu xác thực từ Gold lúc công bố và giá thực tế nhận sau ngưỡng chốt. Dòng thiếu bằng chứng không đồng nghĩa dự báo sai." : "Only forecasts recorded before open, with a verified publication-time Gold reference and an actual close received after settlement, are scored. Missing evidence is not a forecast miss."}</p>
          <ul className="list-inside list-disc">
            <li>{vi ? "Thiếu bằng chứng thời điểm công bố" : "Publication timing"}: {excluded.timing}</li>
            <li>{vi ? "Giá đầu vào không hợp lệ" : "Invalid prices"}: {excluded.price}</li>
            <li>{vi ? "Chưa có giá Gold đủ điều kiện" : "No settled Gold close"}: {excluded.no_settled_close}</li>
            <li>{vi ? "Chưa xác thực giá tham chiếu" : "Unverified reference"}: {excluded.reference ?? 0}</li>
            <li>{vi ? "Giá gốc trong Gold đã thay đổi sau công bố" : "Reference revised after publication"}: {excluded.revised_reference ?? 0}</li>
            <li>{vi ? "Không khớp doanh nghiệp/sàn" : "Issuer mismatch"}: {excluded.issuer ?? 0}</li>
          </ul>
          <p>{vi ? "Mỗi dòng được đếm theo lý do đầu tiên không đạt." : "Each row is counted under its first failing condition."}</p>
          <p>{vi ? "Sai số tương đối trung vị" : "Median relative error"}: {formatPercent(summary.median_error_pct)}. {vi ? "Sai số tuyệt đối chia cho giá tham chiếu, không phải MAPE." : "Absolute error divided by reference close, not MAPE."}</p>
          <p className="break-all">Gold {vi ? "đối chiếu" : "verification"}: {gold_version ?? "—"}</p>
        </div>
      </details>
    </div>
  );
}
