import { useIsFetching } from "@tanstack/react-query";

/**
 * Returns true if any "stocks / dashboard / indicators / forecast /
 * backtests" query for the current symbol or interval is in flight.
 * Used by Header to flash a spinner when the user changes timeframe.
 */
// Đếm truy vấn thị trường đang chạy để điều khiển chỉ báo tải dùng chung.
export function useMarketBusy(): number {
  // Đếm các truy vấn đang tải thuộc những nhóm dữ liệu thị trường.
  return useIsFetching({
    predicate: (query) => {
      // Phần tử đầu của khóa xác định nhóm truy vấn cần theo dõi.
      const key = query.queryKey as readonly unknown[];
      return (
        key[0] === "stocks" ||
        key[0] === "dashboard" ||
        key[0] === "indicators" ||
        key[0] === "forecast-compare" ||
        key[0] === "backtest-history"
      );
    },
  });
}