// Kết nối bộ chọn chiến lược và tham số với API mô phỏng, sau đó hiển thị kết quả một mã.
import type { BacktestResult } from "@/types/backtesting";
import { useMemo, useState } from "react";
import { Details } from "@/components/common/Details";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ArrowDown, ArrowUp } from "lucide-react";
import { errorMessage } from "@/api/client";
import { EquityCurve } from "@/components/charts/EquityCurve";
import { EmptyState } from "@/components/common/EmptyState";
import { MetricCard } from "@/components/dashboard/MetricCard";
import { Badge } from "@/components/ui/badge";
import { BacktestParameterForm } from "@/components/backtesting/BacktestParameterForm";
import { VerdictPanel } from "@/components/backtesting/VerdictPanel";
import { useMarket } from "@/hooks/useMarket";
import { useBacktest } from "@/hooks/useBacktest";
import { useI18n, t } from "@/lib/i18n";
import { BacktestLimits, StrategySpec } from "@/types/backtesting";
import { formatNumber, formatPercent, formatPrice, shortDate, currencyForSymbol } from "@/utils/format";
import { toast } from "sonner";
import { strategyName } from "@/utils/backtestLabels";
import { axisStyle, tooltipStyle } from "@/components/charts/chartStyles";

/**
 * The single-symbol tab of the strategy evaluation page.
 *
 * WHY IT IS A TAB AND NOT ITS OWN PAGE
 * -------------------------------------
 * A single-stock backtest and the multi-symbol walk-forward report answer
 * the same question at two different scales: "does this rule make money on
 * this stock?" and "does it make money *in general*?". Splitting them
 * across two navigation entries made the reader hunt for the baseline
 * comparison that only lived on one of them. Now they sit side by side
 * under one tab strip, and the single-symbol view points at the population
 * result that judges it.
 *
 * WHY THE STRATEGY IS A PROP AND NOT LOCAL STATE: the page owns the
 * strategy so that both tabs measure the SAME rule. The single-symbol run
 * and the population report then answer the same question at two scales,
 * and switching tabs does not silently change what is being compared.
 *
 * WHY THE RESULT IS LED BY THE VERDICT
 * -----------------------------------
 * The reader's question is not "what were the eight metrics" but "did the
 * timing add anything over just holding the stock?". The verdict panel
 * answers that in one sentence and shows the rows behind it. The metrics
 * below it are the detail, not the headline.
 */
