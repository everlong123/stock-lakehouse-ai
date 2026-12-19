// Hiển thị thống kê Walk-forward đa mã để so sánh hiệu quả giữa các thị trường và chiến lược.
import { useState } from "react";
import { ExcessReturnHistogram } from "./ExcessReturnHistogram";
import { axisStyle, tooltipStyle } from "@/components/charts/chartStyles";
import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { fetchMultiSymbolReport } from "@/api/backtesting";
import { errorMessage } from "@/api/client";
import { EmptyState } from "@/components/common/EmptyState";
import { ErrorState } from "@/components/common/ErrorState";
import { Explainer } from "@/components/common/Explainer";
import { MetricCard } from "@/components/dashboard/MetricCard";
import { Badge } from "@/components/ui/badge";
import { useI18n, t } from "@/lib/i18n";
import { MultiSymbolReport } from "@/types/backtesting";
import { formatNumber, formatPercent, isUsableNumber, shortDate } from "@/utils/format";

// Percentage fields in this report are already scaled to 0–100.
function share(value?: number | null) {
  return isUsableNumber(value) ? `${value.toFixed(1)}%` : "—";
}

/**
 * The multi-symbol walk-forward tab.
 *
 * WHY A TAB BESIDE THE SINGLE-SYMBOL BACKTEST
 * ------------------------------------------
 * The single-symbol backtest answers "what happened on this one stock".
 * That is a demonstration, not evidence: one stock over one decade mostly
 * measures whether that stock went up. This tab answers the research
 * question - "does the strategy work ACROSS many stocks, and does it beat
 * simply holding them?" - by showing the DISTRIBUTION of the results
 * instead of a single number.
 *
 * The numbers come from a file produced by
 * `backend/scripts/run_multi_symbol_walkforward.py`, not from a live
 * request, because the run takes about two minutes. When the file is
 * missing the tab says so and shows the exact command to generate it; it
 * never shows a placeholder number.
 *
 * WHY THE DISTRIBUTION COMES FIRST
 * ---------------------------------
 * The old page led with four median numbers. A median hides the shape of
 * the result: a strategy can have a positive median and still lose more
 * often than it wins. The histogram of the per-symbol excess returns
 * shows that shape, and the medians below it quantify what the shape
 * already made visible.
 */
// React dùng phần JSX trả về để dựng giao diện của MultiSymbolWalkForward. Phần tử ngoài cùng ở nhánh
// này là <div>.
export function MultiSymbolWalkForward({ strategy }: { strategy: string }) {
  const { locale } = useI18n();
  // Tải báo cáo walk-forward tổng hợp theo chiến lược.
  const query = useQuery({
    queryKey: ["multi-symbol-report", strategy],
    queryFn: () => fetchMultiSymbolReport(strategy),
    retry: 0,
    staleTime: 10 * 60 * 1000,
  });

  const report = query.data;
  const missing = report && report.available === false;

  return (
    <div className="space-y-6">
      <Explainer
        title={t("walkforward.explainer_title", locale)}
        intro={t("walkforward.explainer_intro", locale)}
        items={[
          {
            term: t("walkforward.term_walkforward", locale),
            meaning: t("walkforward.term_walkforward_meaning", locale),
          },
          {
            term: t("walkforward.term_oos", locale),
            meaning: t("walkforward.term_oos_meaning", locale),
          },
          {
            term: t("walkforward.term_bh", locale),
            meaning: t("walkforward.term_bh_meaning", locale),
          },
          {
            term: t("walkforward.term_median", locale),
            meaning: t("walkforward.term_median_meaning", locale),
          },
          {
            term: t("walkforward.term_excess", locale),
            meaning: t("walkforward.term_excess_meaning", locale),
          },
        ]}
        steps={[
          t("walkforward.step_1", locale),
          t("walkforward.step_2", locale),
          t("walkforward.step_3", locale),
          t("walkforward.step_4", locale),
        ]}
      />

      {query.isLoading ? (
        <EmptyState message={t("walkforward.loading", locale)} />
      ) : query.isError ? (
        <ErrorState message={errorMessage(query.error, t("walkforward.load_error", locale))} />
      ) : missing ? (
        <section className="space-y-4">
          <ErrorState message={report.reason ?? t("walkforward.missing", locale)} />
          <div className="panel p-4 sm:p-5">
            <div className="label mb-2">{t("walkforward.how_to_title", locale)}</div>
            <code className="block break-words font-mono text-small text-ink">
              cd backend
              <br />
              .venv/Scripts/python.exe scripts/run_multi_symbol_walkforward.py --per-exchange 8
              --strategy {strategy}
            </code>
            <p className="mt-3 text-small text-muted">
              {t("walkforward.how_to_note", locale)}
            </p>
          </div>
        </section>
      ) : report ? (
        <ReportBody report={report} />
      ) : null}
    </div>
  );
}

