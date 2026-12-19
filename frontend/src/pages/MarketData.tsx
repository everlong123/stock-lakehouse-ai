import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { marketFilters, withMarketFilter } from "@/utils/marketFilters";
import { useQuery } from "@tanstack/react-query";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { axisNumber, axisStyle, tooltipStyle } from "@/components/charts/chartStyles";
import { PriceMovement } from "@/components/common/PriceMovement";
import { Details } from "@/components/common/Details";
import { Download, X } from "lucide-react";
import { useMarket } from "@/hooks/useMarket";
import { useStocks } from "@/hooks/useStocks";
import { csvUrl, fetchCompare, fetchStats } from "@/api/stocks";
import { CandlestickChart } from "@/components/charts/CandlestickChart";
import { VolumeChart } from "@/components/charts/DashboardCharts";
import { EmptyState } from "@/components/common/EmptyState";
import { SymbolUniverse } from "@/components/market/SymbolUniverse";
import { ErrorState } from "@/components/common/ErrorState";
import { Loading } from "@/components/common/Loading";
import { PageHeader } from "@/components/common/PageHeader";
import { ChartTimeControls } from "@/components/common/ChartTimeControls";
import { ChartViewToggle, type ChartView } from "@/components/common/ChartViewToggle";
import { DataTable, sortRows, type Column, type SortState } from "@/components/common/DataTable";
import { KeyStatistics, type KeyStat } from "@/components/common/KeyStatistics";
import type { TimeRange } from "@/components/common/TimeRangeSelector";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { errorMessage } from "@/api/client";
import { useI18n, t } from "@/lib/i18n";
import {
  changeClass,
  formatNumber,
  formatPercent,
  formatSignedPercent,
  formatPrice,
  formatVolume,
  isUsableNumber,
  rangeStartDate,
  tradingDay,
} from "@/utils/format";
import { resampleSolidBars, barPeriodLabel, type BarInterval, type SolidBar } from "@/utils/resample";
import { cn } from "@/lib/utils";

/**
 * How many days of history the "statistics" and "comparison" panels use.
 *
 * WHY THESE ARE DAYS AND NOT BARS: a year of *trading* is ~250 sessions,
 * but a year of *calendar* days is 365 — and the comparison window has to
 * be expressed in calendar days so that every ticker is cut at the same
 * moment. 365 days ≈ one trading year, which is the window a person
 * actually means by "over the last year".
 */
const WINDOW_DAYS: Record<Exclude<TimeRange, "ALL">, number> = {
  "1M": 31,
  "3M": 92,
  "6M": 183,
  "1Y": 366,
};

const COMPARE_COLORS = [
  "hsl(var(--primary))",
  "hsl(var(--chart-violet))",
  "hsl(var(--muted))",
  "hsl(var(--ink))",
  "hsl(var(--chart-amber))",
];

/**
 * MARKET DATA — the lakehouse exploration workbench.
 *
 * WHY THIS PAGE IS NOT THE DASHBOARD
 * ---------------------------------
 * The dashboard answers "how is my symbol doing right now" — one symbol,
 * a summary, a recent chart. This page answers a different question:
 * "what does the stored data actually contain, and how do these tickers
 * compare against each other".
 *
 * So the two pages do different jobs:
 *
 *   Dashboard  ->  one symbol, live summary, charts, model/backtest context
 *   Market Data ->  the RAW lakehouse: full history, statistical profile,
 *                  cross-ticker comparison, the complete session table
 *
 * Concretely, this page has four things the dashboard does not:
 *
 *   1. A TIME WINDOW + GRANULARITY control. The dashboard's 3M/1W default
 *      hides two thirds of the stored history. Here the whole archive is
 *      reachable, and the window follows the range selector.
 *
 *   2. A STATISTICAL PROFILE computed by the backend from the stored
 *      closes: annualised volatility, maximum drawdown, up/down days,
 *      average volume. These describe what the price DID — a candle chart
 *      cannot.
 *
 *   3. A CROSS-TICKER COMPARISON on a common scale. Every series is
 *      rebased to 100 at the window's first bar, because AAPL near 340 and
 *      FPT near 51,000 cannot share an axis. One chart, several tickers,
 *      directly comparable.
 *
 *   4. The COMPLETE session table with every bar, sortable, plus a real
 *      CSV export of exactly what is on screen.
 *
 * WHY NOTHING HERE IS INVENTED
 * ----------------------------
 * Every figure comes from the lakehouse through the API. The statistics
 * are computed by `backend/app/api/v1/endpoints/stocks.py` from the stored
 * closes, the comparison is rebased from those same closes, and the table
 * is the stored rows. Nothing is smoothed, extrapolated, or filled in.
 */
