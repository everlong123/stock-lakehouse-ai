import { test } from "node:test";
import assert from "node:assert/strict";
import { filterObservations, initialScreen, sessionRows } from "../src/lib/stockScreen.ts";
import { formatSignedPercent } from "../src/utils/format.ts";

const rows = [
  { symbol: "ABC", market: "US", sector: null, relative_volume: null, return_1: null, relative_return: null },
  { symbol: "FPT", market: "VN", sector: "Tech", relative_volume: 1.5, return_1: .02, market_count: 7, relative_return: .01 },
  { symbol: "AAP", market: "US", sector: "Tech", relative_volume: 2, return_1: -.01, market_count: 1, relative_return: .02 },
];
// Áp dụng giá trị lọc thử vào danh sách mẫu rồi trả các mã còn lại để so với kết quả mong đợi.
function pick(filters, watched = []) {
  return filterObservations(rows, { ...initialScreen, ...filters }, watched).map(r => r.symbol);
}
// Một hàng chỉ xuất hiện khi thỏa đồng thời các bộ lọc đang bật, kể cả khi khối lượng đúng bằng
// ngưỡng.
test("combines search, sector, market, volume and movement with inclusive thresholds", () => {
  assert.deepEqual(pick({search:" fp ", market:"VN", sector:"Tech", volume:"1.5", movement:"up"}), ["FPT"]);
  assert.deepEqual(pick({market:"US", volume:"1"}), ["AAP"]);
  assert.deepEqual(pick({movement:"down"}), ["AAP"]);
  assert.deepEqual(pick({movement:"outperform"}), ["FPT"]);
});
// Kiểm tra thứ tự khi thiếu số liệu và việc lọc theo các mã đã gắn sao.
test("orders missing values last without mutating the source and respects saved symbols", () => {
  assert.deepEqual(pick({sort:"relative_volume"}), ["AAP","FPT","ABC"]);
  assert.deepEqual(pick({sort:"return_1"}), ["FPT","AAP","ABC"]);
  assert.deepEqual(pick({watched:true}, ["FPT","NOT_TODAY"]), ["FPT"]);
  assert.deepEqual(pick({watched:true}), []);
  assert.equal(rows[0].symbol, "ABC");
});

const session = "2026-12-15";
const quote = { ...rows[1], session: session + "T00:00:00.000", close: 48700, return_1: 0 };
// Mã chưa có giá vẫn tìm được. Phiên có giá đứng yên phải hiển thị 0%, còn giá thiếu hiển thị dấu
// gạch.
test("missing prices remain distinct from a flat session and are searchable", () => {
  const source = [quote];
  const list = sessionRows(source, ["NSC", "PXS", "PVE", "FPT", "AAPL"], session, 1);
  // Lọc danh sách mẫu và lấy riêng tên mã để kiểm tra kết quả khi danh sách theo dõi có PXS.
  const select = filters => filterObservations(list, {...initialScreen, ...filters}, ["PXS"]).map(r => r.symbol);
  assert.equal(source.length, 1);
  assert.deepEqual(select({}), ["FPT","AAPL","NSC","PVE","PXS"]);
  assert.deepEqual(select({sort:"symbol"}), ["AAPL","FPT","NSC","PVE","PXS"]);
  assert.deepEqual(select({availability:"confirmed"}), ["FPT"]);
  assert.deepEqual(select({availability:"pending",market:"VN"}), ["NSC","PVE","PXS"]);
  assert.deepEqual(select({watched:true, search:"px"}), ["PXS"]);
  assert.deepEqual(select({availability:"pending",volume:"1"}), []);
  assert.deepEqual(select({availability:"pending",movement:"up"}), []);
  assert.equal(formatSignedPercent(list[0].return_1), "0.00%");
  for (const row of list.slice(1)) {
    assert.equal(row.close, null);
    assert.equal(row.relative_volume, null);
    assert.equal(formatSignedPercent(row.return_1), "—");
  }
});

// Khi API mới trả một phần dữ liệu hoặc danh mục lệch với phiên, giữ nguyên các hàng đã nhận.
test("only expand a complete single-session response matching the tracked list", () => {
  const source = [quote];
  const symbols = ["FPT", "NSC"];
  assert.equal(sessionRows(source, symbols, session, 2), source);
  assert.equal(sessionRows(source, symbols, "2026-12-14", 1), source);
  assert.equal(sessionRows(source, undefined, session, 1), source);
  assert.equal(sessionRows(source, ["NSC"], session, 1), source);
  assert.equal(sessionRows(source, ["NSC","NSC"], session, 1), source);
  const duplicate = [quote, quote];
  assert.equal(sessionRows(duplicate, symbols, session, 2), duplicate);
  assert.deepEqual(sessionRows(source, ["FPT"], session, 1), source);
});

// Kiểm tra thị trường của các mã chưa có giá, kể cả mã Mỹ trùng ký hiệu với mã Việt Nam.
test("missing rows use the same markets as the screener", () => {
  const list = sessionRows([], ["FRT","NET","NSC","SAP.DE","BTC-USD"], session, 0);
  assert.deepEqual(list.map(row => row.market), ["US","US","VN","DE","CRYPTO"]);
});