function SamplingLogic({ report }: { report: MultiSymbolReport }) {
  const { locale } = useI18n();
  // Toán tử ?? dùng {} khi report.by_exchange có giá trị null hoặc undefined. Các giá trị như 0 vẫn
  // được giữ.
  const exchanges = report.by_exchange ?? {};
  const groups = Object.keys(exchanges).length;
  const cap = report.config?.per_exchange;
  const note = report.config?.grouping_note;
  const grouping = locale === "en" && note ===
    "Nhóm theo hậu tố Yahoo (ví dụ .AX = ASX). Mã không hậu tố: Mỹ. Mã Việt trong danh sách SSI: nhóm Vietnam (chưa tách HOSE/HNX/UPCoM)."
    ? "Groups follow Yahoo ticker suffixes. Unsuffixed symbols are US stocks except those in the SSI list, which are grouped as Vietnam across HOSE, HNX and UPCoM."
    : note;
  const universe = String(report.config?.universe_size ?? "—");
  const tested = String(report.config?.symbols_tested ?? "—");
  // Lấy câu theo ngôn ngữ rồi thay các vị trí trong ngoặc nhọn bằng số liệu của báo cáo.
  const fill = (key: string) =>
    t(key, locale)
      .replaceAll("{universe}", universe)
      .replaceAll("{cap}", String(cap ?? "—"))
      .replaceAll("{tested}", tested)
      .replaceAll("{groups}", String(groups));

  return (
    <section className="rounded-lg border border-hairline bg-surface-2 p-4">
      <h2 className="section-title">{t("walkforward.sample_title", locale)}</h2>
      {cap ? (
        <ol className="mt-3 max-w-4xl space-y-2 text-small text-ink">
          <li>{fill("walkforward.sample_step_1")}</li>
          <li>{fill("walkforward.sample_step_2")}</li>
          <li>{fill("walkforward.sample_step_3")}</li>
          <li>{fill("walkforward.sample_step_4")}</li>
        </ol>
      ) : <p className="mt-2 text-small">{report.config?.sampling_rule}</p>}
      <p className="mt-3 max-w-4xl text-small text-muted">{fill("walkforward.sample_result")}</p>
      {grouping ? (
        <p className="mt-2 max-w-4xl text-small text-muted">{grouping}</p>
      ) : null}
    </section>
  );
}

