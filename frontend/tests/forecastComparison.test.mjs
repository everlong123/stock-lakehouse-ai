import test from "node:test";
import assert from "node:assert/strict";
import { compareForecasts, showForecastRate } from "../src/utils/forecastComparison.ts";

// return chuyển giá trị của biểu thức ({ session_count, mae, baseline_mae }) về chỗ gọi result.
const result = (session_count, mae, baseline_mae) => ({ session_count, mae, baseline_mae });

// Chỉ tính một mô hình dự báo sát hơn khi sai số của nó nhỏ hơn sai số của cách giữ nguyên giá.
test("only counts a lower error as an improvement on matched sessions", () => {
  assert.deepEqual(compareForecasts([
    result(10, 1, 2), result(30, 2, 1), result(15, 0, 0), result(24, 3, 3),
  ]), { compared: 4, closer: 1 });
});

// Loại trường hợp chỉ có một phiên hoặc sai số bị trống, âm hay vô hạn.
test("excludes single-session models and unavailable or invalid scores", () => {
  assert.deepEqual(compareForecasts([
    result(1, 0, 2), result(9, 1, 4), result(15, null, 3), result(14, 2, null),
    result(16, NaN, 2), result(15, 2, Infinity), result(14, -1, 2),
  ]), { compared: 0, closer: 0 });
});

test("only displays rates for ten or more distinct eligible dates", () => {
  for (const n of [undefined, 0, 9, 10.5, NaN]) assert.equal(showForecastRate(n), false);
  assert.equal(showForecastRate(10), true);
});
