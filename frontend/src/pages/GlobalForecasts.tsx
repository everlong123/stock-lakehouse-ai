import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Details } from "@/components/common/Details";
import { Link } from "react-router-dom";
import { api } from "@/api/client";
import { useI18n } from "@/lib/i18n";
import { useMarket } from "@/hooks/useMarket";
import { changeClass, currencyForSymbol, formatNumber, formatPercent } from "@/utils/format";
import { Select } from "@/components/ui/select";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { MIN_FORECAST_DATES, showForecastRate } from "@/utils/forecastComparison";

// Kiểu Row mô tả dữ liệu có các trường như symbol, market, origin. TypeScript dùng mô tả này để kiểm
// tra cách truyền và đọc dữ liệu.
type Row = {
  symbol: string; market: string; origin: string; target: string; reference_close: number;
  p_up: number; return_pct: number; price: number; actual_close: number | null;
  p10?: number; p90?: number;
  target_closed?: boolean | null; published_at: string; model_version: string;
};
// Kiểu Ledger mô tả dữ liệu có các trường như rows, count, summary. TypeScript dùng mô tả này để kiểm
// tra cách truyền và đọc dữ liệu.
type Ledger = {
  rows: Row[]; count: number;
  interval?: { verified: number; target_dates: number; hits: number; coverage: number | null; mean_width_pct: number | null } | null;
  summary?: { verified: number; target_dates: number; mae_pct: number | null; baseline_mae_pct: number | null };
};

