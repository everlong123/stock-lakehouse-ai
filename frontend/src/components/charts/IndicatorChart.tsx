// Chuyển chuỗi chỉ báo thành các đường có thể xem cùng các mốc thời gian tương ứng.
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis, ReferenceLine } from "recharts";
import { tradingDay } from "@/utils/format";

// Kiểu IndicatorChartProps mô tả dữ liệu có các trường như data, lines, referenceLines. TypeScript
// dùng mô tả này để kiểm tra cách truyền và đọc dữ liệu.
interface IndicatorChartProps {
  data: Array<Record<string, string | number | null | undefined>>;
  lines: Array<{ key: string; color: string; name?: string }>;
  referenceLines?: Array<{ y: number; label: string; color: string }>;
  height?: number;
}

const tooltipStyle = {
  background: "hsl(var(--surface))",
  border: "1px solid hsl(var(--hairline))",
  borderRadius: 8,
  fontSize: 13,
  boxShadow: "var(--shadow-lg)",
};

// Vẽ các chuỗi chỉ báo cùng những đường tham chiếu được cung cấp.
export function IndicatorChart({ data, lines, referenceLines, height = 220 }: IndicatorChartProps) {
  return (
    <div className="w-full" style={{ height }}>
      <ResponsiveContainer>
        <LineChart data={data as Array<Record<string, string | number | null>>}>
          <CartesianGrid stroke="hsl(var(--hairline))" vertical={false} />
          <XAxis
            dataKey="timestamp"
            tickFormatter={tradingDay}
            minTickGap={32}
            stroke="hsl(var(--muted))"
            fontSize={13}
            tickLine={false}
          />
          <YAxis stroke="hsl(var(--muted))" fontSize={13} tickLine={false} />
          <Tooltip contentStyle={tooltipStyle} labelFormatter={(v) => tradingDay(String(v))} />
          {referenceLines?.map((ref) => (
            <ReferenceLine
              key={ref.label}
              y={ref.y}
              stroke={ref.color}
              strokeDasharray="3 3"
              label={{ value: ref.label, fill: ref.color, fontSize: 13, position: "insideTopRight" }}
            />
          ))}
          {lines.map((line) => (
            <Line
              key={line.key}
              type="monotone"
              dataKey={line.key}
              stroke={line.color}
              strokeWidth={1.75}
              dot={false}
              name={line.name ?? line.key}
              isAnimationActive={data.length <= 200}
              animationDuration={600}
              animationEasing="ease-out"
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
