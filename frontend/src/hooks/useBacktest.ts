import { useMutation } from "@tanstack/react-query";
import { runBacktest } from "@/api/backtesting";

// Chuẩn bị thao tác gửi yêu cầu mô phỏng và theo dõi trạng thái của lần chạy.
export function useBacktest(payload: Record<string, unknown>) {
  return useMutation({
    // Đổi đầu vào sẽ tách biểu mẫu khỏi kết quả và yêu cầu đang chạy trước đó.
    mutationKey: ["backtest", payload],
    mutationFn: runBacktest,
  });
}
