// Nhận tham số cửa sổ và hiển thị kết quả kiểm tra ngoài mẫu trên từng giai đoạn.
import { useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ArrowDown, ArrowUp } from "lucide-react";
import { runWalkForward } from "@/api/backtesting";
import { errorMessage } from "@/api/client";
import { BacktestParameterForm } from "@/components/backtesting/BacktestParameterForm";
import { VerdictPanel } from "@/components/backtesting/VerdictPanel";
import { EmptyState } from "@/components/common/EmptyState";
import { MetricCard } from "@/components/dashboard/MetricCard";
import { Badge } from "@/components/ui/badge";
import { useMarket } from "@/hooks/useMarket";
import { useI18n, t } from "@/lib/i18n";
import { BacktestLimits, StrategySpec, WalkForwardResult } from "@/types/backtesting";
import { formatPercent } from "@/utils/format";
import { toast } from "sonner";

const tooltipStyle = {
  background: "hsl(var(--surface))",
  border: "1px solid hsl(var(--hairline))",
  borderRadius: 6,
  fontSize: 13,
};

/**
 * The single-symbol walk-forward tab.
 *
 * WHY IT EXISTS BETWEEN THE OTHER TWO
 * -----------------------------------
 * The single-symbol backtest answers "what happened on this stock", and
 * the multi-symbol report answers "does it work in general". Neither
 * shows the reader what ONE out-of-sample window actually did. A median
 * over a hundred symbols can hide a strategy that wins big in three
 * windows and loses badly in ninety-seven.
 *
 * This tab runs the SAME rolling windows on one symbol and shows every
 * one of them: the strategy's return on the test slice, the baseline's
 * return on the same slice, and which side won. The population report
 * then becomes the aggregate OF THESE MEASUREMENTS, rather than a
 * number the reader has to take on faith.
 *
 * WHY THE HISTOGRAM COMES FIRST
 * -----------------------------
 * The distribution of the per-window excess returns IS the result. A
 * strategy that wins half the windows by a little and loses half by a
 * lot has a negative mean; the table below says so per window, but the
 * histogram says it in one glance.
 */
