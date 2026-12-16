// Đặt chuỗi giá quan sát và các mốc dự báo cùng trục thời gian để theo dõi phần nối tiếp.
import { useMemo, useState } from "react";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ForecastBand, ForecastPoint, ForecastScenario, ForecastUncertainty } from "@/types/forecasting";
import { shortDate } from "@/utils/format";

const tooltipStyle = {
  background: "hsl(var(--surface))",
  border: "1px solid hsl(var(--hairline))",
  borderRadius: 8,
  fontSize: 13,
  boxShadow: "var(--shadow-lg)",
};

/**
 * WHY THE FORECAST IS A SEPARATE SERIES
 * ------------------------------------
 * The points whose `actual` is null are sessions that have NOT happened
 * yet - they are the forecast. Drawing them on the same line as the
 * history would make the model look like it had already predicted those
 * sessions, which is a claim the data does not support.
 *
 * So the chart carries several series:
 *
 * - `actual`      - the real close, null for the future sessions.
 * - `predicted`   - what the model said about sessions that already
 *                   happened (the hold-out region).
 * - `forecast`    - what the model says about the sessions still to come.
 * - `baseline`    - the naive persistence line ("tomorrow equals today").
 *
 * A vertical marker separates "what happened" from "what is forecast",
 * and the forecast line is anchored to the last known close so the chart
 * reads as one continuous story rather than two disconnected fragments.
 *
 * WHY THE BASELINE IS DRAWN
 * --------------------------
 * The user reported that the forecast "looks like a straight line" for
 * all three models. That is partly real - and partly a scale artefact.
 * The baseline line is the honest reference: a model that hugs the
 * baseline has not beaten "tomorrow equals today", and the reader can
 * see that without reading a single number.
 *
 * WHY THE UNCERTAINTY BAND IS DRAWN
 * ----------------------------------
 * A straight line on its own implies a precision the model does not
 * have. The band around it says how wide the range of outcomes really
 * is, using the model's OWN measured hold-out errors. It is a fan
 * chart, not a simulated price path: nothing on the page was invented.
 */
