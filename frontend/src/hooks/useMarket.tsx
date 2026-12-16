import { createContext, ReactNode, useContext, useMemo, useState } from "react";

// Định nghĩa lựa chọn thị trường và các hàm cập nhật dùng chung.
interface MarketSelection {
  symbol: string;
  interval: string;
  setSymbol: (value: string) => void;
  setInterval: (value: string) => void;
}

// Giá trị null giúp nhận biết hook được gọi ngoài provider.
const MarketContext = createContext<MarketSelection | null>(null);

// Chia sẻ mã và khung nến đang dùng giữa các phần giao diện.
export function MarketProvider({ children }: { children: ReactNode }) {
  // Lưu mã và khung thời gian; giá trị mặc định là AAPL và một ngày.
  const [symbol, setSymbol] = useState("AAPL");
  // useState trả về một cặp. interval là giá trị của lần hiển thị hiện tại, setInterval yêu cầu React
  // cập nhật giá trị và vẽ lại giao diện.
  const [interval, setInterval] = useState("1d");
  // Giữ ổn định đối tượng context khi lựa chọn không thay đổi.
  const value = useMemo(() => ({ symbol, interval, setSymbol, setInterval }), [symbol, interval]);
  return <MarketContext.Provider value={value}>{children}</MarketContext.Provider>;
}

// return chuyển giá trị của biểu thức ctx về chỗ gọi useMarket.
export function useMarket(): MarketSelection {
  // Đọc lựa chọn dùng chung và báo lỗi khi thiếu provider.
  const ctx = useContext(MarketContext);
  if (!ctx) throw new Error("useMarket must be used within MarketProvider");
  return ctx;
}
