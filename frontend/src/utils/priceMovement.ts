// Kiểu Point mô tả dữ liệu có các trường như timestamp, close. TypeScript dùng mô tả này để kiểm tra
// cách truyền và đọc dữ liệu.
type Point = { timestamp?: unknown; close?: unknown };

// Dùng giá ở hai đầu khoảng thời gian. Ví dụ từ 100 xuống 95 thì change bằng (95 − 100) / 100, tức
// −5%.
// Dùng giá ở hai đầu khoảng thời gian. Ví dụ từ 100 xuống 95 thì change bằng (95 − 100) / 100, tức
// −5%.
// Dùng giá ở hai đầu khoảng thời gian. Ví dụ từ 100 xuống 95 thì change bằng (95 − 100) / 100, tức
// −5%.
export function priceMovement(points: readonly Point[]) {
  const first = points[0];
  const last = points.at(-1);
  if (!first || !last || typeof first.timestamp !== "string" || typeof last.timestamp !== "string") return null;
  const from = first.timestamp.slice(0, 10);
  const to = last.timestamp.slice(0, 10);
  if (![from, to].every(day => /^\d{4}-\d{2}-\d{2}$/.test(day) && Number.isFinite(Date.parse(day))) || from >= to) return null;
  const start = first.close;
  const end = last.close;
  if (typeof start !== "number" || typeof end !== "number" || start <= 0 || end <= 0 ||
      !Number.isFinite(start) || !Number.isFinite(end)) return null;
  const change = (end - start) / start;
  return Number.isFinite(change * 100) ? { from, to, change } : null;
}