// React dùng phần JSX trả về để dựng giao diện của ForecastChart. Phần tử ngoài cùng ở nhánh này là
// <div>.
export function ForecastChart({
  data,
  uncertainty,
}: {
  data: ForecastPoint[];
  uncertainty?: ForecastUncertainty | null;
}) {
  // "price" = the absolute close, which is how a trader reads a chart.
  // "change" = every point re-based to the last known close and shown as
  // a percentage, which is the only way the forecast region is visible
  // when the forecast moves 0.02% on a price that spans two years.
  // Chọn cách hiển thị dự báo theo giá hoặc mức thay đổi.
  const [view, setView] = useState<"price" | "change">("change");
  // Which confidence level the band is drawn at. The reader picks how
  // much room they want to see; the numbers behind each level are the
  // empirical quantiles of the model's real errors.
  // Lưu mức khoảng dự báo đang được chọn.
  const [fullHistory, setFullHistory] = useState(false);
  // useState trả về một cặp. showScenarios là giá trị của lần hiển thị hiện tại, setShowScenarios yêu
  // cầu React cập nhật giá trị và vẽ lại giao diện.
  const [showScenarios, setShowScenarios] = useState(false);
  // React cập nhật giá trị và vẽ lại giao diện.
  const [bandLevel, setBandLevel] = useState<"p50" | "p80" | "p95">("p80");

  // useMemo giữ lại kết quả tính { chartData, boundary, hasBaseline, hasBand, bandLevels, } giữa các
  // lần hiển thị khi các giá trị phụ thuộc còn như cũ.
  const {
    chartData,
    boundary,
    hasBaseline,
    hasBand,
    bandLevels,
  } = useMemo(() => {
    if (!data.length) {
      return {
        chartData: [],
        boundary: undefined,
        hasBaseline: false,
        hasBand: false,
        bandLevels: [] as string[],
      };
    }

    // Split at the boundary between known sessions and future sessions.
    const firstFutureIndex = data.findIndex((p) => p.actual === null || p.actual === undefined);
    const splitIndex = firstFutureIndex === -1 ? data.length : firstFutureIndex;

    // The anchor: the last close that actually happened. Every percentage
    // is measured against it.
    let anchorValue: number | null = null;
    for (let i = splitIndex - 1; i >= 0; i -= 1) {
      const actual = data[i].actual;
      if (actual !== null && actual !== undefined && Number.isFinite(actual)) {
        anchorValue = actual;
        break;
      }
    }

    const rows = data.map((point, index) => {
      const isFuture = index >= splitIndex;
      // Toán tử ?? dùng null khi point.reference_close có giá trị null hoặc undefined. Các giá trị như
      // 0 vẫn được giữ.
      const reference =
        point.reference_close ?? null;
      return {
        timestamp: point.timestamp,
        actual: point.actual ?? null,
        // The hold-out estimate applies to the sessions that already happened.
        predicted: isFuture ? null : point.predicted,
        // The forecast applies to the sessions still to come.
        forecast: isFuture ? point.predicted : null,
        // The naive baseline: "today's close is tomorrow's close". On the
        // hold-out region it is the previous close the model was given;
        // on the future region it is carried forward from the last close.
        baseline: isFuture ? anchorValue : reference,
      };
    });

    // Anchor the forecast line to the last known close so the dashed
    // line starts from the history instead of floating next to it.
    if (firstFutureIndex > 0 && anchorValue !== null) {
      const bridge = rows[splitIndex - 1];
      if (bridge) {
        bridge.forecast = anchorValue;
        bridge.baseline = anchorValue;
      }
    }

    const hasBaselineValue = rows.some((r) => r.baseline !== null && r.baseline !== undefined);

    // The uncertainty band is drawn over the FUTURE sessions only. Its
    // edges are absolute prices, so they are placed on the same rows as
    // the forecast they belong to.
    // Toán tử ?? dùng [] khi uncertainty?.bands có giá trị null hoặc undefined. Các giá trị như 0 vẫn
    // được giữ.
    const bands: ForecastBand[] = uncertainty?.bands ?? [];
    const scenarios: ForecastScenario[] = uncertainty?.scenarios ?? [];
    const scenarioByTimestamp = new Map(
      scenarios.map((scenario) => [
        scenario.name,
        new Map(scenario.points.map((point) => [point.timestamp, point.predicted])),
      ]),
    );
    const byTimestamp = new Map(bands.map((b) => [b.timestamp, b]));
    const bandRows = rows.map((r, index) => {
      const band = index >= splitIndex ? byTimestamp.get(r.timestamp) : undefined;
      const level = band?.levels?.[bandLevel];
      return {
        ...r,
        scenarios: Object.fromEntries(scenarios.map(({ name }) => [
          name, index === splitIndex - 1 ? anchorValue : scenarioByTimestamp.get(name)?.get(r.timestamp) ?? null,
        ])),
        // Recharts draws a range area from a dataKey that resolves to a
        // [low, high] pair, which is the only way to shade a band that
        // is not centred on zero.
        bandRange:
          level && Number.isFinite(level.low) && Number.isFinite(level.high)
            ? ([level.low, level.high] as [number, number])
            : null,
        bandLow: level?.low ?? null,
        bandHigh: level?.high ?? null,
      };
    });

    const levelNames = Array.from(
      new Set(bands.flatMap((b) => Object.keys(b.levels ?? {}))),
    ).sort();
    const hasBandValue = bands.some((b) => Boolean(b.levels?.[bandLevel]));

    if (view === "change" && anchorValue) {
      // Đổi giá thành phần trăm so với giá mốc bằng (giá / giá mốc − 1) × 100.
      const rebase = (value: number | null | undefined) =>
        value === null || value === undefined || !Number.isFinite(value)
          ? null
          : (value / anchorValue - 1) * 100;
      // Áp dụng cùng phép đổi phần trăm cho cả cận dưới và cận trên của khoảng dự báo.
      const rebaseRange = (range: [number, number] | null) =>
        range ? ([rebase(range[0]) as number, rebase(range[1]) as number] as [number, number]) : null;
      return {
        chartData: bandRows.map((r) => ({
          timestamp: r.timestamp,
          actual: rebase(r.actual),
          predicted: rebase(r.predicted),
          forecast: rebase(r.forecast),
          baseline: rebase(r.baseline),
          scenarios: Object.fromEntries(Object.entries(r.scenarios).map(([name, value]) => [name, rebase(value)])),
          bandRange: rebaseRange(r.bandRange),
        })),
        boundary: firstFutureIndex > 0 ? data[splitIndex - 1]?.timestamp : undefined,
        hasBaseline: hasBaselineValue,
        hasBand: hasBandValue,
        bandLevels: levelNames,
      };
    }

    return {
      chartData: bandRows,
      boundary: firstFutureIndex > 0 ? data[splitIndex - 1]?.timestamp : undefined,
      hasBaseline: hasBaselineValue,
      hasBand: hasBandValue,
      bandLevels: levelNames,
    };
  }, [data, view, uncertainty, bandLevel]);

  if (!data.length) return null;

  const firstFuture = data.findIndex(p => p.actual == null);
  const visibleData = firstFuture > 5 && !fullHistory ? chartData.slice(firstFuture - 5) : chartData;
  const isChange = view === "change";
  const suffix = isChange ? " %" : "";
  const digits = isChange ? 3 : 2;
  const seriesLabels: Record<string, string> = {
    actual: "Giá thật",
    predicted: "Ước lượng (phiên đã xảy ra)",
    forecast: "Kỳ vọng phiên tới",
    baseline: "Mai = hôm nay",
    bandRange: "Khoảng giá ước tính",
  };
  const bandLabel =
    bandLevel === "p50"
      ? "Khoảng nửa số phiên"
      : bandLevel === "p80"
        ? "Khoảng 4 trên 5 phiên"
        : "Khoảng hầu hết phiên";

  return (
    <div className="w-full">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-1 rounded border border-hairline bg-surface-2 p-0.5">
          <button
            type="button"
            onClick={() => setView("price")}
            aria-pressed={view === "price"}
            className={`rounded px-3 py-1 text-small font-medium transition-colors ${
              view === "price"
                ? "bg-surface text-ink shadow-sm"
                : "text-muted hover:text-ink"
            }`}
          >
            Giá tuyệt đối
          </button>
          <button
            type="button"
            onClick={() => setView("change")}
            aria-pressed={view === "change"}
            className={`rounded px-3 py-1 text-small font-medium transition-colors ${
              view === "change"
                ? "bg-surface text-ink shadow-sm"
                : "text-muted hover:text-ink"
            }`}
          >
            % so với giá cuối
          </button>
        </div>
        <p className="text-small text-muted">
          {isChange
            ? "Mỗi điểm tính lại so với đóng cửa cuối, nên lệch nhỏ ở vùng kỳ vọng vẫn nhìn thấy."
            : "Đường liền thể hiện giá thực tế, nét đứt là ước tính trên lịch sử. Đường đậm là dự báo, đường xám là mốc giữ nguyên giá."}
        </p>
      </div>

      {hasBand && bandLevels.length > 0 ? (
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <span className="text-small text-muted">Độ rộng khoảng giá ước tính:</span>
          <div className="flex items-center gap-1 rounded border border-hairline bg-surface-2 p-0.5">
            {bandLevels.map((level) => (
              <button
                key={level}
                type="button"
                onClick={() => setBandLevel(level as "p50" | "p80" | "p95")}
                aria-pressed={bandLevel === level}
                className={`rounded px-3 py-1 text-small font-medium transition-colors ${
                  bandLevel === level
                    ? "bg-surface text-ink shadow-sm"
                    : "text-muted hover:text-ink"
                }`}
              >
                {level === "p50" ? "Nửa số phiên" : level === "p80" ? "4 trên 5" : "Hầu hết"}
              </button>
            ))}
          </div>
          <span className="text-small text-muted">
            Khoảng này lấy từ sai số thật của mô hình, không phải đường nến giả.
          </span>
        </div>
      ) : null}

      {firstFuture > 5 && <label className="mb-2 flex items-center gap-2 text-small">
        <input type="checkbox" checked={fullHistory} onChange={e => setFullHistory(e.target.checked)} />
        Hiện toàn bộ lịch sử kiểm thử
      </label>}
      {Boolean(uncertainty?.scenarios?.length) && (
        <label className="mb-2 flex items-center gap-2 text-small">
          <input type="checkbox" checked={showScenarios} onChange={e => setShowScenarios(e.target.checked)} />
          Hiện kịch bản mô phỏng từ các chuỗi sai số lịch sử
        </label>
      )}
      <div className="h-80 w-full">
        <ResponsiveContainer>
          <ComposedChart data={visibleData} margin={{ top: 8, right: 12, bottom: 4, left: 4 }}>
            <defs>
              <linearGradient id="bandGradient" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="hsl(var(--primary))" stopOpacity={0.28} />
                <stop offset="100%" stopColor="hsl(var(--primary))" stopOpacity={0.05} />
              </linearGradient>
            </defs>
            <CartesianGrid stroke="hsl(var(--hairline))" strokeDasharray="3 3" />
            <XAxis dataKey="timestamp" tickFormatter={shortDate} minTickGap={32} stroke="hsl(var(--muted))" fontSize={13} tickLine={false} />
            <YAxis
              domain={["auto", "auto"]}
              stroke="hsl(var(--muted))"
              fontSize={13}
              tickLine={false}
              tickFormatter={(v: number) => `${Number(v).toFixed(digits)}${suffix}`}
            />
            <Tooltip
              contentStyle={tooltipStyle}
              labelFormatter={(v) => shortDate(String(v))}
              formatter={(value, name) => [
                typeof value === "number" ? `${value.toFixed(digits)}${suffix}` : String(value ?? ""),
                seriesLabels[String(name)] ?? String(name),
              ]}
            />
            <Legend wrapperStyle={{ fontSize: 12 }} formatter={value => seriesLabels[value] ?? value} />
            {boundary ? (
              <ReferenceLine
                x={boundary}
                stroke="hsl(var(--muted))"
                strokeDasharray="4 4"
                label={{
                  value: "Bắt đầu dự báo",
                  position: "insideTopRight",
                  fontSize: 13,
                  fill: "hsl(var(--muted))",
                }}
              />
            ) : null}
            {isChange ? (
              <ReferenceLine
                y={0}
                stroke="hsl(var(--hairline))"
                strokeWidth={1}
                label={{ value: "", position: "insideBottomLeft", fontSize: 1, fill: "transparent" }}
              />
            ) : null}
            {hasBand ? (
              <Area
                type="monotone"
                dataKey="bandRange"
                stroke="hsl(var(--primary))"
                strokeWidth={1}
                strokeOpacity={0.5}
                fill="url(#bandGradient)"
                name={bandLabel}
                connectNulls={false}
                legendType="none"
                isAnimationActive={data.length <= 200}
                animationDuration={600}
              />
            ) : null}
            <Line
              type="monotone"
              dataKey="actual"
              stroke="hsl(var(--ink))"
              strokeWidth={2.25}
              dot={false}
              name="actual"
              connectNulls={false}
              isAnimationActive={data.length <= 200}
              animationDuration={600}
            />
            <Line
              type="monotone"
              dataKey="predicted"
              stroke="hsl(var(--primary))"
              strokeWidth={1.75}
              strokeDasharray="4 3"
              dot={false}
              name="predicted"
              connectNulls={false}
              isAnimationActive={data.length <= 200}
              animationDuration={600}
            />
            <Line
              type="monotone"
              dataKey="forecast"
              stroke="hsl(var(--primary))"
              strokeWidth={2.75}
              strokeDasharray="8 4"
              dot={{ r: 3.5, fill: "hsl(var(--primary))", stroke: "hsl(var(--surface))", strokeWidth: 2 }}
              name="forecast"
              connectNulls={false}
              isAnimationActive={data.length <= 200}
              animationDuration={600}
            />
            {showScenarios && uncertainty?.scenarios?.map((scenario, index) => (
              <Line key={scenario.name} type="linear" dataKey={`scenarios.${scenario.name}`}
                name={`Mô phỏng · ${scenario.label}`} stroke={["#9467bd", "#b56b16", "#168578"][index]}
                strokeWidth={1.5} strokeDasharray="3 3" dot={false} isAnimationActive={false} />
            ))}
            {hasBaseline ? (
              <Line
                type="monotone"
                dataKey="baseline"
                stroke="hsl(var(--muted))"
                strokeWidth={1.5}
                strokeDasharray="2 3"
                dot={false}
                name="baseline"
                connectNulls={false}
                isAnimationActive={data.length <= 200}
                animationDuration={600}
              />
            ) : null}
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
