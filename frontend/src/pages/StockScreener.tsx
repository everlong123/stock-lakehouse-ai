import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Details } from "@/components/common/Details";
import { Link } from "react-router-dom";
import { Star } from "lucide-react";
import { api } from "@/api/client";
import { fetchSymbols } from "@/api/stocks";
import { PageHeader } from "@/components/common/PageHeader";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useMarket } from "@/hooks/useMarket";
import { useI18n } from "@/lib/i18n";
import { filterObservations, initialScreen, sessionRows, type Observation } from "@/lib/stockScreen";
import { changeClass, currencyForSymbol, formatNumber, formatSignedPercent } from "@/utils/format";

// Kiểu Snapshot mô tả dữ liệu có các trường như sessions, session, snapshot_utc. TypeScript dùng mô tả
// này để kiểm tra cách truyền và đọc dữ liệu.
type Snapshot = { sessions?: string[]; session?: string; snapshot_utc?: string; count: number; rows: Observation[] };
const pageSize = 25;
const savedKey = "anchor.watchlist.v1";
// Đọc danh sách gắn sao từ trình duyệt. JSON.parse đổi chuỗi đã lưu thành dữ liệu, Array.isArray kiểm
// tra đó có phải mảng trước khi dùng filter.
function readWatchlist(): string[] {
  try {
    const value: unknown = JSON.parse(localStorage.getItem(savedKey) || "[]");
    if (Array.isArray(value)) return value.filter(item => typeof item === "string");
  } catch { /* Storage may be disabled. */ }
  return [];
}