// Lấy một trang dự báo theo kỳ hạn và mã. Khi mở chế độ kiểm chứng, bảng còn hiển thị giá thực tế để
// đối chiếu.
export function GlobalForecasts({ verification = false, symbol }: { verification?: boolean; symbol?: string }) {
  const vi = useI18n().locale === "vi";
  const { setSymbol, isAvailable } = useMarket();
  // useState trả về một cặp. horizon là giá trị của lần hiển thị hiện tại, setHorizon yêu cầu React
  // cập nhật giá trị và vẽ lại giao diện.
  const [horizon, setHorizon] = useState(verification ? 1 : 5);
  const [search, setSearch] = useState("");
  const [market, setMarket] = useState("");
  const [expanded, setExpanded] = useState(false);
  const [page, setPage] = useState(0);
  const ticker = symbol || search.trim().toUpperCase() || undefined;
  // useQuery quản lý việc tải dữ liệu. queryKey nhận diện kết quả trong bộ nhớ đệm, queryFn là hàm
  // được gọi để lấy dữ liệu.
  const result = useQuery({
    queryKey: ["global-forecasts", horizon, verification, ticker, market, page],
    queryFn: async ({ signal }) => (await api.get<Ledger>("/global-forecasts", {
      signal, params: {horizon, verification, symbol: ticker, market: market || undefined, offset: page * 40, limit:40}
    })).data, staleTime: 60_000, retry: 1,
  });
  // Toán tử ?? dùng [] khi result.data?.rows có giá trị null hoặc undefined. Các giá trị như 0 vẫn
  // được giữ.
  const rows = result.data?.rows ?? [];
  // Toán tử ?? dùng 0 khi result.data?.count có giá trị null hoặc undefined. Các giá trị như 0 vẫn
  // được giữ.
  const count = result.data?.count ?? 0;
  const summary = result.data?.summary;
  const interval = result.data?.interval;
  const headers = [
    vi ? "Mã" : "Symbol",
    ...(expanded ? (vi ? ["Thị trường", "Ngày lấy giá gốc"] : ["Market", "Origin"]) : []),
    vi ? "Phiên dự báo" : "Forecast date",
    ...(expanded ? [vi ? "Giá gốc" : "Reference"] : []),
    vi ? "Giá dự báo" : "Forecast",
    verification ? (vi ? "Giá thật" : "Actual") : (vi ? "Thay đổi dự báo" : "Forecast return"),
    ...(expanded && verification ? (vi ? ["Sai số tuyệt đối", "Sai số giữ nguyên giá"] : ["Absolute error", "Baseline error"]) : []),
    ...(expanded && !verification ? [vi ? "Xác suất tăng trên 0,5%" : "P(gain > 0.5%)"] : []),
    ...(expanded ? [vi ? "Khoảng giá P10–P90" : "P10–P90 price range"] : []),
    ...(expanded ? [vi ? "Công bố (UTC)" : "Publication (UTC)"] : []),
  ];
  return <section className="space-y-4">
    {verification && <>
      <Link to="/forecast" className="text-small text-primary underline">{vi ? "Về dự báo theo mã" : "Symbol forecasts"}</Link>
      <h1 className="text-display font-semibold">{vi ? "Kiểm chứng dự báo · Global LSTM" : "Forecast verification · Global LSTM"}</h1>
    </>}
    <p className="max-w-4xl text-small text-muted">{vi
    ? "Chọn số phiên sau ngày dự báo. Anchor đối chiếu riêng từng kỳ hạn với giá thật."
    : "Choose the number of sessions after the forecast date. Each horizon is checked separately."}
      {!verification && expanded && (vi
        ? " Xác suất do mô hình ước tính cho mức tăng trên 0,5% so với giá tham chiếu, chưa được kiểm định hiệu chỉnh."
        : " The estimated probability of gaining over 0.5% from the reference close has not been calibrated.")}</p>
    <div className="panel flex flex-wrap items-end gap-4 p-4 text-small">
      <label className="grid gap-1">{vi ? "Kỳ hạn" : "Horizon"}
        <Select value={horizon} onChange={e => {setHorizon(+e.target.value); setPage(0);}}>
          {[1,5,10,20].map(h => <option key={h} value={h}>{vi ? `Sau ${h} phiên` : `After ${h} ${h === 1 ? "session" : "sessions"}`} (T+{h})</option>)}
        </Select>
      </label>
      {verification && <>
        <label className="grid gap-1">{vi ? "Thị trường" : "Market"}
          <Select value={market} onChange={e => {setMarket(e.target.value); setPage(0);}}>
            <option value="">{vi ? "Tất cả" : "All"}</option>
            {["US","VN","AX","AS","CRYPTO","DE","HK","KS","L","MC","MI","NZ","PA","SW","T","TO","TW"].map(m => <option key={m}>{m}</option>)}
          </Select>
        </label>
        <label className="grid gap-1">{vi ? "Mã chính xác" : "Exact ticker"}
          <Input type="search" value={search} onChange={e => {setSearch(e.target.value); setPage(0);}}/>
        </label>
      </>}
    </div>
    {result.isPending ? <p role="status">{vi ? "Đang tải dự báo…" : "Loading forecasts…"}</p>
      : result.isError ? <p role="alert">{vi ? "Không tải được dự báo." : "Could not load forecasts."}
          <Button variant="outline" onClick={() => void result.refetch()}>{vi ? "Thử lại" : "Retry"}</Button></p>
      : rows.length === 0 ? <p>{vi ? "Chưa có dự báo phù hợp cho kỳ hạn này." : "No matching forecasts at this horizon."}</p>
      : <>
        {verification && summary && <div className="panel space-y-2 p-4 text-small sm:p-5">
      <h2 className="section-title">{summary.verified}/{count} {vi ? "dự báo đã đối chiếu" : "verified forecasts"}</h2>
          <p className="text-muted">T+{horizon} · {summary.target_dates} {vi ? "ngày đích có giá thật" : "distinct verified target dates"}</p>
          <p>{summary.verified === 0
            ? (vi ? "Chưa có cặp dự báo và giá đóng cửa đủ điều kiện. Chưa thể so sánh với phương án giữ nguyên giá." : "No eligible forecast and close pairs yet. Baseline comparison is unavailable.")
            : (vi ? "Hai MAE dùng cùng các cặp đã đối chiếu trong sổ Global. Kết quả mô phỏng lịch sử được báo riêng." : "Both MAEs use the same matched Global forecasts. Historical replay is reported separately.")}</p>
          {summary.verified > 0 && <p className="text-muted">{!showForecastRate(summary.target_dates)
            ? (vi ? "Chưa đủ ngày đối chiếu để đánh giá độ ổn định." : "Too few target dates to assess stability.")
            : (vi ? "Sai số được tính trên cùng các dự báo đã có giá thật, kể cả ở các trang sau." : "Both methods use all matched observations across filtered pages with equal weight.")}</p>}
      {summary.verified > 0 && <Details title={vi ? "Sai số trung bình theo mức thay đổi giá" : "Mean absolute return error"}>
        <p className="text-small">{vi ? "Số ngày đã đối chiếu" : "Verified dates"} · {summary.target_dates}</p>
        <p className="text-small">Global LSTM · {formatNumber(summary.mae_pct, 3)} {vi ? "điểm phần trăm" : "percentage points"}</p>
        <p className="text-small">{vi ? "Giữ nguyên giá" : "Unchanged price"} · {formatNumber(summary.baseline_mae_pct, 3)} {vi ? "điểm phần trăm" : "percentage points"}</p>
        {showForecastRate(summary.target_dates) && summary.mae_pct != null && summary.baseline_mae_pct != null && summary.baseline_mae_pct > 0 &&
          <p>{vi ? "Cải thiện MAE so với giữ nguyên giá" : "MAE improvement vs unchanged price"} · {formatPercent(1 - summary.mae_pct / summary.baseline_mae_pct)}</p>}
      </Details>}
      {interval && interval.verified > 0 && <div className="border-t border-hairline pt-3">
        <p className="font-medium">{vi ? "Giá thật trong khoảng P10–P90" : "Closes inside P10–P90"} · {interval.hits}/{interval.verified}
          {showForecastRate(interval.target_dates) && interval.coverage != null && ` (${formatPercent(interval.coverage)})`}</p>
        <p className="text-muted">{vi
          ? `${interval.target_dates} ngày đích · Độ rộng trung bình bằng ${formatNumber(interval.mean_width_pct, 2)}% giá gốc. Mục tiêu bao phủ là 80%. Tỷ lệ thực tế được hiển thị từ ${MIN_FORECAST_DATES} ngày.`
          : `${interval.target_dates} target dates · Mean width is ${formatNumber(interval.mean_width_pct, 2)}% of the reference price. Target coverage is 80%. Rates appear after ${MIN_FORECAST_DATES} dates.`}</p>
      </div>}
    </div>}
        {expanded && <p className="text-small text-muted">{vi
          ? "P10–P90 là khoảng giá ước tính với mục tiêu bao phủ 80%. Giá thật có thể nằm ngoài khoảng. Các kỳ hạn dài có thể trùng nhiều phiên quan sát."
          : "P10–P90 targets 80% coverage. Actual closes can fall outside this range. Long horizons can have overlapping observations."}</p>}
        <label className="flex items-center gap-2 text-small text-ink">
          <input type="checkbox" checked={expanded} onChange={e => setExpanded(e.target.checked)} />
          {vi ? "Hiện thêm số liệu và phiên bản mô hình" : "Show metrics and model versions"}
        </label>
        <div className="overflow-x-auto rounded border border-hairline bg-surface">
          <table className="table financial-table pinned whitespace-nowrap tabular-nums">
            <thead><tr>{headers.map(h => <th scope="col" key={h}>{h}</th>)}</tr></thead>
            <tbody>{rows.map(r => {
              const actual = r.actual_close;
              return <tr key={r.symbol + r.origin}>
                <th scope="row">{verification && isAvailable(r.symbol)
                  ? <Link className="text-primary underline" to="/forecast" onClick={() => setSymbol(r.symbol)}>{r.symbol}</Link>
                  : r.symbol} · {currencyForSymbol(r.symbol)}</th>
                {expanded && <><td>{r.market}</td><td>{r.origin}</td></>}<td>{r.target}</td>
                {expanded && <td>{formatNumber(r.reference_close)}</td>}<td>{formatNumber(r.price)}</td>
                {verification ? <>
                  <td>{actual != null ? formatNumber(actual) : r.target_closed
                    ? (vi ? "Chờ đối chiếu" : "Pending verification")
                    : (vi ? "Chưa có giá đóng cửa" : "No settled close")}</td>
                  {expanded && <><td>{actual == null ? "—" : formatNumber(Math.abs(actual - r.price))}</td>
                  <td>{actual == null ? "—" : formatNumber(Math.abs(actual - r.reference_close))}</td></>}
                </> : <><td className={changeClass(r.return_pct)}>{r.return_pct > 0 && "+"}{formatNumber(r.return_pct)}%</td>{expanded && <td>{formatPercent(r.p_up)}</td>}</>}
                {expanded && <td>{r.p10 != null && r.p90 != null && r.p10 > 0 && r.p90 >= r.p10
                  ? `${formatNumber(r.p10)} – ${formatNumber(r.p90)}` : "—"}</td>}
                {expanded && <td><details><summary className="cursor-pointer">{r.published_at.replace("T"," ").slice(0,19)}</summary>
                  <span className="text-small text-muted">{vi ? "Phiên bản" : "Version"} · {r.model_version}</span>
                </details></td>}
              </tr>;
            })}</tbody>
          </table>
        </div>
        {count > 40 && <div className="flex items-center justify-end gap-4">
          <Button variant="outline" disabled={!page} onClick={() => setPage(page-1)}>{vi ? "Trước" : "Previous"}</Button>
          {page+1} / {Math.ceil(count/40)}
          <Button variant="outline" disabled={(page+1)*40>=count} onClick={() => setPage(page+1)}>{vi ? "Sau" : "Next"}</Button>
        </div>}
      </>}
  </section>;
}
