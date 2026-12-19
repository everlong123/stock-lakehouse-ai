// Nhận tham số cửa sổ và hiển thị kết quả kiểm tra ngoài mẫu trên từng giai đoạn.
import { useMemo, useState } from "react";
import { Input } from "@/components/ui/input";
import { ExcessReturnHistogram } from "./ExcessReturnHistogram";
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

  const [submitted, setSubmitted] = useState<string>();
  const periods = [
    { key: "window_train_days", value: trainDays, set: setTrainDays, min: 60, max: 730 },
    { key: "window_test_days", value: testDays, set: setTestDays, min: 10, max: 180 },
    { key: "window_step_days", value: stepDays, set: setStepDays, min: 1, max: 180 },
  ];
  const periodProblems = periods
    .filter(({ value, min, max }) => !Number.isInteger(value) || value < min || value > max)
    .map(({ key, min, max }) => {
      const field = t(`walkforward.${key}`, locale);
      return {
        key,
        message: locale === "vi"
          ? `${field} phải là số nguyên từ ${min} đến ${max}.`
          : `${field} must be a whole number between ${min} and ${max}.`,
      };
    });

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
  const configuration = JSON.stringify(payload);
  const onRun = async () => {
    setSubmitted(configuration);
    setResult(null);
    setRunning(true);
    setError(null);
    try {
      const data = await runWalkForward(payload);
      setResult(data);
      toast.success(
        locale === "vi"
          ? `Đã đánh giá ${data.summary.total_windows} cửa sổ ngoài mẫu.`
          : `Evaluated ${data.summary.total_windows} out-of-sample windows.`,
      );
    } catch (err) {
      setError(errorMessage(err, locale === "vi" ? "Walk-forward thất bại." : "Walk-forward evaluation failed."));
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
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
        additionalProblems={periodProblems}
        error={submitted === configuration ? error : null}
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
      <section className="panel p-4 sm:p-5">
        <div className="section-head">
          <h2 className="section-title">{t("walkforward.window_title", locale)}</h2>
        </div>
        <p className="mt-2 max-w-3xl text-small text-muted">
          {t("walkforward.window_note", locale)}
        </p>
        <div className="mt-4 grid gap-4 md:grid-cols-3">
          {periods.map(({ key, min, max, value, set }) => (
            <label key={key} className="block text-small">
              <span className="label mb-1 block">{t(`walkforward.${key}`, locale)}</span>
              <Input
                type="number" min={min} max={max} step={1}
                value={Number.isFinite(value) ? value : ""}
                aria-invalid={periodProblems.some((problem) => problem.key === key) || undefined}
                className="aria-[invalid=true]:border-negative"
                onChange={(e) => set(e.currentTarget.valueAsNumber)}
              />
            </label>
          ))}
        </div>
      </section>

      {running ? (
        <p role="status" className="text-small text-muted">{t("walkforward.running", locale)}</p>
      ) : result && submitted === configuration ? (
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

  return (
    <>
      <VerdictPanel verdict={result.verdict} />
      <ExcessReturnHistogram unit="window" values={windows.map((row) => row.test_excess_return)} />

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
            value={formatPercent(summary.excess_return_consistency, 0)}
          />
        </div>
      </section>

      <section>
        <div className="section-head">
          <h2 className="section-title">
            {`${t("walkforward.windows_title", locale)} ${windows.length}`}
          </h2>
        </div>
        <div className="mt-4 max-h-[520px] panel overflow-auto">
          <table className="table financial-table pinned">
            <thead className="sticky top-0 z-10">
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
                    {window.test_num_trades ?? "—"}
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