// React dùng phần JSX trả về để dựng giao diện của SingleSymbolWalkForward. Phần tử ngoài cùng ở nhánh
// này là <div>.
export function SingleSymbolWalkForward({
  strategy,
  limits,
}: {
  strategy: string;
  limits: BacktestLimits | null;
}) {
  const { symbol } = useMarket();
  const { locale } = useI18n();
  // useState trả về một cặp. capital là giá trị của lần hiển thị hiện tại, setCapital yêu cầu React
  // cập nhật giá trị và vẽ lại giao diện.
  const [capital, setCapital] = useState(10000);
  const [fee, setFee] = useState(0.001);
  const [slip, setSlip] = useState(0.0005);
  const [trainDays, setTrainDays] = useState(365);
  const [testDays, setTestDays] = useState(60);
  const [stepDays, setStepDays] = useState(60);
  const [values, setValues] = useState<Record<string, number>>({
    short_window: 20,
    long_window: 50,
    rsi_period: 14,
    lower_threshold: 30,
    upper_threshold: 70,
  });
  const [result, setResult] = useState<WalkForwardResult | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // useMemo giữ lại kết quả tính spec giữa các lần hiển thị khi các giá trị phụ thuộc còn như cũ.
  const spec: StrategySpec | undefined = useMemo(
    () => limits?.strategies.find((item) => item.id === strategy),
    [limits, strategy],
  );

  // useEffect chạy phần xử lý sau khi React cập nhật giao diện. Mảng phụ thuộc ở cuối quyết định khi
  // nào hiệu ứng cần chạy lại.
  useEffect(() => {
    setResult(null);
    setError(null);
  }, [symbol, strategy]);

  // Tổng hợp cấu hình cửa sổ và tham số chiến lược cho yêu cầu.
  const payload = useMemo(() => {
    const base: Record<string, unknown> = {
      symbol,
      strategy,
      initial_capital: capital,
      transaction_fee: fee,
      slippage: slip,
      train_period_days: trainDays,
      test_period_days: testDays,
      step_days: stepDays,
    };
    for (const parameter of spec?.parameters ?? []) {
      base[parameter.key] = values[parameter.key] ?? parameter.default;
    }
    return base;
  }, [
    symbol,
    strategy,
    capital,
    fee,
    slip,
    trainDays,
    testDays,
    stepDays,
    spec,
    values,
  ]);

  // Khi người dùng bấm chạy, đọc các lựa chọn trên biểu mẫu và gửi yêu cầu mô phỏng.
  const onRun = async () => {
    setRunning(true);
    setError(null);
    try {
      const data = await runWalkForward(payload);
      setResult(data);
      toast.success(
        `Walk-forward xong: ${data.summary.total_windows} cửa sổ kiểm tra ngoài mẫu.`,
      );
    } catch (err) {
      setError(errorMessage(err, "Walk-forward thất bại."));
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-12">
      <BacktestParameterForm
        strategy={spec}
        values={values}
        onChange={(key, value) => setValues((current) => ({ ...current, [key]: value }))}
        capital={capital}
        fee={fee}
        slippage={slip}
        onCapitalChange={setCapital}
        onFeeChange={setFee}
        onSlippageChange={setSlip}
        onRun={() => void onRun()}
        running={running}
        error={error}
        limits={limits}
        runLabel={t("walkforward.run", locale)}
        runningLabel={t("walkforward.running", locale)}
        symbol={symbol}
      />

      {/*
        THE WINDOW GEOMETRY. It is a separate control from the strategy
        parameters because it answers a different question: it defines
        what "one window" means, not which rule is being tested.
      */}
      <section className="rounded-lg border border-hairline bg-surface-2 p-4">
        <div className="section-head">
          <h2 className="section-title">{t("walkforward.window_title", locale)}</h2>
        </div>
        <p className="mt-2 max-w-3xl text-small text-muted">
          {t("walkforward.window_note", locale)}
        </p>
        <div className="mt-4 grid gap-4 md:grid-cols-3">
          <label className="block text-small">
            <span className="label mb-1 block">{t("walkforward.window_train_days", locale)}</span>
            <input
              type="number"
              className="w-full rounded border border-hairline bg-surface px-3 py-2 font-mono tabular-nums"
              value={trainDays}
              min={60}
              max={730}
              onChange={(e) => setTrainDays(Number(e.target.value))}
            />
          </label>
          <label className="block text-small">
            <span className="label mb-1 block">{t("walkforward.window_test_days", locale)}</span>
            <input
              type="number"
              className="w-full rounded border border-hairline bg-surface px-3 py-2 font-mono tabular-nums"
              value={testDays}
              min={10}
              max={180}
              onChange={(e) => setTestDays(Number(e.target.value))}
            />
          </label>
          <label className="block text-small">
            <span className="label mb-1 block">{t("walkforward.window_step_days", locale)}</span>
            <input
              type="number"
              className="w-full rounded border border-hairline bg-surface px-3 py-2 font-mono tabular-nums"
              value={stepDays}
              min={1}
              max={180}
              onChange={(e) => setStepDays(Number(e.target.value))}
            />
          </label>
        </div>
      </section>

      {result ? (
        <WalkForwardBody result={result} />
      ) : (
        <EmptyState
          message={t("walkforward.single_empty", locale)}
          hint={t("walkforward.single_empty_hint", locale)}
        />
      )}
    </div>
  );
}

// Trình bày chỉ số tổng hợp và kết quả theo từng cửa sổ sau khi đánh giá.
function WalkForwardBody({ result }: { result: WalkForwardResult }) {
  const { locale } = useI18n();
  const summary = result.summary;
  // Toán tử ?? dùng [] khi result.windows có giá trị null hoặc undefined. Các giá trị như 0 vẫn được
  // giữ.
  const windows = result.windows ?? [];

  /**
   * THE DISTRIBUTION OF THE PER-WINDOW EXCESS RETURNS.
   *
   * This is the result. A strategy that wins half the windows by a
   * little and loses half by a lot has a negative MEAN, and the mean
   * alone would hide that. The histogram shows the shape.
   */
  // Gom kết quả các cửa sổ thành dữ liệu phân phối.
  const histogram = useMemo(() => {
    const excesses = windows
      .map((window) => window.test_excess_return)
      .filter((value): value is number => value != null && Number.isFinite(value));
    if (!excesses.length) return [];

    const min = Math.min(...excesses);
    const max = Math.max(...excesses);
    const binCount = Math.min(12, Math.max(4, Math.ceil(Math.sqrt(excesses.length))));
    const width = (max - min) / binCount || 1;
    const bins = Array.from({ length: binCount }, (_, index) => ({
      low: min + index * width,
      high: min + (index + 1) * width,
      count: 0,
    }));
    for (const value of excesses) {
      const index = Math.min(binCount - 1, Math.max(0, Math.floor((value - min) / width)));
      bins[index].count += 1;
    }
    return bins.map((bin) => ({
      label: `${(bin.low * 100).toFixed(1)}%`,
      midpoint: ((bin.low + bin.high) / 2) * 100,
      count: bin.count,
    }));
  }, [windows]);

  return (
    <>
      <VerdictPanel verdict={result.verdict} />

      <section>
        <div className="section-head">
          <h2 className="section-title">{t("walkforward.window_dist_title", locale)}</h2>
          <span className="font-mono text-label uppercase text-muted">
            {t("walkforward.window_dist_count", locale).replace(
              "{count}",
              String(summary.windows_compared),
            )}
          </span>
        </div>
        <p className="mt-2 max-w-3xl text-small text-muted">
          {t("walkforward.window_dist_note", locale)}
        </p>
        {histogram.length ? (
          <div className="mt-4 h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={histogram}>
                <CartesianGrid stroke="hsl(var(--hairline))" vertical={false} />
                <XAxis
                  dataKey="label"
                  tick={{
                    fontSize: 13,
                    fill: "hsl(var(--muted))",
                    fontFamily: '"IBM Plex Mono", monospace',
                  }}
                  tickLine={false}
                />
                <YAxis
                  tick={{
                    fontSize: 13,
                    fill: "hsl(var(--muted))",
                    fontFamily: '"IBM Plex Mono", monospace',
                  }}
                  allowDecimals={false}
                  tickLine={false}
                />
                <Tooltip
                  contentStyle={tooltipStyle}
                  formatter={(value: number) => [
                    t("walkforward.tooltip_windows", locale).replace("{count}", String(value)),
                    t("walkforward.tooltip_window_count", locale),
                  ]}
                  labelFormatter={(value) =>
                    t("walkforward.tooltip_difference", locale).replace("{value}", String(value))
                  }
                />
                <ReferenceLine x={0} stroke="hsl(var(--muted))" strokeDasharray="4 4" />
                <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                  {histogram.map((entry) => (
                    <Cell
                      key={entry.label}
                      fill={entry.midpoint >= 0 ? "hsl(var(--up))" : "hsl(var(--negative))"}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <EmptyState message={t("walkforward.no_comparable_windows", locale)} />
        )}
      </section>

      <section>
        <div className="metric-grid grid-cols-2 md:grid-cols-4">
          <MetricCard
            label={t("walkforward.metric_test_return_strategy", locale)}
            value={formatPercent(summary.avg_test_return)}
          />
          <MetricCard
            label={t("walkforward.metric_test_return_bh", locale)}
            value={formatPercent(summary.avg_benchmark_return)}
          />
          <MetricCard
            label={t("walkforward.metric_avg_difference", locale)}
            value={formatPercent(summary.avg_excess_return)}
          />
          <MetricCard
            label={t("walkforward.metric_windows_won", locale)}
            value={`${((summary.excess_return_consistency ?? 0) * 100).toFixed(0)}%`}
          />
        </div>
      </section>

      <section>
        <div className="section-head">
          <h2 className="section-title">
            {`${t("walkforward.windows_title", locale)} ${windows.length}`}
          </h2>
        </div>
        <div className="mt-4 max-h-[520px] overflow-auto rounded border border-hairline bg-surface shadow-sm">
          <table className="table">
            <thead className="sticky top-0">
              <tr>
                <th>{t("walkforward.col_test_period", locale)}</th>
                <th className="text-right">{t("backtest.col_strategy", locale)}</th>
                <th className="text-right">{t("backtest.col_benchmark", locale)}</th>
                <th className="text-right">{t("backtest.col_difference", locale)}</th>
                <th className="text-right">{t("backtest.col_trades", locale)}</th>
                <th className="text-right">{t("walkforward.col_beat_question", locale)}</th>
              </tr>
            </thead>
            <tbody>
              {windows.map((window) => (
                <tr key={window.window_id}>
                  <td className="font-mono whitespace-nowrap text-muted">{window.test_period}</td>
                  <td className="text-right font-mono tabular-nums">
                    {formatPercent(window.test_return)}
                  </td>
                  <td className="text-right font-mono tabular-nums text-muted">
                    {formatPercent(window.test_benchmark_return)}
                  </td>
                  <td
                    className={`text-right font-mono tabular-nums ${
                      window.beat_benchmark === null
                        ? ""
                        : window.beat_benchmark
                          ? "text-up"
                          : "text-negative"
                    }`}
                  >
                    {formatPercent(window.test_excess_return)}
                  </td>
                  <td className="text-right font-mono tabular-nums text-muted">
                    {window.test_num_trades}
                  </td>
                  <td>
                    {window.beat_benchmark === null ? (
                      <span className="text-muted">—</span>
                    ) : (
                      <Badge variant={window.beat_benchmark ? "up" : "negative"}>
                        {window.beat_benchmark ? <ArrowUp size={10} /> : <ArrowDown size={10} />}
                        {window.beat_benchmark
                          ? t("walkforward.badge_win", locale)
                          : t("walkforward.badge_loss", locale)}
                      </Badge>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {summary.overfitting_ratio != null ? (
          <p className="mt-3 text-small text-muted">
            {t("walkforward.overfitting_note", locale).replace(
              "{ratio}",
              summary.overfitting_ratio.toFixed(2),
            )}
          </p>
        ) : null}
      </section>
    </>
  );
}