// React dùng phần JSX trả về để dựng giao diện của SingleSymbolBacktest. Phần tử ngoài cùng ở nhánh
// này là <div>.
export function SingleSymbolBacktest({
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

  // The parameter values, kept for EVERY strategy so switching back does
  // not lose the reader's work. The form only shows the ones the running
  // strategy reads.
  const [values, setValues] = useState<Record<string, number>>({
    short_window: 20,
    long_window: 50,
    rsi_period: 14,
    lower_threshold: 30,
    upper_threshold: 70,
  });

  // useMemo giữ lại kết quả tính spec giữa các lần hiển thị khi các giá trị phụ thuộc còn như cũ.
  const spec: StrategySpec | undefined = useMemo(
    () => limits?.strategies.find((item) => item.id === strategy),
    [limits, strategy],
  );

  // The portfolio is denominated in the traded instrument's own currency:
  // buying VCB shares spends dong, buying AAPL shares spends dollars. The
  // backtest engine works in raw price units, so the label has to follow
  // the symbol.
  const currency = currencyForSymbol(symbol);

  /**
   * The payload carries ONLY the parameters of the running strategy.
   *
   * WHY: the server refuses a request whose parameters break the rule of
   * the strategy it is running. Sending the other strategy's values
   * would be sending values the run never reads, and a stale one of them
   * would be a request the server has to reason about for no reason.
   */
  // Tạo dữ liệu gửi kiểm thử từ tham số đang chọn.
  const payload = useMemo(() => {
    const base: Record<string, unknown> = {
      symbol,
      strategy,
      initial_capital: capital,
      transaction_fee: fee,
      slippage: slip,
    };
    for (const parameter of spec?.parameters ?? []) {
      base[parameter.key] = values[parameter.key] ?? parameter.default;
    }
    return base;
  }, [symbol, strategy, capital, fee, slip, spec, values]);

  const run = useBacktest(payload);
  const result =
    JSON.stringify(run.variables) === JSON.stringify(payload) &&    run.data?.symbol === symbol &&
    run.data.strategy === strategy &&
    run.data.initial_capital === capital
      ? run.data
      : undefined;
  // Khi người dùng bấm chạy, đọc các lựa chọn trên biểu mẫu và gửi yêu cầu mô phỏng.
  const onRun = () => {
    run.mutate(payload, {
      onSuccess: () => toast.success(t("backtest.done", locale)),
      onError: (error) => toast.error(errorMessage(error, t("backtest.run_error", locale))),
    });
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
        onRun={onRun}
        running={run.isPending}
        error={run.isError ? errorMessage(run.error, t("backtest.run_error", locale)) : null}
        limits={limits}
        runLabel={t("backtest.run", locale)}
        runningLabel={t("backtest.running", locale)}
        symbol={symbol}
      />

      {result ? (
        <>
          {/*
            THE HEADLINE. The verdict panel comes FIRST because it is the
            answer to the question the reader actually has.
          */}
          <p className="text-body font-semibold text-ink" role="status">
            {locale === "vi" ? "Vốn mô phỏng từ " : "Simulated capital went from "}
            {formatPrice(result.initial_capital, currency)}
            {locale === "vi" ? " đến " : " to "}
            {formatPrice(result.final_capital, currency)} ({formatPercent(result.total_return)}).
          </p>
          {result.gross_return != null && <div className="panel flex flex-wrap gap-4 p-4 text-small tabular-nums">
            <span>{locale==="vi"?"Trước chi phí":"Gross"} <b>{formatPercent(result.gross_return)}</b></span>
            <span>{locale==="vi"?"Sau chi phí":"Net"} <b>{formatPercent(result.total_return)}</b></span>
            <span>{locale==="vi"?"Phí đã trả":"Fees"} {formatPrice(result.total_fees, currency)}</span>
            <span>{locale==="vi"?"Chênh lệch vốn do phí và trượt giá":"Capital impact of fees and slippage"} {formatPrice(result.cost_impact, currency)}</span>
            <button className="ml-auto font-semibold text-primary" onClick={()=>exportTrades(result)}>{locale==="vi"?"Tải CSV":"Export CSV"}</button>
          </div>}
          <VerdictPanel verdict={result.verdict} currency={currency} />

          {/* The detail metrics, below the answer. */}
          <Details title={t("backtest.metrics_title", locale)}>
            <p className="text-small text-muted">{t("backtest.capital_note", locale)}</p>
            <div className="metric-grid grid-cols-2 md:grid-cols-4">
              <MetricCard
                label={t("backtest.term_return", locale)}
                value={formatPercent(result.total_return)}
              />
              <MetricCard label={t("backtest.final_value", locale)} value={formatPrice(result.final_capital, currency)} />
              <MetricCard label={t("backtest.term_sharpe", locale)} value={formatNumber(result.sharpe_ratio)} />
              <MetricCard label={t("backtest.term_drawdown", locale)} value={formatPercent(result.maximum_drawdown)} />
              <MetricCard label={t("backtest.term_winrate", locale)} value={formatPercent(result.win_rate)} />
              <MetricCard label={t("backtest.trades", locale)} value={String(result.number_of_trades)} />
              <MetricCard label={t("backtest.term_profit", locale)} value={formatNumber(result.profit_factor)} />
              <MetricCard label={t("backtest.initial_capital", locale)} value={formatPrice(result.initial_capital, currency)} />
            </div>
          </Details>
          <div className="space-y-6">
            <section className="panel p-4 sm:p-5">
              <div className="section-head">
                <h2 className="section-title">{t("backtest.equity_title", locale)}</h2>
              </div>
              <div className="pt-4">
                <EquityCurve data={result.equity_curve} benchmark={result.benchmark?.equity_curve} />
              </div>
              <p className="mt-3 text-small text-muted">
                {t("backtest.benchmark_note", locale)}
              </p>
            </section>
            <Details title={t("backtest.drawdown_title", locale)}>
              <div className="h-72 pt-4">
                <ResponsiveContainer>
                  <AreaChart data={result.drawdown}>
                    <CartesianGrid stroke="hsl(var(--hairline))" vertical={false} />
                    <XAxis dataKey="timestamp" hide />
                    <YAxis {...axisStyle} tickFormatter={(value) => formatPercent(value, 1)} width={68} />
                    <Tooltip contentStyle={tooltipStyle} labelFormatter={(v) => shortDate(String(v))}
                      formatter={(value: number) => [formatPercent(value), t("backtest.drawdown_title", locale)]} />
                    <Area
                      type="monotone"
                      dataKey="drawdown"
                      stroke="hsl(var(--negative))"
                      strokeWidth={1.5}
                      fill="hsl(var(--negative))"
                      fillOpacity={0.1}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </Details>
          </div>

          <Details title={t("backtest.trades_title", locale) + " · " + result.symbol}>
            <p className="mt-2 text-small text-muted">
              {strategyName(result.strategy, spec?.label ?? strategy, locale)} · {t("backtest.closed_count", locale).replace("{count}", String(result.trades.length))}
            </p>
            <div className="mt-4 max-h-[480px] overflow-auto rounded border border-hairline bg-surface shadow-sm">
              <table className="table min-w-[74rem] table-fixed">
                <colgroup>
                  <col className="w-[11rem]" />
                  <col className="w-[11rem]" />
                  <col />
                  <col />
                  <col />
                  <col />
                  <col />
                  <col className="w-[7.5rem]" />
                  <col className="w-[17rem]" />
                </colgroup>
                <thead className="sticky top-0 z-10">
                  <tr>
                    <th className="text-left">{t("backtest.col_entry_date", locale)}</th>
                    <th className="text-left">{t("backtest.col_exit_date", locale)}</th>
                    <th className="text-right">{t("backtest.col_entry_price", locale)}</th>
                    <th className="text-right">{t("backtest.col_exit_price", locale)}</th>
                    <th className="text-right">{t("backtest.col_quantity", locale)}</th>
                    <th className="text-right">{t("backtest.col_fees", locale)}</th>
                    <th className="text-right">{t("backtest.col_pnl", locale)}</th>
                    <th className="text-right">{t("backtest.col_return", locale)}</th>
                    <th>{locale==="vi"?"Tín hiệu trước khi khớp lệnh":"Signals before execution"}</th>
                  </tr>
                </thead>
                <tbody>
                  {result.trades.map((trade, index) => (
                    <tr key={index}>
                      <td className="whitespace-nowrap text-left font-mono tabular-nums text-muted">{shortDate(trade.entry_time)}</td>
                      <td className="whitespace-nowrap text-left font-mono tabular-nums text-muted">{shortDate(trade.exit_time)}</td>
                      <td className="text-right font-mono tabular-nums">{formatNumber(trade.entry_price)}</td>
                      <td className="text-right font-mono tabular-nums">{formatNumber(trade.exit_price)}</td>
                      <td className="text-right font-mono tabular-nums">{formatNumber(trade.quantity, 4)}</td>
                      <td className="text-right font-mono tabular-nums text-muted">{formatNumber(trade.fees)}</td>
                      <td className={`text-right font-mono font-semibold tabular-nums ${trade.pnl >= 0 ? "text-up" : "text-negative"}`}>
                        {formatNumber(trade.pnl)}
                      </td>
                      <td className="text-right">
                        <Badge variant={trade.return_pct >= 0 ? "up" : "negative"} className="ml-auto">
                          {trade.return_pct >= 0 ? <ArrowUp size={10} /> : <ArrowDown size={10} />}
                          {formatPercent(trade.return_pct)}
                        </Badge>
                      </td>
                      <td className="text-left text-xs">
                        <p>{trade.entry_signal && shortDate(trade.entry_signal)} · {trade.entry_reason}</p>
                        <p>{trade.exit_reason==="end_of_period" ? (locale==="vi"?"Đóng vị thế cuối kỳ":"End-of-period liquidation") :
                          <>{trade.exit_signal && shortDate(trade.exit_signal)} · {trade.exit_reason}</>}</p>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Details>
        </>
      ) : run.isIdle ? (
        <EmptyState message={t("backtest.empty", locale).replace("{symbol}", symbol)} />
      ) : null}
    </div>
  );
}

function exportTrades(result: BacktestResult) {
  const {symbol, strategy, initial_capital, final_capital, gross_return, total_return, total_fees, cost_impact, data_version} = result;
  const summary = {symbol, strategy, initial_capital, final_capital, gross_return, total_return, total_fees, cost_impact, data_version, ...result.parameters};
  const rows = result.trades.length ? result.trades.map(t=>({...summary,...t})) : [summary];
  const quote = (v: unknown) => '"' + String(v ?? "").replaceAll('"','""') + '"';
  const csv = [Object.keys(rows[0]), ...rows.map(r=>Object.values(r))].map(row=>row.map(quote).join(",")).join("\r\n");
  const anchor = document.createElement("a");
  anchor.href = URL.createObjectURL(new Blob(["\uFEFF",csv], {type:"text/csv;charset=utf-8"}));
  anchor.download = symbol + "-" + strategy + ".csv";
  anchor.click();
  setTimeout(()=>URL.revokeObjectURL(anchor.href), 1000);
}
