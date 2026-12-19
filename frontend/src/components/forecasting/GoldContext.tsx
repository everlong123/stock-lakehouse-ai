import { useQuery } from "@tanstack/react-query";
import { api } from "@/api/client";
import { useI18n } from "@/lib/i18n";
import { matchesPrice, type PriceBasis } from "@/lib/priceBasis";

// Kiểu Observation mô tả dữ liệu có các trường như session, market, sector. TypeScript dùng mô tả này
// để kiểm tra cách truyền và đọc dữ liệu.
type Observation = {close?: number | null; gold_version?: string | null; session: string; market: string; sector: string | null; market_count: number;
  market_return: number | null; sector_return: number | null; relative_return: number | null;
  advance_share: number | null; chaikin_money_flow_20: number | null};

// Đọc và hiển thị chỉ số của mã trong bảng Gold tổng hợp theo phiên.
export function GoldContext({symbol, quote}: {symbol: string; quote?: PriceBasis}) {
  const vi = useI18n().locale === "vi";
  // useQuery quản lý việc tải dữ liệu. queryKey nhận diện kết quả trong bộ nhớ đệm, queryFn là hàm
  // được gọi để lấy dữ liệu.
  const query = useQuery({queryKey:["gold-context", symbol], queryFn: async () =>
    (await api.get<{rows: Observation[]}>("/global-forecasts/context", {params:{symbol}})).data});
  const row = query.data?.rows[0];
  const mismatch = row && quote && !matchesPrice(quote, { latest_session: row.session.slice(0, 10), close: row.close, data_version: row.gold_version });
  // return chuyển giá trị của biểu thức v == null ? "—" : (v*100).toFixed(2)+"%" về chỗ gọi percent.
  const percent = (v: number | null) => v == null ? "—" : (v*100).toFixed(2)+"%";
  return <section className="rounded border border-hairline p-4"><h2 className="section-title">
    {vi ? "Mã này so với thị trường" : "Relative strength and market breadth"}</h2>
    {mismatch ? <p role="status" className="mt-2 text-small text-warning">{vi
      ? `Dữ liệu thị trường ngày ${row.session.slice(0, 10)} không khớp với giá biểu đồ ngày ${quote.latest_session ?? "—"}. Đã ẩn so sánh.`
      : `Market data for ${row.session.slice(0, 10)} does not match the chart for ${quote.latest_session ?? "—"}. Comparison hidden.`}</p>
      : row ? <><p>{symbol} · {row.market} · {row.session.slice(0,10)} · {row.market_count} {vi ? "mã" : "instruments"}</p>
      <dl className="mt-3 grid gap-3 sm:grid-cols-3">{[
        [vi ? "Thay đổi trung bình của thị trường" : "Market return", percent(row.market_return)],
        [vi ? "Tỷ lệ mã tăng" : "Advancing share", percent(row.advance_share)],
        [vi ? "Chênh lệch với thị trường" : "Excess market return", row.market_count > 1 && row.relative_return != null ? (row.relative_return * 100).toFixed(2) + (vi ? " điểm phần trăm" : " pp") : "—"],
        [vi ? "Ngành" : "Sector", row.sector ?? "—"],
        [vi ? "Thay đổi trung bình của ngành" : "Sector return", percent(row.sector_return)],
        ["Chaikin Money Flow (20)", row.chaikin_money_flow_20?.toFixed(3) ?? "—"]
      ].map(([k,v]) => <div key={k}><dt className="text-muted">{k}</dt><dd>{v}</dd></div>)}</dl></> :
      <p>{query.isPending ? "…" : query.isError ? (vi ? "Không tải được dữ liệu thị trường." : "Gold unavailable.") :
        (vi ? "Chưa có giá đóng cửa đã xác nhận cho phiên này." : "No confirmed bar for this session.")}</p>}
  </section>;
}

// Đọc tình trạng lần chạy xử lý dự báo chung để hiển thị trên giao diện.
export function GlobalBatchStatus() {
  const vi = useI18n().locale === "vi";
  const query = useQuery({queryKey:["global-batch-status"], refetchInterval:60000, queryFn: async () =>
    (await api.get<{symbols:number; eligible:number; median_seconds:number|null; snapshot:string|null}>("/global-forecasts/status")).data});
  const r = query.data;
  return <section className="rounded border border-hairline p-4"><h2 className="section-title">Global LSTM</h2>
    {r ? <><p>{r.eligible} / {r.symbols} {vi ? "mã đủ điều kiện" : "eligible instruments"} · {r.snapshot}</p>
      <p>{vi ? "Thời gian trung vị từ khi nhận giá đến khi công bố" : "Median bar receipt to publication"} · {r.median_seconds == null ?
        "—" : Math.round(r.median_seconds/60)+" min"}</p></> : <p>{query.isError ? (vi ? "Không tải được trạng thái." : "Batch status unavailable.") : "…"}</p>}</section>;
}
