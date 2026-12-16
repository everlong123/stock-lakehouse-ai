import { useLocation } from "react-router-dom";
import { useI18n } from "@/lib/i18n";
import { Explainer } from "./Explainer";

// Hiển thị phần hướng dẫn đọc số liệu để người xem có thể tra ý nghĩa ngay trên trang.
export function ReadingGuide() {
  const { pathname } = useLocation();
  const vi = useI18n().locale === "vi";
  const technical = pathname === "/analysis";
  if (pathname !== "/" && !technical && pathname !== "/market") return null;

  const terms = technical ? (vi ? [
    ["SMA và EMA", "Hai đường trung bình giúp nhìn rõ xu hướng giá. SMA coi các phiên trong kỳ như nhau, còn EMA đặt trọng số lớn hơn vào các phiên gần đây."],
    ["RSI", "So sánh mức tăng và giảm của giá trên thang 0–100. Số trong ngoặc là số kỳ dùng để tính. RSI 54 không có nghĩa là giá sẽ tăng 54%."],
    ["MACD", "Hiệu giữa hai đường EMA. Khi MACD dương, đường trung bình ngắn hạn nằm trên đường dài hạn."],
    ["Dải Bollinger", "Hai biên quanh đường trung bình mở rộng khi giá phân tán hơn. Chạm biên chưa đủ để kết luận giá sắp đảo chiều."],
  ] : [
    ["SMA and EMA", "SMA gives each period equal weight. EMA puts more weight on recent prices."],
    ["RSI", "Compares gains and losses on a 0–100 scale. The number in parentheses is the lookback period."],
    ["MACD", "The difference between a fast and a slow EMA. A positive value puts the fast average above the slow one."],
    ["Bollinger Bands", "The bands widen as price dispersion rises. Touching a band alone does not predict a reversal."],
  ]) : (vi ? [
    ["Mã và phiên giao dịch", "Mỗi mã đại diện cho một tài sản hoặc chỉ số. Một phiên là một kỳ giao dịch theo lịch của thị trường. Hãy xem ngày của phiên mới nhất trước khi đọc giá."],
    ["Giá đóng cửa", "Mức giá ghi nhận khi kết thúc phiên. Nếu giá đóng cửa tăng từ 100 lên 102, mức thay đổi so với phiên trước là +2%."],
    ["Biểu đồ nến", "Mỗi nến ứng với một khoảng thời gian. Hai đầu thân nến là giá mở cửa và đóng cửa. Đỉnh và đáy của cả nến là giá cao nhất và thấp nhất."],
    ["Khối lượng", "Số đơn vị được giao dịch trong kỳ. Ví dụ, khối lượng 1.000 của một mã cổ phiếu nghĩa là 1.000 cổ phiếu đã được mua bán."],
  ] : [
    ["Symbol and session", "Each symbol represents an asset or index. Check the date of its latest trading session first."],
    ["Closing price", "The price at the end of a session. A change from 100 to 102 means a gain of 2%."],
    ["Candlesticks", "Each candle covers one interval. The body spans the open and close. The extremes mark the high and low."],
    ["Volume", "The number of units traded during the interval, such as shares of a stock."],
  ]);
  return (
    <div className="my-6">
      <Explainer
        title={technical
          ? (vi ? "Cách đọc biểu đồ xu hướng" : "How to read the indicators")
          : (vi ? "Cách đọc giá và biểu đồ" : "How to read prices, candles and volume")}
        intro={technical
          ? (vi ? "Bắt đầu với SMA và RSI. Bật từng chỉ báo khác để xem chúng thay đổi theo giá như thế nào." : "Start with SMA and RSI. Add one indicator at a time.")
          : (vi ? "Chọn mã ở đầu trang, kiểm tra đơn vị giá và xem diễn biến qua nhiều phiên." : "Select a symbol above, check its price unit and compare several sessions.")}
        items={terms.map(([term, meaning]) => ({ term, meaning }))}
      />
    </div>
  );
}
