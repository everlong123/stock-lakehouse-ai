import { useQuery } from "@tanstack/react-query";
import { fetchVerifiedPublications } from "@/api/forecasting";
import { errorMessage } from "@/api/client";
import { VerifiedForecastChart } from "@/components/charts/VerifiedForecastChart";
import { ErrorState } from "@/components/common/ErrorState";
import { MetricCard } from "@/components/dashboard/MetricCard";
import { formatNumber, formatPercent, formatPrice } from "@/utils/format";

const vietnamTime = new Intl.DateTimeFormat("vi-VN", {
  timeZone: "Asia/Ho_Chi_Minh",
  dateStyle: "short",
  timeStyle: "medium",
});

interface ForecastVerificationProps {
  symbol: string;
  currency?: string | null;
  compact?: boolean;
}

export function ForecastVerification({ symbol, currency, compact }: ForecastVerificationProps) {
  const query = useQuery({
    queryKey: ["verified-publications", symbol],
    queryFn: () => fetchVerifiedPublications(symbol),
    retry: 1,
    staleTime: 60_000,
  });

  if (query.isError) {
    return <ErrorState message={errorMessage(query.error, "Không đọc được dữ liệu đối chiếu.")} onRetry={() => query.refetch()} />;
  }
  if (!query.data) {
    return <p className="text-small text-muted">Đang đối chiếu dự báo của {symbol}…</p>;
  }

  const { summary, series, excluded, gold_version } = query.data;
  const direction = (
    <MetricCard
      label={`Đúng hướng sau công bố · ${symbol}`}
      value={formatPercent(summary.directional_accuracy)}
      hint={`${summary.direction_hits}/${summary.direction_count} dự báo đúng hướng · loại phiên có giá đóng cửa bằng giá tham chiếu`}
    />
  );
  if (compact) return direction;

  return (
    <section className="space-y-4">
      <div className="metric-grid grid-cols-1 sm:grid-cols-3">
        {direction}
        <MetricCard label="Đã đối chiếu" value={formatNumber(summary.verified)}
          hint="Mỗi mô hình được tính một lần cho mỗi phiên mục tiêu" />
        <MetricCard label="Sai số tương đối trung vị" value={formatPercent(summary.median_error_pct)}
          hint="Trị tuyệt đối của chênh lệch dự báo và thực tế, chia cho giá tham chiếu" />
      </div>
      <p className="text-small text-muted">
        Chỉ tính dự báo đã lưu trước giờ mở phiên và có giá Gold nhận sau giờ chốt của thị trường.
        {" "}Loại {excluded.timing} dự báo thiếu bằng chứng công bố trước phiên, {excluded.price} có giá đầu vào không hợp lệ
        và {excluded.no_settled_close} chưa có giá Gold đủ điều kiện.
        {Boolean(excluded.reference) && ` Có ${excluded.reference} dự báo chưa xác nhận được giá tham chiếu từ phiên bản Gold lúc công bố.`}
        {Boolean(excluded.issuer) && ` Có ${excluded.issuer} dự báo dùng dữ liệu của mã trùng tên ở sàn khác.`}
      </p>
      {series.length > 0 && (
        <details className="rounded border border-hairline bg-surface p-3">
          <summary className="cursor-pointer text-small font-medium text-ink">Xem kết quả theo mô hình và phiên</summary>
          <p className="my-3 break-all text-small text-muted">Phiên bản Gold đối chiếu · {gold_version}</p>
          {series.length < summary.verified && (
            <p className="mb-3 text-small text-muted">
              Đang hiển thị {series.length} trong {summary.verified} lượt. Chỉ số tổng hợp dùng toàn bộ lượt đủ điều kiện.
            </p>
          )}
          {[...new Set(series.map((row) => row.model_name))].map((model) => (
            <div key={model}>
              <h3 className="text-small font-medium">{model}</h3>
              <VerifiedForecastChart data={series.filter((row) => row.model_name === model)} currency={currency} />
            </div>
          ))}
          <div className="overflow-x-auto">
            <table className="table">
              <thead><tr>
                {["Phiên", "Mô hình", "Tham chiếu", "Dự báo", "Gold", "Hướng", "Truy vết"].map((column) => <th key={column}>{column}</th>)}
              </tr></thead>
              <tbody>{[...series].reverse().map((row) => (
                <tr key={row.prediction_id}>
                  <td>{row.target_session}</td><td>{row.model_name}</td>
                  <td>{formatPrice(row.reference_close, currency)}</td><td>{formatPrice(row.predicted_close, currency)}</td>
                  <td>{formatPrice(row.actual_close, currency)}</td>
                  <td>{row.direction_correct === null ? "—" : row.direction_correct ? "Đúng" : "Sai"}</td>
                  <td>
                    <details>
                      <summary className="cursor-pointer">#{row.prediction_id}</summary>
                      <div className="mt-2 w-56 whitespace-normal text-small">
                        <p>Công bố lúc {vietnamTime.format(new Date(row.created_at))} (UTC+7)</p>
                        <p>Mở phiên lúc {vietnamTime.format(new Date(row.target_open_at))} (UTC+7)</p>
                        <p className="break-all">Gold đầu vào · {row.input_gold_version}</p>
                      </div>
                    </details>
                  </td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        </details>
      )}
    </section>
  );
}
