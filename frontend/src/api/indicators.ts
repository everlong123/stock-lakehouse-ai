import { api, ApiEnvelope } from "@/api/client";

// Lấy chỉ báo kỹ thuật theo mã và các tham số lọc.
// Gửi tùy chọn chỉ báo cùng mã để backend tính trên đúng chuỗi giá.
export async function fetchIndicators(symbol: string, params: Record<string, string | boolean | number>) {
  const { data } = await api.get<ApiEnvelope<Record<string, unknown>>>(`/stocks/${symbol}/indicators`, { params });
  return data.data;
}