// Dựng bảng tổng hợp và phần chi tiết khi đã có báo cáo.
function ReportBody({ report }: { report: MultiSymbolReport }) {
  const { locale } = useI18n();
  const strat = report.strategy_distribution;
  const bh = report.buy_and_hold_distribution;
  const head = report.head_to_head;
  // Toán tử ?? dùng {} khi report.by_exchange có giá trị null hoặc undefined. Các giá trị như 0 vẫn
  // được giữ.
  const exchanges = report.by_exchange ?? {};
  // Toán tử ?? dùng [] khi report.per_symbol có giá trị null hoặc undefined. Các giá trị như 0 vẫn
  // được giữ.
  const rows = report.per_symbol ?? [];

  // Chuyển thống kê theo sàn thành dữ liệu cho biểu đồ.
  const chartData = Object.entries(exchanges).map(([exchange, row]) => ({
    exchange,
    strategy: row.strategy_median_return ?? null,
    benchmark: row.buy_hold_median_return ?? null,
  }));

  const [chartWidth, setChartWidth] = useState(0);
  const compact = chartWidth > 0 && chartWidth < Math.max(520, chartData.length * 82);
  const symbolsBeating = head?.pct_symbols_beating_buy_hold;
  const medianExcess = head?.median_paired_excess_return;
  const config = report.config;

  return (
    <>
      {/*
        THE HEADLINE. One sentence, first, because it is the answer.
      */}
      <section className="rounded-lg border border-hairline bg-surface p-4">
        <div className="section-head">
          <h2 className="section-title">
            {`${t("walkforward.headline", locale)} ${config?.symbols_tested ?? "—"} ${t("walkforward.symbols_on", locale)} ${config?.universe_size ?? "—"}`}
          </h2>
          {/* WHEN THE REPORT WAS PRODUCED.
              This is the report's freshness, and it is load-bearing: the
              report is produced by the nightly `walk-forward` cron job, so
              without this stamp a reader cannot tell whether the numbers
              in front of them are from last night or from a month ago. */}
          {report.generated_at ? (
            <span className="text-small text-muted">
              {t("walkforward.generated_at", locale)} {shortDate(report.generated_at)}
            </span>
          ) : null}
        </div>
        {isUsableNumber(medianExcess) && isUsableNumber(symbolsBeating) && (
          <p className="mt-3 max-w-4xl text-body text-ink">
            {t("walkforward.verdict_summary", locale)
              .replace("{excess}", formatPercent(medianExcess))
              .replace("{pct}", symbolsBeating.toFixed(1))}
          </p>
        )}
        {config && (
          <dl className="mt-4 grid grid-cols-2 gap-3 border-t border-hairline pt-4 sm:grid-cols-3 lg:grid-cols-6">
            {[
              ["walkforward.window_train_days", formatNumber(config.train_period_days, 0)],
              ["walkforward.window_test_days", formatNumber(config.test_period_days, 0)],
              ["walkforward.window_step_days", formatNumber(config.step_days, 0)],
              ["backtest.capital", formatNumber(config.initial_capital)],
              ["backtest.fee", formatPercent(config.transaction_fee)],
              ["backtest.slippage", formatPercent(config.slippage)],
            ].map(([label, value]) => (
              <div key={label}>
                <dt className="text-label text-muted">{t(label, locale)}</dt>
                <dd className="font-semibold tabular-nums">{value}</dd>
              </div>
            ))}
          </dl>
        )}
        {report.note ? (
          <p className="mt-3 max-w-4xl text-small text-muted">
            {(() => {
              // The caveat is stated in the reader's language. The server
              // may name the caveat with a key (a report produced after
              // the key was introduced carries one); an older report
              // does not, so the page falls back to the key it knows.
              const key = report.note_key ?? "walkforward.note_caveat";
              const translated = t(key, locale);
              return translated === key ? report.note : translated;
            })()}
          </p>
        ) : null}
      </section>

      <SamplingLogic report={report} />

      <ExcessReturnHistogram unit="symbol" values={rows.map((row) => row.paired_excess_median)} />

      <section>
        <div className="section-head">
          <h2 className="section-title">{t("walkforward.median_compare_title", locale)}</h2>
        </div>
        <div className="metric-grid grid-cols-2 md:grid-cols-4">
          <MetricCard
            label={t("walkforward.median_strategy", locale)}
            value={formatPercent(strat?.median_avg_test_return)}
          />
          <MetricCard
            label={t("walkforward.median_bh", locale)}
            value={formatPercent(bh?.median_avg_return)}
          />
          <MetricCard
            label={t("walkforward.median_sharpe_strategy", locale)}
            value={formatNumber(strat?.median_avg_test_sharpe)}
          />
          <MetricCard
            label={t("walkforward.median_sharpe_bh", locale)}
            value={formatNumber(bh?.median_sharpe)}
          />
        </div>
      </section>

      <section>
        <div className="metric-grid grid-cols-2 md:grid-cols-4">
          <MetricCard
            label={t("walkforward.pct_profitable_strategy", locale)}
            value={share(strat?.pct_symbols_profitable)}
          />
          <MetricCard
            label={t("walkforward.pct_profitable_bh", locale)}
            value={share(bh?.pct_symbols_profitable)}
          />
          <MetricCard
            label={t("walkforward.pct_windows_beating", locale)}
            value={share(head?.pct_windows_beating_buy_hold)}
          />
          <MetricCard
            label={t("walkforward.median_excess", locale)}
            value={formatPercent(head?.median_paired_excess_return)}
          />
        </div>
        <p className="mt-3 text-small text-muted">
          {t("walkforward.paired_note", locale).replace(
            "{windows}",
            String(head?.paired_windows ?? "—"),
          )}
        </p>
      </section>

      {/* By exchange. */}
      {chartData.length ? (
        <section>
          <div className="section-head">
            <h2 className="section-title">{t("walkforward.by_exchange", locale)}</h2>
          </div>
          <div className="mt-4">
            <ResponsiveContainer
              width="100%"
              height={compact ? chartData.length * 40 + 84 : 300}
              onResize={(width) => setChartWidth(width)}
            >
              <BarChart
                data={chartData}
                layout={compact ? "vertical" : "horizontal"}
                margin={{ top: 8, right: 12, bottom: 4 }}
              >
                <CartesianGrid stroke="hsl(var(--hairline))" vertical={compact} horizontal={!compact} />
                {compact ? (
                  <XAxis {...axisStyle} type="number" tickCount={4}
                    tickFormatter={(value: number) => formatPercent(value, 1)} />
                ) : (
                  <XAxis {...axisStyle} dataKey="exchange" height={40} interval={0} />
                )}
                {compact ? (
                  <YAxis {...axisStyle} type="category" dataKey="exchange" width={104} interval={0} />
                ) : (
                  <YAxis {...axisStyle} width={66} tickFormatter={(value: number) => formatPercent(value, 1)} />
                )}
                <Tooltip
                  cursor={{ fill: "hsl(var(--muted) / .09)" }}
                  contentStyle={tooltipStyle}
                  formatter={(value: number) => formatPercent(value)}
                />
                <Legend iconType="square" iconSize={10} wrapperStyle={{ fontSize: 13 }} />
                <ReferenceLine {...(compact ? { x: 0 } : { y: 0 })} stroke="hsl(var(--muted))" />
                <Bar
                  dataKey="strategy"
                  name={t("walkforward.series_strategy", locale)}
                  fill="hsl(var(--primary))"
                  isAnimationActive={false}
                  radius={compact ? [0, 3, 3, 0] : [3, 3, 0, 0]}
                />
                <Bar
                  dataKey="benchmark"
                  name={t("walkforward.series_bh", locale)}
                  fill="hsl(var(--muted))"
                  isAnimationActive={false}
                  radius={compact ? [0, 3, 3, 0] : [3, 3, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="mt-8 panel overflow-auto">
            <table className="table financial-table pinned">
              <thead>
                <tr>
                  {[
                    t("walkforward.col_exchange", locale),
                    t("walkforward.col_symbols", locale),
                    t("walkforward.col_median_strategy", locale),
                    t("walkforward.col_median_bh", locale),
                    t("walkforward.col_sharpe_strategy", locale),
                    t("walkforward.col_sharpe_bh", locale),
                    t("walkforward.col_pct_beating", locale),
                  ].map((col) => (
                    <th key={col}>{col}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {Object.entries(exchanges).map(([exchange, row]) => (
                  <tr key={exchange}>
                    <td className="font-mono">{exchange}</td>
                    <td className="font-mono tabular-nums">{row.symbols ?? "—"}</td>
                    <td className="font-mono tabular-nums">{formatPercent(row.strategy_median_return)}</td>
                    <td className="font-mono tabular-nums">{formatPercent(row.buy_hold_median_return)}</td>
                    <td className="font-mono tabular-nums">{formatNumber(row.strategy_median_sharpe)}</td>
                    <td className="font-mono tabular-nums">{formatNumber(row.buy_hold_median_sharpe)}</td>
                    <td>
                      {share(row.pct_symbols_beating_buy_hold)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}

      {/* Per symbol. */}
      <section>
        <div className="section-head">
          <h2 className="section-title">
            {`${t("walkforward.per_symbol", locale)} ${rows.length} ${t("walkforward.symbols_suffix", locale)}`}
          </h2>
        </div>
        <div className="mt-4 max-h-[560px] panel overflow-auto">
          <table className="table financial-table pinned">
            <thead className="sticky top-0 z-10">
              <tr>
                {[
                  t("walkforward.col_symbol", locale),
                  t("walkforward.col_exchange", locale),
                  t("walkforward.col_windows", locale),
                  t("walkforward.col_rr_strategy", locale),
                  t("walkforward.col_rr_bh", locale),
                  t("walkforward.col_sharpe_strategy", locale),
                  t("walkforward.col_sharpe_bh", locale),
                  t("walkforward.col_maxdd_strategy", locale),
                  t("walkforward.col_maxdd_bh", locale),
                  t("walkforward.col_beat", locale),
                ].map((col) => (
                  <th key={col}>{col}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.symbol}>
                  <td className="font-mono font-semibold">{row.symbol}</td>
                  <td className="font-mono text-muted">{row.exchange}</td>
                  <td className="font-mono tabular-nums text-muted">{row.passed_windows ?? "—"}</td>
                  <td className="font-mono tabular-nums">{formatPercent(row.avg_test_return)}</td>
                  <td className="font-mono tabular-nums">{formatPercent(row.buy_hold_return)}</td>
                  <td className="font-mono tabular-nums">{formatNumber(row.avg_test_sharpe)}</td>
                  <td className="font-mono tabular-nums">{formatNumber(row.buy_hold_sharpe)}</td>
                  <td className="font-mono tabular-nums text-muted">{formatPercent(row.avg_test_max_drawdown)}</td>
                  <td className="font-mono tabular-nums text-muted">{formatPercent(row.buy_hold_max_drawdown)}</td>
                  <td>
                    {row.beat_buy_hold == null ? (
                      <span className="text-muted">—</span>
                    ) : (
                      <Badge variant={row.beat_buy_hold ? "primary" : "negative"}>
                        {row.beat_buy_hold ? t("walkforward.yes", locale) : t("walkforward.no", locale)}
                      </Badge>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {report.errors && report.errors.length ? (
        <section>
          <div className="section-head">
            <h2 className="section-title">
              {`${t("walkforward.unmeasurable", locale)} ${report.errors.length}`}
            </h2>
          </div>
          <div className="mt-4 panel overflow-auto">
            <table className="table pinned">
              <thead>
                <tr>
                  <th>{t("walkforward.col_symbol", locale)}</th>
                  <th>{t("walkforward.reason", locale)}</th>
                </tr>
              </thead>
              <tbody>
                {report.errors.map((err) => (
                  <tr key={err.symbol}>
                    <td className="font-mono">{err.symbol}</td>
                    <td className="text-muted">{err.error}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}
    </>
  );
}