// Trang xem lịch sử giá cho mã đang chọn và khoảng thời gian người dùng yêu cầu.
export function MarketDataPage() {
  // Lấy mã đang chọn, chu kỳ dữ liệu và ngôn ngữ hiển thị.
  const { symbol: activeSymbol, interval, isAvailable, isUnpublished, loading, unavailable } = useMarket();
  const { locale } = useI18n();

  const [params, setParams] = useSearchParams();
  const { range, barInterval } = marketFilters(params);
  function setFilter(key: "range" | "bar", value: string) {
    setParams(withMarketFilter(params, key, value), { replace: true });
  }
  // Line or candles.
  const [view, setView] = useState<ChartView>("line");
  // The tickers being compared on the common-scale chart.
  const [requestedSymbols, setCompareSymbols] = useState<string[]>([
    "AAPL", "MSFT", "FPT",
  ]);
  const compareSymbols = requestedSymbols.filter(isAvailable);
  const [compareInput, setCompareInput] = useState("");
  // The session table's sort order. Newest session first is the default,
  // because that is what a reader opening an archive wants to see.
  const [sort, setSort] = useState<SortState<string>>({ key: "timestamp", direction: "desc" });

  // The window in calendar days. "ALL" means the entire stored history.
  // Quy đổi khoảng chọn sang số ngày; null biểu thị toàn bộ lịch sử.
  const windowDays = range === "ALL" ? null : WINDOW_DAYS[range];

  // The window, expressed as a START DATE for the server.
  //
  // WHY THE WINDOW IS APPLIED SERVER-SIDE
  // -------------------------------------
  // The stored history of a ten-year daily ticker is ~121 monthly
  // parquet partitions. Asking the backend for "the last year" lets it
  // download ~12 of them instead of all 121, so the page opens in a
  // fraction of the time.
  //
  // The anchor is the newest stored bar, which the backend returns as
  // `latest.timestamp`. It is not known before the first request, so the
  // first request asks for the window measured from TODAY and the
  // second - triggered by the anchor arriving - asks for the exact
  // window. Both are real requests for real stored rows.
  // Dùng phiên mới nhất làm mốc tính ngày bắt đầu gửi lên máy chủ.
  const [anchorTs, setAnchorTs] = useState<number | null>(null);
  // useMemo giữ lại kết quả tính startDate giữa các lần hiển thị khi các giá trị phụ thuộc còn như cũ.
  const startDate = useMemo(
    () => rangeStartDate(range, anchorTs),
    [range, anchorTs],
  );

  // Tải các phiên giao dịch của mã theo khoảng thời gian.
  const query = useStocks(activeSymbol, interval, startDate);

  // useEffect chạy phần xử lý sau khi React cập nhật giao diện. Mảng phụ thuộc ở cuối quyết định khi
  // nào hiệu ứng cần chạy lại.
  useEffect(() => {
    const latest = query.data?.latest?.timestamp;
    if (!latest) return;
    const parsed = Date.parse(latest);
    if (!Number.isNaN(parsed)) setAnchorTs(parsed);
  }, [query.data?.latest?.timestamp]);

  // Statistics for the focused symbol, over the same window.
  // Tải thống kê của mã đang xem.
  const statsQuery = useQuery({
    queryKey: ["stock-stats", activeSymbol, windowDays ?? "all"],
    queryFn: () => fetchStats(activeSymbol, windowDays ?? 3650),
    retry: 1,
    staleTime: 60_000,
  });

  // Cross-ticker comparison over the same window.
  // Tải dữ liệu các mã được chọn để so sánh.
  const compareQuery = useQuery({
    queryKey: ["stock-compare", compareSymbols.join(","), windowDays ?? "all"],
    queryFn: () => fetchCompare(compareSymbols, windowDays ?? 3650),
    retry: 1,
    staleTime: 60_000,
    enabled: compareSymbols.length > 0,
  });

  // ────────────────────────────────────────────────────────────────────
  // All the derived data is computed BEFORE the early returns below.
  //
  // WHY: React requires the same number of hooks on every render. A
  // `useMemo` placed after an `if (query.isLoading) return <Loading />`
  // would mean the loading render calls fewer hooks than the loaded
  // render, and React throws "Rendered more hooks than during the
  // previous render". The Dashboard page carries the same warning in a
  // comment; this file follows it.
  // ────────────────────────────────────────────────────────────────────

  // Toán tử ?? dùng [] khi query.data?.rows có giá trị null hoặc undefined. Các giá trị như 0 vẫn được
  // giữ.
  const rows = query.data?.rows ?? [];

  // ────────────────────────────────────────────────────────────────────
  // The session table's columns.
  //
  // WHY THE TABLE IS DEFINED AS DATA: the page needs the same column set
  // for rendering AND for sorting, and a table that renders one shape and
  // sorts another is a table that sorts the wrong thing. One definition
  // feeds both.
  //
  // WHY IT IS A MEMO: the columns close over the locale, and rebuilding
  // them on every render would invalidate the sorted-rows memo below.
  // ────────────────────────────────────────────────────────────────────
  type SessionRow = (typeof rows)[number];

  // Định nghĩa cột dùng chung cho hiển thị và sắp xếp bảng.
  const COLUMNS = useMemo<Column<SessionRow>[]>(
    () => [
      {
        key: "timestamp",
        label: t("market.col_time", locale),
        sortValue: (row) => Date.parse(row.timestamp),
        render: (row) => (
          <span className="font-mono whitespace-nowrap text-muted">
            {tradingDay(row.timestamp)}
          </span>
        ),
      },
      {
        key: "open",
        label: t("market.col_open", locale),
        align: "right",
        sortValue: (row) => (isUsableNumber(row.open) ? row.open : null),
        render: (row) => (
          <span className="font-mono tabular-nums">{formatNumber(row.open)}</span>
        ),
      },
      {
        key: "high",
        label: t("market.col_high", locale),
        align: "right",
        sortValue: (row) => (isUsableNumber(row.high) ? row.high : null),
        render: (row) => (
          <span className="font-mono tabular-nums">{formatNumber(row.high)}</span>
        ),
      },
      {
        key: "low",
        label: t("market.col_low", locale),
        align: "right",
        sortValue: (row) => (isUsableNumber(row.low) ? row.low : null),
        render: (row) => (
          <span className="font-mono tabular-nums">{formatNumber(row.low)}</span>
        ),
      },
      {
        key: "close",
        label: t("market.col_close", locale),
        align: "right",
        sortValue: (row) => (isUsableNumber(row.close) ? row.close : null),
        render: (row) => (
          <span className="font-mono font-semibold tabular-nums text-ink">
            {formatNumber(row.close)}
          </span>
        ),
      },
      {
        key: "volume",
        label: t("market.col_volume", locale),
        align: "right",
        sortValue: (row) => (isUsableNumber(row.volume) ? row.volume : null),
        render: (row) => (
          <span className="font-mono tabular-nums text-muted">
            {formatVolume(row.volume)}
          </span>
        ),
      },
    ],
    [locale],
  );

  // The window, applied to the stored rows.
  // The rows arrive ascending; the window keeps the tail.
  // Giữ lại các phiên nằm trong khoảng thời gian đã chọn.
  const windowedRows = useMemo(() => {
    if (windowDays === null || !rows.length) return rows;
    const anchor = Date.parse(rows[rows.length - 1].timestamp);
    if (Number.isNaN(anchor)) return rows;
    const cutoff = anchor - windowDays * 86_400_000;
    return rows.filter((r) => Date.parse(r.timestamp) >= cutoff);
  }, [rows, windowDays]);

  // Fold to the requested granularity. Solid bars only — a bar with a null
  // price cannot be drawn, and drawing a gap would misrepresent the series.
  // Lọc phiên có giá hợp lệ và gộp theo độ phân giải biểu đồ.
  const chartBars = useMemo<SolidBar[]>(() => {
    const solid = windowedRows.filter(
      (r): r is typeof r & { open: number; high: number; low: number; close: number } =>
        isUsableNumber(r.open) &&
        isUsableNumber(r.high) &&
        isUsableNumber(r.low) &&
        isUsableNumber(r.close),
    );
    return resampleSolidBars(solid, barInterval);
  }, [windowedRows, barInterval]);

  // Ghép ngày giao dịch của các mã lên một trục thời gian chung.
  const compareChart = useMemo(() => {
    const series = compareQuery.data?.series ?? [];
    if (!series.length) return [];

    const days = new Set<string>();
    for (const s of series) {
      for (const p of s.points) days.add(p.timestamp.slice(0, 10));
    }
    const axis = Array.from(days).sort();

    // Keep unobserved trading dates empty, including before the first quote.
    const observations = series.map(s => ({
      symbol: s.symbol,
      byDay: new Map(s.points.map(p => [p.timestamp.slice(0, 10), p.rebased])),
    }));
    return axis.map(day => {
      const row: Record<string, number | string | null> = { day };
      for (const s of observations) row[s.symbol] = s.byDay.get(day) ?? null;
      return row;
    });
  }, [compareQuery.data]);

  // ────────────────────────────────────────────────────────────────────
  // The session table's rows, in the reader's chosen order.
  // ────────────────────────────────────────────────────────────────────
  // Sắp xếp các phiên theo cột và chiều đang chọn.
  const sortedRows = useMemo(
    () => sortRows(windowedRows, COLUMNS, sort),
    [windowedRows, COLUMNS, sort],
  );

  const catalog = <SymbolUniverse />;

  if (query.isLoading) {
    return (
      <div className="space-y-6">
        {catalog}
        <Loading />
      </div>
    );
  }
  if (query.isError)
    return (
      <div className="space-y-6">
        {catalog}
        <ErrorState
          message={errorMessage(query.error, t("dashboard.err_connect", locale))}
          onRetry={() => query.refetch()}
        />
      </div>
    );

  if (!rows.length)
    return (
      <div className="space-y-6">
        {catalog}
        <EmptyState
          message={`${t("market.empty", locale)} ${activeSymbol}.`}
          hint={locale === "vi" ? "Chọn mã khác trong danh sách." : "Select another symbol from the list."}
        />
      </div>
    );

  const latest = query.data?.latest;
  const currency = latest?.currency ?? null;

  // Bật hoặc bỏ một mã trong danh sách so sánh.
  const toggleCompare = (symbol: string) => {
    setCompareSymbols((current) =>
      current.includes(symbol)
        ? current.filter((s) => s !== symbol)
        : [...current, symbol].slice(0, 5),
    );
  };

  // Thêm mã nhập vào danh sách so sánh sau khi chuẩn hóa.
  const candidate = compareInput.trim().toUpperCase();
  const compareIssue = !candidate || isAvailable(candidate) ? "" : loading ? "…"
    : unavailable ? (locale === "vi" ? "Chưa tải được danh sách mã." : "Symbol list unavailable.")
    : isUnpublished(candidate) ? (locale === "vi" ? "Mã này chưa được công bố." : "Unpublished symbol.")
    : (locale === "vi" ? "Nhập mã có trong danh mục." : "Enter a listed symbol.");
  const addCompare = () => {
    const symbol = compareInput.trim().toUpperCase();
    if (!isAvailable(symbol) || compareSymbols.length >= 5) return;
    setCompareSymbols((current) =>
      current.includes(symbol) ? current : [...current.filter(isAvailable), symbol].slice(0, 5),
    );
    setCompareInput("");
  };

  const stats = statsQuery.data;

  // The statistics panel's rows.
  const statRows: KeyStat[] = stats
    ? [
        {
          label: t("market.stat_return", locale),
          value: formatSignedPercent(stats.total_return_pct / 100),
          tone: stats.total_return_pct / 100,
        },
        {
          label: t("market.stat_volatility", locale),
          value: formatPercent(stats.volatility_pct === null ? null : stats.volatility_pct / 100),
        },
        {
          label: t("market.stat_drawdown", locale),
          value: formatPercent(stats.max_drawdown_pct / 100),
        },
        {
          label: t("market.stat_high", locale),
          value: formatPrice(stats.high, stats.currency),
        },
        {
          label: t("market.stat_low", locale),
          value: formatPrice(stats.low, stats.currency),
        },
        {
          label: t("market.stat_sessions", locale),
          value: stats.sessions.toLocaleString("en-US"),
        },
        {
          label: t("market.stat_up_days", locale),
          value: stats.up_days.toLocaleString("en-US"),
          direction: "up",
        },
        {
          label: t("market.stat_down_days", locale),
          value: stats.down_days.toLocaleString("en-US"),
          direction: "down",
        },
        {
          label: t("market.stat_avg_volume", locale),
          value: formatVolume(stats.avg_volume),
        },
        {
          label: t("market.stat_total_volume", locale),
          value: formatVolume(stats.total_volume),
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      {/*
        ── The page header ───────────────────────────────────────────
        The symbol and the export action. The title stays a title; the
        symbol lives beside it because that is the thing the page is
        actually about.
      */}

      <PageHeader
        section={t("nav.data", locale)}
        title={t("market.title", locale)}

        aside={
          <>
            <span className="rounded border border-hairline bg-surface-2 px-2 py-1 font-mono text-small font-semibold text-ink">
              {activeSymbol}
            </span>
            <a className="btn btn-outline btn-sm" href={csvUrl(activeSymbol, interval)}>
                <Download size={13} />
                {t("market.csv", locale)}
              </a>
          </>
        }
      />

      {latest?.data_status === "stale" ? (
        <p role="status" className="border-l-2 border-negative pl-3 text-small text-negative">
          {locale === "vi"
            ? `Dữ liệu lịch sử chưa được cập nhật. Phiên cuối: ${latest.latest_session ?? latest.timestamp.slice(0, 10)}. Cần kiểm tra nguồn hoặc trạng thái giao dịch của mã này.`
            : `Historical data has not been updated. Latest session: ${latest.latest_session ?? latest.timestamp.slice(0, 10)}. Check the data source or listing status.`}
        </p>
      ) : null}

      {/*
        ── The controls ────────────────────────────────────────────────
        The window and the granularity are the two axes a reader needs,
        and they are independent: "one month of daily bars" and "ten years
        of monthly bars" are different requests. Both live in the header
        of the data section so the chart below always shows what the
        controls say it shows.
      */}
      <section className="panel p-3 sm:p-5">
        <div className="mb-1"><PriceMovement points={windowedRows} /></div>
        <ChartTimeControls
          barInterval={barInterval}
          onBarIntervalChange={(value) => setFilter("bar", value)}
          range={range}
          onRangeChange={(value) => setFilter("range", value)}
          dailyPoints={windowedRows}
          barCount={chartBars.length}
        >
          <ChartViewToggle value={view} onChange={setView} />
        </ChartTimeControls>

        <div className="pt-4">
          {view === "candle" ? (
            chartBars.length ? (
              <CandlestickChart
                points={chartBars}
                height={360}
                currency={currency}
                barInterval={barInterval}
              />
            ) : (
              <EmptyState message={t("dashboard.empty_candle", locale)} />
            )
          ) : chartBars.length ? (
            <PriceLine points={chartBars} currency={currency} barInterval={barInterval} />
          ) : (
            <EmptyState message={t("dashboard.empty_candle", locale)} />
          )}
        </div>
      </section>

      <div className="panel px-3 sm:px-5">
      <Details defaultOpen title={t("dashboard.volume_title", locale)}>
        <div className="h-48 pt-4">
          <VolumeChart data={chartBars} barInterval={barInterval} />
        </div>
      </Details>
      <Details title={t("market.stats_title", locale)}>
        <section>
          {statsQuery.isLoading ? (
            <>
              <div className="section-head">
                <h2 className="section-title">{t("market.stats_title", locale)}</h2>
              </div>
              <Loading variant="skeleton" className="pt-4" />
            </>
          ) : statsQuery.isError ? (
            <>
              <div className="section-head">
                <h2 className="section-title">{t("market.stats_title", locale)}</h2>
              </div>
              <EmptyState
                className="mt-4"
                message={t("market.stats_empty", locale)}
                hint={errorMessage(statsQuery.error, "")}
              />
            </>
          ) : stats ? (
            <>
              <KeyStatistics
                title={t("market.stats_title", locale)}
                stats={statRows}
              />
              <p className="mt-3 font-mono text-label uppercase text-muted">
                {tradingDay(stats.window_start)} → {tradingDay(stats.window_end)}
                {" · "}
                {stats.currency}
              </p>
            </>
          ) : null}
        </section>
      </Details>
      <Details title={t("market.compare_title", locale)}>
        <section>
          <div className="section-head">
            <div>
              <p className="section-sub">{t("market.compare_sub", locale)}</p>
            </div>
          </div>

          {/* Ticker picker: the chips ARE the legend, so the reader can
              see which line is which without hovering the chart. */}
          <div className="mt-4 flex flex-wrap items-center gap-2">
            {compareSymbols.map((symbol, index) => (
              <button
                key={symbol}
                type="button"
                onClick={() => toggleCompare(symbol)}
                className="inline-flex items-center gap-2 rounded border border-hairline bg-surface px-2 py-1 font-mono text-label font-medium uppercase text-ink transition-colors hover:bg-surface-2"
                title={locale === "vi" ? `Bỏ ${symbol} khỏi so sánh` : `Remove ${symbol} from comparison`}
              >
                <span
                  aria-hidden="true"
                  className="h-2 w-2 shrink-0 rounded-full"
                  style={{ backgroundColor: COMPARE_COLORS[index % COMPARE_COLORS.length] }}
                />
                {symbol}
                <X size={11} className="text-muted" />
              </button>
            ))}
            <div className="flex flex-wrap items-center gap-2">
              <Input
                value={compareInput}
                onChange={(e) => setCompareInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    addCompare();
                  }
                }}
                placeholder={t("market.compare_add", locale)}
                className="h-8 w-28 font-mono text-label"
                aria-label={t("market.compare_add", locale)}
              />
              <Button variant="outline" size="sm" disabled={!candidate || !!compareIssue || compareSymbols.length >= 5} onClick={addCompare}>
                {t("market.compare_add_short", locale)}
              </Button>
              {compareIssue && <span role="status" className="text-small text-muted">{compareIssue}</span>}
            </div>
          </div>

          <div className="mt-4 h-72">
            {compareQuery.isLoading ? (
              <Loading variant="skeleton" />
            ) : compareQuery.isError ? (
              <ErrorState message={errorMessage(compareQuery.error, t("market.compare_empty", locale))} />
            ) : compareChart.length ? (
              <ResponsiveContainer>
                <LineChart data={compareChart} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
                  <CartesianGrid stroke="hsl(var(--hairline))" vertical={false} />
                  <XAxis
                    dataKey="day"
                    tickFormatter={tradingDay}
                    minTickGap={20}
                    {...axisStyle}
                  />
                  <YAxis
                    {...axisStyle}
                    domain={["auto", "auto"]}
                    width={56}
                    tickFormatter={axisNumber}
                  />
                  <Tooltip
                    contentStyle={tooltipStyle}
                    labelStyle={{ color: "hsl(var(--muted))", fontSize: 12 }}
                    formatter={(v: number, name: string) => [
                      `${v.toFixed(1)} (${formatSignedPercent((v - 100) / 100)})`,
                      name,
                    ]}
                  />
                  {compareSymbols.map((symbol, index) => (
                    <Line
                      key={symbol}
                      type="monotone"
                      dataKey={symbol}
                      stroke={COMPARE_COLORS[index % COMPARE_COLORS.length]}
                      strokeWidth={symbol === activeSymbol ? 2 : 1.25}
                      dot={false}
                      isAnimationActive={false}
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <EmptyState message={t("market.compare_empty", locale)} />
            )}
          </div>

          {/* The ranked returns: a comparison chart without the numbers
              next to it is only half the answer. */}
          {compareQuery.data?.series?.length ? (
            <div className="overflow-x-auto"><table className="table financial-table pinned mt-4">
              <thead>
                <tr>
                  <th>{t("market.compare_col_symbol", locale)}</th>
                  <th className="text-right">{t("market.compare_col_base", locale)}</th>
                  <th className="text-right">{t("market.compare_col_return", locale)}</th>
                </tr>
              </thead>
              <tbody>
                {compareQuery.data.series.map((series) => (
                  <tr key={series.symbol}>
                    <td className="font-mono font-semibold text-ink">{series.symbol}</td>
                    <td className="text-right tabular-nums text-muted">
                      {formatPrice(series.base_close, series.currency)}
                    </td>
                    <td
                      className={cn(
                        "text-right font-semibold tabular-nums",
                        changeClass(series.return_pct / 100),
                      )}
                    >
                      {series.return_pct >= 0 ? "+" : ""}
                      {series.return_pct.toFixed(2)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table></div>
          ) : null}
        </section>
      </Details>

      {/*
        ── The complete session table ─────────────────────────────────
        Every bar in the window, sortable, with a sticky header. This is
        the page's reason to exist: the dashboard shows a summary of the
        latest session, this shows the archive.
      */}
      <Details defaultOpen title={t("market.table_title", locale)}>
        <div className="section-head">
          <div>
            <p className="section-sub">
              {windowedRows.length.toLocaleString("en-US")} {locale === "vi" ? "phiên trong khoảng đã chọn" : "sessions in range"}
            </p>
          </div>
          <span className="font-mono text-label uppercase text-muted">
            {activeSymbol} · {interval}{currency && " · " + currency}
          </span>
        </div>
        <div className="mt-4">
          <DataTable
            columns={COLUMNS}
            rows={sortedRows}
            sort={sort}
            onSortChange={setSort}
            rowKey={(row) => row.timestamp}
            emptyMessage={
              locale === "vi"
                ? "Không có phiên nào trong khoảng xem này."
                : "No sessions in this range."
            }
            maxHeight="max-h-[520px]"
          />
        </div>
      </Details>
      </div>
      {catalog}
    </div>
  );
}

/**
 * The line view of the price chart.
 *
 * WHY IT IS ITS OWN COMPONENT: the candlestick chart is hand-drawn SVG
 * while this one uses recharts, and the page chooses between them. Keeping
 * them apart means neither pays for the other's code path.
 */
// React dùng phần JSX trả về để dựng giao diện của PriceLine. Phần tử ngoài cùng ở nhánh này là <div>.
function PriceLine({
  points,
  currency,
  barInterval,
}: {
  points: SolidBar[];
  currency?: string | null;
  barInterval: BarInterval;
}) {
  const { locale } = useI18n();
  // useRef giữ box qua nhiều lần hiển thị. Đọc hoặc gán .current để lấy hoặc đổi giá trị đang giữ.
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  const height = 360;
  const data = useMemo(
    () => points.map((p) => ({ timestamp: p.timestamp, price: p.close })),
    [points],
  );

  useLayoutEffect(() => {
    const node = box.current;
    if (!node) return;
    // Đọc chiều rộng thật của khung biểu đồ trên trang rồi lưu lại để tính vị trí các điểm.
    const measure = () => setWidth(Math.floor(node.getBoundingClientRect().width));
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(node);
    return () => observer.disconnect();
  }, [data.length]);

  if (!data.length) return null;

  return (
    <div ref={box} className="w-full" style={{ height }}>
      {width > 0 ? (
        <LineChart width={width} height={height} data={data} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
          <CartesianGrid stroke="hsl(var(--hairline))" vertical={false} />
          <XAxis
            dataKey="timestamp"
            tickFormatter={tradingDay}
            minTickGap={20}
            {...axisStyle}
          />
          <YAxis
            {...axisStyle}
            domain={["auto", "auto"]}
            width={64}
            tickFormatter={axisNumber}
          />
          <Tooltip
            contentStyle={tooltipStyle}
            labelStyle={{ color: "hsl(var(--muted))", fontSize: 12 }}
            formatter={(v: number) => [
              formatPrice(v, currency),
              locale === "vi" ? "Giá đóng cửa" : "Close",
            ]}
            labelFormatter={(v) => barPeriodLabel(String(v), barInterval, locale)}
          />
          <Line
            type="monotone"
            dataKey="price"
            stroke="hsl(var(--primary))"
            strokeWidth={1.75}
            dot={data.length === 1}
            activeDot={{ r: 3, fill: "hsl(var(--primary))" }}
            isAnimationActive={false}
          />
        </LineChart>
      ) : null}
    </div>
  );
}
