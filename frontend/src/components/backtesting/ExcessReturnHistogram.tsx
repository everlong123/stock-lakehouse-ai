import {
  Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { axisStyle, tooltipStyle } from "@/components/charts/chartStyles";
import { EmptyState } from "@/components/common/EmptyState";
import { t, useI18n } from "@/lib/i18n";
import { formatSignedPercent, isUsableNumber } from "@/utils/format";

type Props = {
  unit: "window" | "symbol";
  values: (number | null | undefined)[];
};

function distribution(values: number[], unit: Props["unit"]) {
  const min = Math.min(...values);
  const max = Math.max(...values);
  const target = Math.ceil(Math.sqrt(values.length));
  const size = unit === "window" ? Math.min(12, Math.max(4, target)) : Math.min(14, Math.max(5, target));
  const width = (max - min) / size;
  const bins = Array.from({ length: width ? size : 1 }, (_, index) => ({
    index,
    low: min + index * width,
    high: index === size - 1 ? max : min + (index + 1) * width,
    count: 0,
  }));
  for (const value of values) {
    const index = width ? Math.min(size - 1, Math.floor((value - min) / width)) : 0;
    bins[index].count++;
  }
  return bins;
}

export function ExcessReturnHistogram({ unit, values }: Props) {
  const { locale } = useI18n();
  const valid = values.filter(isUsableNumber);
  if (!valid.length) return <EmptyState message={t("walkforward.no_comparable_windows", locale)} />;

  const bins = distribution(valid, unit);
  const windows = unit === "window";
  const count = t(windows ? "walkforward.window_dist_count" : "walkforward.count_symbols", locale);
  const range = (index: number) => {
    const { low, high } = bins[index];
    if (low === high) return formatSignedPercent(low);
    const end = index === bins.length - 1 ? "]" : ")";
    return `[${formatSignedPercent(low)}, ${formatSignedPercent(high)}${end}`;
  };

  return (
    <section className="panel p-4 sm:p-5">
      <div className="section-head">
        <h2 className="section-title">
          {t(windows ? "walkforward.window_dist_title" : "walkforward.dist_title", locale)}
        </h2>
        <span className="text-small text-muted">{count.replace("{count}", String(valid.length))}</span>
      </div>
      <p className="mt-2 max-w-3xl text-small text-muted">
        {t(windows ? "walkforward.window_dist_note" : "walkforward.dist_note", locale)}
      </p>
      <div className="mt-4 h-64">
        <ResponsiveContainer>
          <BarChart data={bins} barCategoryGap="4%" margin={{ top: 8, right: 12, bottom: 4 }}>
            <CartesianGrid stroke="hsl(var(--hairline))" vertical={false} />
            <XAxis {...axisStyle} dataKey="index" minTickGap={12}
              tickFormatter={(index: number) => {
                const mid = (bins[index].low + bins[index].high) / 2;
                return Math.abs(mid) < 0.00005 ? "0%" : formatSignedPercent(mid);
              }}
            />
            <YAxis {...axisStyle} allowDecimals={false} width={34} />
            <Tooltip
              cursor={{ fill: "hsl(var(--muted) / .09)" }}
              contentStyle={tooltipStyle}
              labelFormatter={range}
            />
            <Bar
              name={t(windows ? "walkforward.tooltip_window_count" : "walkforward.tooltip_ticker_count", locale)}
              dataKey="count" isAnimationActive={false} maxBarSize={100} radius={[3, 3, 0, 0]}
            >
              {bins.map(({ index, low, high }) => (
                <Cell key={index} fill={low > 0 ? "hsl(var(--up))" : high < 0 ? "hsl(var(--negative))" : "hsl(var(--muted))"} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </section>
  );
}
