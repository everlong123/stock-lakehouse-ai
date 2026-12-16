import test from "node:test";
import assert from "node:assert/strict";
import { priceMovement } from "../src/utils/priceMovement.ts";

// Khi gọi point, các đối số được gán cho day, close để phần thân hàm xử lý.
const point = (day, close) => ({ timestamp: "2026-01-0" + day + "T14:30:00Z", close });

// Dùng giá đầu và cuối kỳ để đo mức tăng giảm, dù giá giữa kỳ có tăng mạnh.
test("measures the selected period using its endpoints", () => {
  assert.deepEqual(priceMovement([point(1, 100), point(2, 150), point(3, 95)]),
    { from: "2026-01-01", to: "2026-01-03", change: -0.05 });
  assert.equal(priceMovement([point(1, 5), point(2, 5)]).change, 0);
  assert.equal(priceMovement([point(1, 5), point(2, 6)]).change, 0.2);
});

// Hàm phải trả null khi thiếu giá, giá không hợp lệ hoặc thứ tự ngày bị đảo.
test("does not invent movement for missing, invalid or reversed endpoints", () => {
  for (const value of [null, undefined, NaN, Infinity, -1, 0]) {
    assert.equal(priceMovement([point(1, value), point(2, 10)]), null);
    assert.equal(priceMovement([point(1, 10), point(2, value)]), null);
  }
  for (const points of [[], [point(1, 2)], [point(2, 1), point(1, 3)], [point(1, 2), point(1, 4)]]) {
    assert.equal(priceMovement(points), null);
  }
});
