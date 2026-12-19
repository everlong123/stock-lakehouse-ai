// Vẽ giá dự báo và giá thực tế của các phiên đã chấm để soi khoảng chênh lệch.
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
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
import { VerifiedForecast } from "@/types/forecasting";
import { formatPrice, shortDate } from "@/utils/format";

/**
 * The verification chart: what was forecast, and what actually happened.
 *
 * WHY THIS CHART IS NOT THE FORECAST CHART
 * -----------------------------------------
 * The forecasting page draws the model's own opinion about sessions that
 * already happened - a backtest. This chart draws something stronger: the
 * prediction the system WROTE DOWN before the session, next to the close
 * that actually printed. Every point here is a claim the system made
 * about the future and then had to live with.
 *
 * WHY TWO PANELS AND NOT ONE
 * --------------------------
 * The prices and the errors live on different scales: a ticker that trades
 * near 50,000 would squash an error of 300 against its price line, and the
 * error - the thing the reader actually came for - would be invisible.
 * So the price comparison and the error are drawn separately, each on its
 * own axis. The reader sees how close the lines are, and then sees the
 * size of the misses.
 *
 * WHY THE COLOURS ARE INK AND PRIMARY, NOT GREEN AND RED
 * -------------------------------------------------------
 * The reader has to see two PRICES, not two verdicts. Green/red would
 * frame every miss as a failure and every hit as a triumph, which the
 * data does not support: a forecaster that is right about the direction
 * but wrong about the magnitude is not a "hit".
 *
 * The error bars are coloured by DIRECTION, not by size: a green bar means
 * the forecast pointed the same way as the market moved, a red one means
 * it pointed the wrong way. A big green bar is still a big miss - the
 * colour says "the direction was right", not "the forecast was good".
 */
// React dùng phần JSX trả về để dựng giao diện của VerifiedForecastChart. Phần tử ngoài cùng ở nhánh
// này là <div>.
export function VerifiedForecastChart({
  data,
  currency,
}: {
  data: VerifiedForecast[];
  currency?: string | null;
}) {
  const vi = useI18n().locale === "vi";
  if (!data.length) return null;

  // Chuyển kết quả kiểm chứng thành các chuỗi cho biểu đồ.
  const chartData = data.map((row) => ({
    timestamp: row.target_session,
    actual: row.actual_close,
    predicted: row.predicted_close,
    error: row.abs_error,
    // The direction verdict drives the bar colour, not the error size.
    directionCorrect: row.direction_correct,
  }));

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1.65fr)_minmax(0,1fr)]">
      <div className="h-64 min-w-0">
        <ResponsiveContainer>
          <LineChart data={chartData} margin={{ top: 8, right: 12, bottom: 4, left: 4 }}>
            <CartesianGrid stroke="hsl(var(--hairline))" vertical={false} />
            <XAxis
              dataKey="timestamp"
              tickFormatter={(v) => shortDate(String(v))}
              minTickGap={20}
              {...axisStyle}
            />
            <YAxis
              domain={["auto", "auto"]}
              {...axisStyle}
              width={64}
              tickFormatter={axisNumber}
            />
            <Tooltip
              contentStyle={tooltipStyle}
              labelFormatter={(v) => shortDate(String(v))}
              formatter={(value, name) => [
                typeof value === "number" ? formatPrice(value, currency) : String(value ?? ""),
                name,
              ]}
            />
            <Legend wrapperStyle={{ fontSize: 12 }} />
            <Line
              isAnimationActive={false}
              type="linear"
              dataKey="actual"
              stroke="hsl(var(--ink))"
              strokeWidth={2}
              dot={data.length <= 12 ? { r: 3 } : false}
              name={vi ? "Giá đóng cửa" : "Actual close"}
              connectNulls={false}
            />
            <Line
              isAnimationActive={false}
              type="linear"
              dataKey="predicted"
              stroke="hsl(var(--primary))"
              strokeWidth={2}
              strokeDasharray="5 3"
              dot={{ r: 2.5, fill: "hsl(var(--primary))" }}
              name={vi ? "Giá dự báo" : "Predicted close"}
              connectNulls={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>

      {/*
        The error panel. Its own chart, its own axis, so a large error
        stays readable next to a large price.
      */}
      <div className="min-w-0">
        <p className="mb-2 text-small text-muted">
          {vi ? "Sai số tuyệt đối theo phiên · Xem từng cột để kiểm tra hướng dự báo" : "Absolute error by session · Inspect a bar to check direction"}
        </p>
        <div className="h-44 w-full lg:h-52">
          <ResponsiveContainer>
            <BarChart data={chartData} margin={{ top: 4, right: 12, bottom: 4, left: 4 }}>
              <CartesianGrid stroke="hsl(var(--hairline))" vertical={false} />
              <XAxis
                dataKey="timestamp"
                tickFormatter={(v) => shortDate(String(v))}
                minTickGap={20}
                {...axisStyle}
              />
              <YAxis
                {...axisStyle}
                width={64}
                tickFormatter={axisNumber}
              />
              <Tooltip
                contentStyle={tooltipStyle}
                labelFormatter={(v) => shortDate(String(v))}
                formatter={(value, _, item) => {
                  const correct = item.payload.directionCorrect;
                  const label = correct === 1 ? (vi ? "Đúng hướng" : "Correct direction")
                    : correct === 0 ? (vi ? "Sai hướng" : "Wrong direction")
                    : (vi ? "Chưa xác định" : "Undetermined");
                  return [formatPrice(Number(value), currency), label];
                }}
              />
              <Bar dataKey="error" maxBarSize={24} isAnimationActive={false}>
                {chartData.map((row, index) => (
                  <Cell
                    key={`err-${row.timestamp}-${index}`}
                    fill={
                      row.directionCorrect === 1
                        ? "hsl(var(--up))"
                        : row.directionCorrect === 0
                          ? "hsl(var(--negative))"
                          : "hsl(var(--muted))"
                    }
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
