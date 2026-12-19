// Chuyển chuỗi chỉ báo thành các đường có thể xem cùng các mốc thời gian tương ứng.
import { CartesianGrid, Bar, Legend, Line, ComposedChart, ResponsiveContainer, Tooltip, XAxis, YAxis, ReferenceLine } from "recharts";
import { axisNumber, axisStyle, tooltipStyle } from "@/components/charts/chartStyles";
import { formatNumber, tradingDay } from "@/utils/format";

// Kiểu IndicatorChartProps mô tả dữ liệu có các trường như data, lines, referenceLines. TypeScript
// dùng mô tả này để kiểm tra cách truyền và đọc dữ liệu.
interface IndicatorChartProps {
  data: Array<Record<string, string | number | null | undefined>>;
  lines: Array<{ key: string; color: string; name?: string }>;
  referenceLines?: Array<{ y: number; label: string; color: string }>;
  height?: number;
}

// Vẽ các chuỗi chỉ báo cùng những đường tham chiếu được cung cấp.
export function IndicatorChart({ data, lines, referenceLines, height = 220 }: IndicatorChartProps) {
  return (
    <div className="w-full" style={{ height }}>
      <ResponsiveContainer>
        <ComposedChart data={data} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
          <CartesianGrid stroke="hsl(var(--hairline))" vertical={false} />
          <XAxis
            dataKey="timestamp"
            tickFormatter={tradingDay}
            minTickGap={20}
            {...axisStyle}
          />
          <YAxis domain={referenceLines ? [0, 100] : ["auto", "auto"]} tickFormatter={axisNumber} width={64} {...axisStyle} />
          {lines.length > 1 && <Legend wrapperStyle={{ fontSize: 12 }} />}
          <Tooltip formatter={(v: number) => formatNumber(v, 3)} contentStyle={tooltipStyle} labelFormatter={(v) => tradingDay(String(v))} />
          {referenceLines?.map((ref) => (
            <ReferenceLine
              key={ref.label}
              y={ref.y}
              stroke={ref.color}
              strokeDasharray="3 3"
              label={{ value: ref.label, fill: ref.color, fontSize: 13, position: "insideTopRight" }}
            />
          ))}
          {lines.map((line) => line.key === "macd_hist" ? (
            <Bar key={line.key} dataKey={line.key} name={line.name} fill={line.color} fillOpacity={0.5} isAnimationActive={false} />
          ) : (
            <Line
              key={line.key}
              type="monotone"
              dataKey={line.key}
              stroke={line.color}
              strokeDasharray={line.key === "macd_signal" ? "5 3" : undefined}
              strokeWidth={1.75}
              dot={false}
              name={line.name ?? line.key}
              isAnimationActive={data.length <= 200}
              animationDuration={600}
              animationEasing="ease-out"
            />
          ))}
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
