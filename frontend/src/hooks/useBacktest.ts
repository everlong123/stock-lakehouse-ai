import { useMutation } from "@tanstack/react-query";
import { runBacktest } from "@/api/backtesting";

// Gắn mã đang chọn với thao tác chạy backtest và trạng thái gửi yêu cầu.
export function useBacktest(symbol: string) {
  // Tạo thao tác chạy kiểm thử với mã cổ phiếu và dữ liệu đầu vào.
  const run = useMutation({
    mutationFn: (payload: Record<string, unknown>) => runBacktest({ symbol, ...payload }),
  });
  // Cung cấp thao tác cùng trạng thái do React Query quản lý.
  return { run };
}
