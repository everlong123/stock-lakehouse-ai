// Hiển thị lịch sử giá với các đơn vị và mốc thời gian phù hợp với dữ liệu nhận vào.
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { axisNumber, axisStyle, tooltipStyle } from "@/components/charts/chartStyles";
import { useI18n } from "@/lib/i18n";
import { formatNumber, tradingDay } from "@/utils/format";

// Kiểu PriceChartProps mô tả dữ liệu có các trường như data. TypeScript dùng mô tả này để kiểm tra
// cách truyền và đọc dữ liệu.
interface PriceChartProps {
  data: Array<{
    timestamp: string;
    close: number;
    sma_20?: number;
    sma_50?: number;
    bb_upper?: number;
    bb_middle?: number;
    bb_lower?: number;
    ema_12?: number;
    ema_26?: number;
  }>;
}

/**
 * Price with moving-average overlays and Bollinger bands.
 *
 * WHY THE DRAW-IN ANIMATION IS SWITCHED OFF ON A LONG SERIES: recharts
 * animates by interpolating every point of every series on every frame.
 * On a 2 500-bar series that is six interpolations a frame over a chart
 * the reader cannot read anyway, and it keeps the main thread busy for
 * a second and a half. Below 200 bars the animation is cheap and it
 * tells the reader the chart just arrived; above it, the chart simply
 * appears.
 */
// React dùng phần JSX trả về để dựng giao diện của PriceChart. Phần tử ngoài cùng ở nhánh này là
// <div>.
export function PriceChart({ data }: PriceChartProps) {
  // Giảm chi phí hiển thị bằng cách tắt hiệu ứng với nhiều điểm dữ liệu.
  const vi = useI18n().locale === "vi";
  const animate = data.length <= 200;
  return (
    <div className="h-80 w-full">
      <ResponsiveContainer>
        <LineChart data={data} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
          <CartesianGrid stroke="hsl(var(--hairline))" vertical={false} />
          <XAxis
            dataKey="timestamp"
            tickFormatter={tradingDay}
            minTickGap={20}
            {...axisStyle}
          />
          <YAxis tickFormatter={axisNumber} width={64} domain={["auto", "auto"]} {...axisStyle} />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <Tooltip formatter={(v: number) => formatNumber(v)} contentStyle={tooltipStyle} labelFormatter={(v) => tradingDay(String(v))} />
          <Line
            type="monotone"
            dataKey="close"
            stroke="hsl(var(--primary))"
            strokeWidth={2}
            dot={data.length === 1}
            name={vi ? "Giá đóng cửa" : "Close"}
            connectNulls
            isAnimationActive={animate}
            animationDuration={600}
            animationEasing="ease-out"
          />
          {/* connectNulls: SMA/EMA/Bollinger are undefined for the first N bars
              of a series (the lookback window isn't full yet). Without this,
              recharts breaks the line there, so the indicator appears to start
              mid-chart instead of fading in from the left edge. */}
          <Line legendType={data.some(row => row.sma_20 != null) ? "line" : "none"} type="monotone" dataKey="sma_20" stroke="hsl(var(--chart-amber))" strokeWidth={1.5} dot={false} name={vi ? "Trung bình 20 phiên" : "20-session average"} connectNulls isAnimationActive={animate} animationDuration={600} />
          <Line legendType={data.some(row => row.sma_50 != null) ? "line" : "none"} type="monotone" dataKey="sma_50" stroke="hsl(var(--secondary))" strokeWidth={1.5} strokeDasharray="5 4" dot={false} name={vi ? "Trung bình 50 phiên" : "50-session average"} connectNulls isAnimationActive={animate} animationDuration={600} />
          <Line legendType={data.some(row => row.ema_12 != null) ? "line" : "none"} type="monotone" dataKey="ema_12" stroke="hsl(var(--up))" strokeWidth={1.5} strokeDasharray="8 3 2 3" dot={false} name="EMA 12" connectNulls isAnimationActive={animate} animationDuration={600} />
          <Line legendType={data.some(row => row.bb_upper != null) ? "line" : "none"}
            type="monotone"
            dataKey="bb_upper"
            stroke="hsl(var(--chart-violet))"
            strokeWidth={1.5}
            strokeDasharray="2 4"
            dot={false}
            name={vi ? "Biên trên Bollinger" : "BB Upper"}
            connectNulls
            isAnimationActive={animate}
            animationDuration={600}
          />
          <Line legendType={data.some(row => row.bb_lower != null) ? "line" : "none"}
            type="monotone"
            dataKey="bb_lower"
            stroke="hsl(var(--chart-violet))"
            strokeWidth={1.5}
            strokeDasharray="2 4"
            dot={false}
            name={vi ? "Biên dưới Bollinger" : "BB Lower"}
            connectNulls
            isAnimationActive={animate}
            animationDuration={600}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
