// Kiểu ModelResult mô tả dữ liệu có các trường như session_count, mae, baseline_mae. TypeScript dùng
// mô tả này để kiểm tra cách truyền và đọc dữ liệu.
interface ModelResult {
  session_count: number;
  mae: number | null;
  baseline_mae: number | null;
}

// The API already matches each model to its own unchanged-price baseline.
// Multiple predictions on one date cannot establish repeat performance.
// Đếm riêng số mô hình đủ dữ liệu so sánh và số mô hình có sai số nhỏ hơn cách giữ nguyên giá trên
// cùng các phiên.
export function compareForecasts(results: readonly ModelResult[]) {
  let compared = 0;
  let closer = 0;
  for (const { session_count, mae, baseline_mae } of results) {
    if (!Number.isInteger(session_count) || session_count < 2 ||
        mae == null || !Number.isFinite(mae) || mae < 0 ||
        baseline_mae == null || !Number.isFinite(baseline_mae) || baseline_mae < 0) continue;
    compared++;
    if (mae < baseline_mae) closer++;
  }
  return { compared, closer };
}
