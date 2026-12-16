import { useMutation, useQueryClient } from "@tanstack/react-query";
import { predictModel, trainModel } from "@/api/forecasting";

// Cung cấp riêng trạng thái và thao tác huấn luyện, dự báo cho cùng mã và mô hình.
export function useForecast(symbol: string, modelName: string) {
  // Huấn luyện mô hình theo mã cổ phiếu và tên mô hình đã chọn.
  const queryClient = useQueryClient();
  const train = useMutation({
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["forecast-path-replay", symbol] });
      void queryClient.invalidateQueries({ queryKey: ["published-forecasts", symbol] });
    },
    mutationFn: (payload: Record<string, unknown>) => trainModel({ symbol, model_name: modelName, ...payload }),
  });
  // Dự báo với số kỳ được truyền vào khi thực thi thao tác.
  const predict = useMutation({
    mutationFn: (horizon: number) => predictModel(symbol, modelName, horizon),
  });
  // Cung cấp hai thao tác và trạng thái tương ứng cho thành phần sử dụng.
  return { train, predict };
}
