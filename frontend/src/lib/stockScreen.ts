import { currencyForSymbol } from "../utils/format.ts";

// Kiểu Observation mô tả dữ liệu có các trường như symbol, session, market. TypeScript dùng mô tả này
// để kiểm tra cách truyền và đọc dữ liệu.
export type Observation = {
  symbol: string;
  session: string;
  gold_version?: string | null;
  market: string;
  sector: string | null;
  close?: number | null;
  relative_volume: number | null;
  return_1: number | null;
  market_count: number;
  relative_return: number | null;
};

export const initialScreen = {
  search: "", market: "", sector: "", volume: "", movement: "", availability: "", sort: "available", watched: false,
};

/** Only expand a complete, single-session response. Never persist placeholder rows. */
// Đối chiếu mã có giá của một phiên với danh mục được theo dõi. Khi nhận đủ các hàng của phiên, tạo
// thêm hàng trống cho mã còn thiếu.
export function sessionRows(rows: Observation[], symbols: string[] | undefined, session?: string, count?: number) {
  // row => row.symbol là hàm nhận một hàng và lấy mã của hàng đó. map làm việc này cho mọi hàng, Set chỉ
  // giữ mỗi mã một lần.
  const observed = new Set(rows.map(row => row.symbol));
  // ?. cho phép đọc length khi symbols đã có giá trị. Nếu thiếu danh mục, số hàng chưa đủ hoặc some tìm
  // thấy dù chỉ một hàng sai phiên hay thiếu giá, trả ngay danh sách gốc.
  if (!symbols?.length || !session || count !== rows.length || observed.size !== count ||
      rows.some(row => row.session.slice(0, 10) !== session || row.close == null)) return rows;
  const universe = new Set(symbols);
  if (universe.size !== symbols.length || rows.some(row => !universe.has(row.symbol))) return rows;
  // filter giữ các mã thỏa điều kiện. Dấu ! đảo kết quả của has, nên ở đây chỉ giữ mã thuộc danh mục
  // nhưng chưa có trong bảng giá.
  const missing = symbols.filter(symbol => !observed.has(symbol));
  // map biến mỗi mã thiếu thành một hàng để hiển thị. close: null ghi nhận chưa có giá, còn close: 0 sẽ
  // mang nghĩa một giá trị số.
  const pending = missing.map(symbol => ({
    symbol, session, close: null, sector: null, relative_volume: null,
    market: symbol.endsWith("-USD") ? "CRYPTO" : symbol.includes(".") ? symbol.slice(symbol.lastIndexOf(".") + 1)
      : currencyForSymbol(symbol) === "VND" ? "VN" : "US",
    return_1: null, market_count: 0, relative_return: null,
  }));
  // Dấu ... trải từng phần tử của hai mảng vào một mảng mới. Các hàng có giá tiếp tục nằm ở đầu danh
  // sách.
  return [...rows, ...pending];
}

// Kiểm tra từng hàng theo các bộ lọc đang bật, sau đó sắp xếp danh sách đã lọc để đưa lên bảng.
export function filterObservations(rows: Observation[], filters: typeof initialScreen, watchlist: string[]) {
  const query = filters.search.trim().toUpperCase();
  const result = rows.filter(row => {
    if (filters.watched && !watchlist.includes(row.symbol)) return false;
    if (filters.availability === "confirmed" && row.close == null) return false;
    if (filters.availability === "pending" && row.close != null) return false;
    if (!row.symbol.includes(query)) return false;
    if (filters.market && filters.market !== row.market) return false;
    if (filters.sector && filters.sector !== row.sector) return false;
    if (filters.volume && (row.relative_volume == null || row.relative_volume < Number(filters.volume))) return false;
    switch (filters.movement) {
      case "up": return row.return_1 != null && row.return_1 > 0;
      case "down": return row.return_1 != null && row.return_1 < 0;
      case "outperform": return row.market_count > 1 && row.relative_return != null && row.relative_return > 0;
      default: return true;
    }
  });
  return result.sort((a,b) => {
    const field = filters.sort;
    if (field === "available" && (a.close == null) !== (b.close == null)) return a.close == null ? 1 : -1;
    if (field === "relative_volume" || field === "return_1") {
      // ?? dùng giá trị bên phải nếu số liệu trống. Dùng âm vô cực giúp xếp mã thiếu số liệu sau các mã
      // có số liệu khi sắp giảm dần.
      const delta = (b[field] ?? -Infinity) - (a[field] ?? -Infinity);
      if (delta) return delta;
    }
    return a.symbol.localeCompare(b.symbol);
  });
}
