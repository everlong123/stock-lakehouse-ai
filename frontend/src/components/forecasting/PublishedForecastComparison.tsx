// Published values and lineage only: current registry metrics belong in the lab.
import { changeClass, currencyForSymbol, formatSignedPercent, formatPrice } from "@/utils/format";
import { Details } from "@/components/common/Details";
import { useI18n } from "@/lib/i18n";
import { MODELS } from "@/utils/constants";
import type { PublishedForecast, TrainedModelMetric } from "@/types/forecasting";

// Kiểu PublishedForecastComparisonProps mô tả dữ liệu có các trường như symbol, targetSession,
// targetClosed. TypeScript dùng mô tả này để kiểm tra cách truyền và đọc dữ liệu.
interface PublishedForecastComparisonProps {
  reasonCode?: string;
  symbol: string;
  targetSession: string | null;
  targetClosed?: boolean | null;
  forecasts: PublishedForecast[];
  trainedModels: TrainedModelMetric[];
  currency?: string | null;
}

// Hiển thị kết quả so sánh các bản dự báo đã công bố theo mã.
export function PublishedForecastComparison({
  symbol, reasonCode, targetSession, targetClosed, forecasts, trainedModels, currency,
}: PublishedForecastComparisonProps) {
  const { locale } = useI18n();
  const vi = locale === "vi";
  const quoteCurrency = currency ?? currencyForSymbol(symbol);
  // Chuyển tên mô hình dùng trong dữ liệu sang nhãn hiển thị cho người đọc.
  const modelLabel = (name: string) => MODELS.find((item) => item.id === name)?.label ?? name;
  const explanations: Record<string, string> = vi ? {
    arima: "ARIMA dùng diễn biến giá và sai số dự báo trước đây để ước tính giá tiếp theo.",
    linear_regression: "Hồi quy tuyến tính kết hợp các đặc trưng theo trọng số học từ lịch sử.",
    lstm: "LSTM học quan hệ giữa các phiên trong một chuỗi dữ liệu liên tiếp.",
  } : {
    arima: "ARIMA uses past prices and forecast errors to estimate the next close.",
    linear_regression: "Linear regression combines inputs using weights learned from past sessions.",
    lstm: "LSTM learns patterns across consecutive trading sessions.",
  };
  const publishedNames = new Set(forecasts.map((row) => row.model_name));
  const silentModels = trainedModels.filter((row) => !publishedNames.has(row.model_name));
  // Định dạng mốc thời gian của dự báo để hiển thị trên giao diện.
  const dateTime = (value: string | null) => value
    ? new Intl.DateTimeFormat(vi ? "vi-VN" : "en-US", {
      timeZone: "Asia/Ho_Chi_Minh", dateStyle: "short", timeStyle: "short",
    }).format(new Date(value.endsWith("Z") || /[+-]\d{2}:\d{2}$/.test(value) ? value : `${value}Z`))
    : "—";

  const messages: Record<string, [string,string]> = {
    no_model: ["Chưa có mô hình đã huấn luyện cho mã này.", "No trained model for this symbol."],
    invalid_model: ["Chưa có phiên bản mô hình tương thích với dữ liệu. Cần kiểm tra lại mô hình.", "No compatible model version. Check model inputs."],
    missing_gold: ["Chưa có dữ liệu Gold. Kiểm tra lần cập nhật gần nhất.", "Gold data missing. Check the latest run."],
    unconfirmed_close: ["Chờ xác nhận giá đóng cửa của phiên gần nhất.", "Waiting for a confirmed closing price."],
    quality_failed: ["Dữ liệu chưa đạt kiểm tra. Xem chi tiết ở Trạng thái hệ thống.", "Quality check failed. See System status."],
    short_history: ["Chưa đủ lịch sử giá cho mô hình.", "Insufficient price history."],
    target_open: ["Phiên mục tiêu đã mở cửa. Chờ lượt dự báo tiếp theo.", "Target session already open. Wait for the next forecast."],
    stale_input: ["Thiếu phiên giao dịch gần nhất. Kiểm tra lịch cập nhật.", "Latest session missing. Check the update schedule."],
    pending: ["Chưa có bản công bố trước giờ mở cửa. Kiểm tra lại sau.", "No publication yet for the upcoming session. Check back later."],
    unknown_freshness: ["Chưa xác minh được lịch giao dịch.", "Trading calendar not verified."],
    service_unavailable: ["Dịch vụ tạm thời không khả dụng. Vui lòng thử lại.", "Service temporarily unavailable. Please retry."],
  };
  if (forecasts.length === 0) return (
    <p className="rounded border border-hairline bg-surface-2 p-4 text-small text-muted">
      {vi
        ? `Chưa có dự báo được công bố trước phiên cho ${symbol}.`
        : `No pre-session forecast is available for ${symbol}.`}
      {reasonCode && messages[reasonCode] && <span className="mt-1 block text-ink">{messages[reasonCode][vi?0:1]}</span>}
    </p>
  );

  const estimates = forecasts.map(row => row.predicted_close)
    .filter((price): price is number => typeof price === "number" && Number.isFinite(price) && price > 0);
  const low = formatPrice(Math.min(...estimates), quoteCurrency);
  const high = formatPrice(Math.max(...estimates), quoteCurrency);
  return (
    <div className="forecast-summary">
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="font-medium text-ink">
            {vi ? "Phiên giao dịch" : "Trading session"} · {targetSession ?? "—"}
          </p>
          <span className="rounded border border-hairline px-2 py-1 text-small text-muted">
            {targetClosed
              ? (vi ? "Phiên đã kết thúc · bản lưu" : "Session closed · archive")
              : (vi ? "Đã ghi nhận trước phiên" : "Recorded before the session")}
          </span>
        </div>
        <p className="rounded-md bg-surface-2 px-4 py-3 text-small text-secondary">
          {!estimates.length ? (vi ? "Chưa có giá ước tính hợp lệ." : "No valid price estimate.") : (
            <>
              {vi ? "Giá đóng cửa ước tính " : "Estimated closing price "}
              <strong className="mt-1 block font-display text-display tabular-nums text-primary">{low}{low !== high && " – " + high}</strong>
              {estimates.length > 1 ? (
                <span className="mt-1 block text-small text-muted">
                  {vi ? `Đây là mức thấp nhất và cao nhất trong dự báo của ${estimates.length} mô hình. Giá đóng cửa thực tế có thể nằm ngoài khoảng này.`
                    : `Lowest and highest estimates from ${estimates.length} models. The actual close may fall outside these estimates.`}
                </span>
              ) : (
                <span className="mt-1 block text-small text-muted">
                  {vi ? "Giá thực tế có thể khác dự báo của mô hình." : "The actual close may differ from this model estimate."}
                </span>
              )}
            </>
          )}
        </p>
      </div>
      <Details defaultOpen title={vi ? "Xem từng mô hình và thời điểm công bố" : "Models and publication times"}>
        <div className="overflow-x-auto rounded border border-hairline bg-surface">
          <table className="table financial-table pinned">
            <thead><tr>
              {[vi ? "Mô hình" : "Model", vi ? "Giá tham chiếu" : "Reference close",
                vi ? "Giá dự báo" : "Forecast close", vi ? "Thay đổi dự báo" : "Forecast change",
                vi ? "Công bố lúc (UTC+7)" : "Published (UTC+7)"].map((label) => <th scope="col" key={label}>{label}</th>)}
            </tr></thead>
            <tbody>{forecasts.map((row) => (
              <tr key={row.model_name}>
                <th scope="row" className="font-medium">{modelLabel(row.model_name)}</th>
                <td className="tabular-nums">{formatPrice(row.reference_close, quoteCurrency)}</td>
                <td className="font-semibold tabular-nums">{formatPrice(row.predicted_close, quoteCurrency)}</td>
                <td className={changeClass(row.predicted_return)}>{formatSignedPercent(row.predicted_return)}</td>
                <td className="whitespace-nowrap">{dateTime(row.created_at)}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>

        {silentModels.length > 0 && <p className="text-small text-muted">
          {silentModels.map((row) => modelLabel(row.model_name)).join(", ")}
          {vi ? " đã huấn luyện nhưng chưa có dự báo đủ điều kiện cho phiên này." : " trained, with no eligible publication for this session."}
        </p>}
        <details className="text-small text-muted">
          <summary className="cursor-pointer font-medium text-primary">{vi ? "Nguồn và phiên bản lúc công bố" : "Publication sources and versions"}</summary>
          <div className="mt-2 space-y-3">{forecasts.map((row) => (
            <div key={row.model_name} className="break-all">
              <p className="font-medium text-ink">{modelLabel(row.model_name)}</p>
              <p>{vi ? "Mô hình" : "Model"}: {row.model_version ?? "—"}</p>
              <p className="break-normal">{explanations[row.model_name]}</p>
              <p>Gold · {row.data_version ?? "—"}</p>
              <p>{vi ? "Dữ liệu đến" : "Input cutoff"} · {dateTime(row.input_data_end ?? null)} UTC+7</p>
              {row.input_window && <p>{vi ? "Số phiên đầu vào" : "Input sessions"} · {row.input_window}</p>}
              <p className="break-words">{vi ? "Trường đầu vào" : "Input features"} · {row.input_features?.join(", ") ||
                (vi ? "Chưa có danh sách cho phiên bản đã công bố." : "Unavailable for this published version.")}</p>
              <p>{vi ? "Nguồn" : "Source"}: {row.source ?? "—"} / {row.source_layer ?? "gold"}</p>
            </div>
          ))}</div>
        </details>
      </Details>
    </div>
  );
}
