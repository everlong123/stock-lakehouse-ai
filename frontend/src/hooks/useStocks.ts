import { useQuery } from "@tanstack/react-query";
import { fetchStock } from "@/api/stocks";
import { useMarket } from "@/hooks/useMarket";

/**
 * The symbol's stored bars.
 *
 * WHY `start` IS PART OF THE QUERY KEY
 * ------------------------------------
 * The window is applied SERVER-SIDE: the backend reads only the
 * partitions that can hold the requested range, instead of downloading
 * the symbol's whole ten-year history and filtering it here. That is
 * roughly twelve parquet partitions for a one-year window instead of a
 * hundred and twenty-one, so the page opens in a fraction of the time.
 *
 * Because the server's answer depends on the window, the window has to
 * be part of the cache key - otherwise switching the range would show
 * the previous range's rows.
 */
// Tải chuỗi giá theo lựa chọn của trang hoặc lựa chọn chung trong ngữ cảnh thị trường.
export function useStocks(
  symbolOverride?: string,
  intervalOverride?: string,
  start?: string,
) {
  // Ưu tiên tham số truyền vào; nếu không có thì dùng lựa chọn trong context.
  const { symbol: ctxSymbol, interval: ctxInterval } = useMarket();
  // Toán tử ?? dùng ctxSymbol khi symbolOverride có giá trị null hoặc undefined. Các giá trị như 0 vẫn
  // được giữ.
  const symbol = symbolOverride ?? ctxSymbol;
  const interval = intervalOverride ?? ctxInterval;
  // Đưa khoảng thời gian vào khóa cache vì dữ liệu trả về phụ thuộc vào start.
  // Khi truy vấn thất bại, React Query thử lại một lần.
  return useQuery({
    queryKey: ["stocks", symbol, interval, start ?? "all"],
    queryFn: () => fetchStock(symbol, interval, start),
    retry: 1,
  });
}