// Ghép danh mục mã với giá của phiên đang xem, áp dụng bộ lọc rồi hiển thị từng trang kết quả.
export function StockScreener() {
  const vi = useI18n().locale === "vi";
  const { setSymbol, isAvailable, isUnpublished } = useMarket();
  // useState trả về một cặp. session là giá trị của lần hiển thị hiện tại, setSession yêu cầu React
  // cập nhật giá trị và vẽ lại giao diện.
  const [session, setSession] = useState("");
  const [filters, setFilters] = useState(initialScreen);
  const [page, setPage] = useState(0);
  const [watchlist, setWatchlist] = useState(readWatchlist);
  const [temporary, setTemporary] = useState(false);
  const [expanded, setExpanded] = useState(false);
  // useQuery quản lý việc tải dữ liệu. queryKey nhận diện kết quả trong bộ nhớ đệm, queryFn là hàm
  // được gọi để lấy dữ liệu.
  const universe = useQuery({
    queryKey: ["symbols"], queryFn: fetchSymbols, staleTime: 5 * 60 * 1000,
  });
  // Mỗi ngày có khóa bộ nhớ riêng vì queryKey chứa session. Hàm async trả về một Promise. await đợi phản
  // hồi API trước khi lấy .data.
  const query = useQuery({
    queryKey: ["gold-screen", session],
    queryFn: async ({ signal }) => (await api.get<Snapshot>("/global-forecasts/context", {
      params: { symbol: "", session: session || undefined, limit: 2000 }, signal,
    })).data, staleTime: 60_000, retry: 1,
  });
  const snapshot = query.data;
  // Toán tử ?? dùng [] khi snapshot?.rows có giá trị null hoặc undefined. Các giá trị như 0 vẫn được
  // giữ.
  const prices = snapshot?.rows ?? [];
  const date = snapshot?.session ?? prices[0]?.session.slice(0, 10);
  const rows = sessionRows(prices, universe.data?.symbols, date, snapshot?.count);
  const completeList = rows !== prices;
  const lastCheck = snapshot?.snapshot_utc && new Date(snapshot.snapshot_utc).toLocaleString(vi ? "vi-VN" : "en-GB", {
    timeZone: "Asia/Ho_Chi_Minh", hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit",
  });
  const previous = snapshot?.sessions?.find(day => date && day < date);
  const markets = [...new Set(rows.map(row => row.market).filter(Boolean))].sort();
  const sectors = [...new Set(rows.filter(row => !filters.market || row.market === filters.market)
    .map(row => row.sector).filter((sector): sector is string => !!sector))].sort();
  // Keep active criteria visible when the previous session lacks the selected group.
  if (filters.market && !markets.includes(filters.market)) markets.push(filters.market);
  if (filters.sector && !sectors.includes(filters.sector)) sectors.push(filters.sector);
  const results = filterObservations(rows, filters, watchlist);
  const pages = Math.max(1, Math.ceil(results.length / pageSize));
  const current = Math.min(page, pages - 1);
  const all = vi ? "Tất cả" : "All";
  // Trộn các lựa chọn mới vào bộ lọc hiện tại rồi đưa người xem về trang kết quả đầu tiên.
  function update(change: Partial<typeof initialScreen>) {
    // prev là bộ lọc gần nhất. ...prev chép các lựa chọn cũ, ...change ghi đè riêng trường vừa đổi.
    setFilters(prev => ({ ...prev, ...change }));
    setPage(0);
  }
  // Nếu mã đã được gắn sao thì bỏ ra, nếu chưa thì thêm vào và lưu danh sách mới trên trình duyệt.
  function toggle(symbol: string) {
    const next = watchlist.includes(symbol) ? watchlist.filter(item => item !== symbol) : [...watchlist, symbol];
    setWatchlist(next);
    try { localStorage.setItem(savedKey, JSON.stringify(next)); }
    catch { setTemporary(true); }
  }
  // Phần JSX bên dưới nối thao tác với hàm xử lý. Trong onChange={e => ...}, e.target.value là giá trị
  // người dùng vừa nhập hoặc chọn.
  return <div className="space-y-6">
      <PageHeader section={vi ? "Dữ liệu" : "Data"} title={vi ? "Lọc cổ phiếu" : "Stock filter"}
        subtitle={vi ? "Chọn ngày và tìm mã tăng hoặc giảm so với phiên trước. Bấm vào mã để xem xu hướng." : "Find symbols that rose or fell since the previous session. Select one to see its trend."} />
    {query.isPending ? <p role="status">{vi ? "Đang đọc dữ liệu giao dịch…" : "Loading Gold data…"}</p>
      : query.isError ? <div role="alert">{vi ? "Không đọc được dữ liệu giao dịch." : "Could not load Gold data."}
        <Button variant="outline" onClick={() => void query.refetch()}>{vi ? "Thử lại" : "Retry"}</Button></div>
      : <>
        <section className="panel space-y-4 p-4 sm:p-5">
          <div className="grid gap-3 text-small sm:grid-cols-2 lg:grid-cols-4">
            <label className="grid gap-1">{vi ? "Phiên giao dịch" : "Session"}
              <Select value={session} onChange={e => { setSession(e.target.value); update({market: "", sector: ""}); }}>
                <option value="">{vi ? "Gần nhất" : "Latest"} · {snapshot?.sessions?.[0] ?? date ?? "—"}</option>
                {snapshot?.sessions?.slice(1).map(day => <option key={day}>{day}</option>)}
              </Select>
            </label>
            <label className="grid gap-1">{vi ? "Mã" : "Ticker"}
              <Input type="search" value={filters.search} placeholder={vi ? "Ví dụ FPT" : "e.g. FPT"}
                onChange={e => update({ search: e.target.value })} />
            </label>
            <label className="grid gap-1">{vi ? "Thị trường" : "Market"}
              <Select value={filters.market} onChange={e => update({market: e.target.value, sector: ""})}>
                <option value="">{all}</option>{markets.map(m => <option key={m}>{m}</option>)}
              </Select>
            </label>
            <label className="grid gap-1">{vi ? "Biến động giá" : "Price movement"}
              <Select value={filters.movement} onChange={e => update({movement: e.target.value})}>
                <option value="">{all}</option><option value="up">{vi ? "Tăng" : "Up"}</option>
                <option value="down">{vi ? "Giảm" : "Down"}</option>
                <option value="outperform">{vi ? "Vượt trung bình thị trường" : "Above market mean"}</option>
              </Select>
            </label>
          </div>
          <Details defaultOpen keepMounted title={<>{vi ? "Ngành, khối lượng và sắp xếp" : "Sector, volume and sorting"}
            {(filters.sector || filters.volume || filters.sort !== initialScreen.sort) && (vi ? " · Đang áp dụng" : " · Active")}</>}>
            <div className="grid gap-3 text-small sm:grid-cols-3">
            <label className="grid min-w-0 gap-1">{vi ? "Ngành" : "Sector"}
              <Select className="min-w-0" value={filters.sector} onChange={e => update({sector: e.target.value})}>
                <option value="">{all}</option>{sectors.map(s => <option key={s}>{s}</option>)}
              </Select>
            </label>
            <label className="grid gap-1">{vi ? "Khối lượng so với 20 phiên trước" : "Volume / 20-day mean"}
              <Select value={filters.volume} onChange={e => update({volume: e.target.value})}>
                <option value="">{all}</option>{[1, 1.5, 2, 3].map(n => <option key={n} value={n}>≥ {n}×</option>)}
              </Select>
            </label>
            <label className="grid gap-1">{vi ? "Sắp xếp" : "Sort by"}
              <Select value={filters.sort} onChange={e => update({sort: e.target.value})}>
                <option value="available">{vi ? "Mã có giá trước" : "Confirmed prices first"}</option>
                <option value="symbol">{vi ? "Mã A–Z" : "Ticker A–Z"}</option>
                <option value="relative_volume">{vi ? "Khối lượng tương đối cao nhất" : "Highest relative volume"}</option>
                <option value="return_1">{vi ? "Mức tăng giảm dần" : "Highest return"}</option>
              </Select>
            </label>
            </div>
          <p className="max-w-4xl text-small text-muted">{vi
            ? "Khối lượng gấp 2 lần nghĩa là phiên này giao dịch gấp đôi mức trung bình của 20 phiên trước. Chênh lệch tính bằng điểm phần trăm so với mức thay đổi trung bình của các mã có dữ liệu cùng thị trường trong phiên. Mỗi mã có trọng số bằng nhau."
            : "Volume is relative to the previous 20 sessions. The gap is measured in percentage points versus the equal-weight mean return of observed symbols in the same market and session."}</p>
          </Details>
          <div className="flex flex-wrap items-center justify-between gap-2 text-small">
            <label className="flex items-center gap-2"><input type="checkbox" checked={filters.watched}
              onChange={e => update({watched: e.target.checked})} />
              {vi ? "Chỉ mã theo dõi" : "Watchlist only"} ({watchlist.length})
            </label>
            <Button className="self-end" variant="outline" onClick={() => { setSession(""); update(initialScreen); }}>
              {vi ? "Đặt lại bộ lọc" : "Reset filters"}
            </Button>
            <span className="text-muted">{temporary ? (vi ? "Chỉ lưu tạm trên trang này." : "Temporary list only.")
              : (vi ? "Bấm ngôi sao để lưu mã trên trình duyệt này." : "Star a symbol to save it in this browser.")}</span>
          </div>
        </section>
        <section className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="section-title" aria-live="polite">{results.length} {vi ? "mã khớp bộ lọc" : "matching symbols"}</h2>
            <label className="flex items-center gap-2 text-small">{vi ? "Trạng thái" : "Status"}
              <Select value={filters.availability} onChange={e => update({availability: e.target.value})}>
                <option value="">{all}</option>
                <option value="confirmed">{vi ? "Đã có giá" : "Confirmed"}</option>
                <option value="pending">{vi ? "Chưa có giá" : "Unconfirmed"}</option>
              </Select>
            </label>
          <label className="flex items-center gap-2 text-small"><input type="checkbox" checked={expanded} onChange={e => setExpanded(e.target.checked)} />
            {vi ? "Hiện thêm cột" : "Show extra columns"}
          </label>
          </div>
          <div className="text-small text-muted">
            {date ?? "—"} · {snapshot?.count ?? prices.length}{completeList && `/${rows.length}`} {vi ? "mã có giá đóng cửa đã xác nhận" : "symbols with confirmed closing prices"}
            {lastCheck && <span> · {vi ? "Dữ liệu lúc" : "Snapshot at"} {lastCheck} (GMT+7)</span>}
            {completeList && rows.length > prices.length && <details className="mt-1">
              <summary className="cursor-pointer text-primary">{vi ? "Vì sao còn" : "Why are"} {rows.length - prices.length} {vi ? "mã chưa có giá?" : "prices missing?"}</summary>
              <p className="mt-1">{vi
                ? "Danh sách gồm tất cả mã Anchor theo dõi. Mỗi thị trường có lịch riêng và một số mã có thể không giao dịch trong ngày. Dấu — nghĩa là chưa có số liệu xác nhận. 0% nghĩa là giá không đổi."
                : "Markets have different closing times and holidays. A dash means there is no confirmed price or change for this session. A 0% change means the price stayed the same."}</p>
            </details>}
            {universe.isError && <p role="alert">{vi ? "Chưa tải được danh sách đầy đủ. Chỉ hiện mã có giá." : "Symbol list unavailable. Showing confirmed rows only."}</p>}
          </div>
          {snapshot && snapshot.count > prices.length && <p role="status">{vi ? "Đang lọc trên một phần dữ liệu đã tải" : "Partial snapshot loaded"} · {prices.length}/{snapshot.count}</p>}
          {results.length === 0 ? <div className="flex flex-wrap items-center gap-3">
            <p role="status">{filters.availability === "pending" && (filters.movement || filters.volume || filters.sector)
              ? (vi ? "Bỏ lọc biến động, khối lượng và ngành để xem mã chưa có giá." : "Clear movement, volume and sector filters to see unconfirmed symbols.")
              : (vi ? "Không có mã phù hợp trong phiên này." : "No matches in this session.")}</p>
            {previous && <Button variant="outline" onClick={() => { setSession(previous); setPage(0); }}>
              {vi ? "Thử cùng bộ lọc ngày" : "Try these filters on"} {previous}
            </Button>}
          </div>
            : <div className="overflow-x-auto rounded border border-hairline bg-surface">
              <table className="table pinned whitespace-nowrap tabular-nums">
              <thead><tr>{(vi ? ["Mã", "Thị trường", "Ngành", "Đóng cửa", "Thay đổi", "Chênh lệch (điểm phần trăm)", "Khối lượng so với trung bình", "Trạng thái", "Dự báo"]
                : ["Ticker", "Market", "Sector", "Close", "Change", "Gap (pp)", "Relative volume", "Status", "Forecasts"])
                .map((label, index) => expanded || ![2, 5, 6].includes(index)
                  ? <th scope="col" key={label} className={index >= 3 && index <= 6 ? "text-right" : undefined}>{label}</th>
                  : null)}</tr></thead>
                <tbody>{results.slice(current * pageSize, (current + 1) * pageSize).map(row =>
                  <tr key={row.symbol}>
                    <th scope="row"><div className="flex items-center gap-2">
                      <button className="p-1 text-muted" aria-label={(vi ? "Theo dõi " : "Watch ") + row.symbol}
                        aria-pressed={watchlist.includes(row.symbol)} onClick={() => toggle(row.symbol)}>
                        <Star size={16} className={watchlist.includes(row.symbol) ? "fill-current text-primary" : ""} />
                      </button>
                      {isAvailable(row.symbol) ? <Link to="/analysis" state={{ screen: row }} className="text-primary underline" onClick={() => setSymbol(row.symbol)}>{row.symbol}</Link> : row.symbol}
                    </div></th>
                  <td>{row.market}</td>{expanded && <td>{row.sector || "—"}</td>}
                    <td className="text-right font-semibold">{row.close == null ? "—" : formatNumber(row.close) + " " + currencyForSymbol(row.symbol)}</td>
                    <td className={`text-right font-semibold ${changeClass(row.return_1)}`}>{formatSignedPercent(row.return_1)}</td>
                  {expanded && <>
                    <td className="text-right">{row.market_count > 1 && row.relative_return != null ? formatNumber(100 * row.relative_return) : "—"}</td>
                    <td className="text-right">{row.relative_volume == null ? "—" : formatNumber(row.relative_volume) + "×"}</td>
                  </>}
                    <td><span className="inline-flex items-center gap-2">
                      <span aria-hidden="true" className={`h-2 w-2 rounded-full ${!isAvailable(row.symbol) || row.close == null ? "bg-warning" : "bg-up"}`} />
                      {isUnpublished(row.symbol) ? (vi ? "Chưa công bố" : "Unpublished")
                        : row.close == null ? (vi ? "Chưa có giá" : "Unconfirmed") : (vi ? "Đã có giá" : "Confirmed")}
                    </span></td>
                    <td>{isAvailable(row.symbol) ? <Link className="text-primary underline" to="/forecast" state={{ screen: row }} onClick={() => setSymbol(row.symbol)}>{vi ? "Xem" : "View"}</Link> : "—"}</td>
                  </tr>)}</tbody>
              </table>
            </div>}
          {pages > 1 && <div className="flex items-center justify-end gap-3 text-small">
            <Button variant="outline" disabled={!current} onClick={() => setPage(current - 1)}>{vi ? "Trước" : "Previous"}</Button>
            {current + 1} / {pages}
            <Button variant="outline" disabled={current + 1 === pages} onClick={() => setPage(current + 1)}>{vi ? "Sau" : "Next"}</Button>
          </div>}
            <Link to="/verification" className="text-small font-medium text-primary underline">{vi ? "Kiểm chứng Global LSTM" : "Global LSTM results"}</Link>
        </section>
      </>}
  </div>;
}
