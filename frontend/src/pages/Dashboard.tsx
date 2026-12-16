import { Details } from "@/components/common/Details";
import { PriceMovement } from "@/components/common/PriceMovement";
import { Link } from "react-router-dom";
import { GoldContext } from "@/components/forecasting/GoldContext";
import { useQuery } from "@tanstack/react-query";
import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import { fetchDashboard } from "@/api/agent";
import { fetchIndicators } from "@/api/indicators";
import { fetchPublishedForecasts } from "@/api/forecasting";
import { fetchStats } from "@/api/stocks";
import { errorMessage } from "@/api/client";
import { EmptyState } from "@/components/common/EmptyState";
import { ErrorState } from "@/components/common/ErrorState";
import { Loading } from "@/components/common/Loading";
import { ChartTimeControls } from "@/components/common/ChartTimeControls";
import { ChartViewToggle, type ChartView } from "@/components/common/ChartViewToggle";
import { KeyStatistics, type KeyStat } from "@/components/common/KeyStatistics";
import { QuoteHeader } from "@/components/common/QuoteHeader";
import { SubTabs } from "@/components/common/SubTabs";
import type { TimeRange } from "@/components/common/TimeRangeSelector";
import { LakehouseWatchlist } from "@/components/dashboard/LakehouseWatchlist";
import { MetricCard } from "@/components/dashboard/MetricCard";
import { NextSessionCard, type NextSessionForecast } from "@/components/dashboard/NextSessionCard";
import { ForecastVerification } from "@/components/forecasting/ForecastVerification";
import { RecentActivity } from "@/components/dashboard/RecentActivity";
import { useMarket } from "@/hooks/useMarket";
import { useI18n, t } from "@/lib/i18n";
import { OHLCVPoint } from "@/types/stock";
import {
  applyTimeRange,
  formatNumber,
  formatSignedPercent,
  formatPrice,
  formatVolume,
  isUsableNumber,
  rangeStartDate,
  toFinite,
} from "@/utils/format";
import { resampleSolidBars, type BarInterval, type SolidBar } from "@/utils/resample";

/**
 * The overview price chart is loaded asynchronously.
 *
 * WHY: `recharts` is 407 kB raw / 110 kB gzipped - heavier than React, the
 * router and the query client combined. Importing it directly meant the
 * browser could not paint the metric row until all of it had been
 * downloaded and parsed.
 *
 * With `React.lazy` the shell paints first and the charts fill in a frame
 * later, behind a skeleton. The library itself is downloaded once and
 * cached by the browser, so this costs nothing on the second visit.
 */
// lazy trì hoãn việc nạp mã của PriceAreaChart cho tới khi React cần hiển thị thành phần này.
const PriceAreaChart = lazy(() =>
  import("@/components/charts/DashboardCharts").then((m) => ({ default: m.PriceAreaChart })),
);

/**
 * The candle view of the dashboard chart.
 *
 * WHY IT IS A SEPARATE LAZY COMPONENT: the candlestick chart is hand-drawn
 * SVG, so it costs no charting library at all — but it is only needed when
 * the reader switches to it, so it is loaded on demand like the others.
 */
const CandlestickPanel = lazy(() =>
  import("@/components/charts/CandlestickChart").then((m) => ({ default: m.CandlestickChart })),
);

const VolumePanel = lazy(() =>
  import("@/components/charts/DashboardCharts").then((m) => ({ default: m.VolumeChart })),
);

const PriceChartWithOverlays = lazy(() =>
  import("@/components/charts/PriceChart").then((m) => ({ default: m.PriceChart })),
);

const IndicatorChart = lazy(() =>
  import("@/components/charts/IndicatorChart").then((m) => ({ default: m.IndicatorChart })),
);

const PublishedForecastComparison = lazy(() =>
  import("@/components/forecasting/PublishedForecastComparison").then((m) => ({
    default: m.PublishedForecastComparison,
  })),
);

/** Which reading of the symbol the reader is looking at. */
// Dấu | liệt kê các giá trị hợp lệ của ViewId. Mỗi lần dùng chỉ chọn một giá trị trong danh sách.
type ViewId = "overview" | "analysis" | "forecast" | "activity";

// ─────────────────────────────────────────────────────────────────────────────

// Trang tổng quan của mã đang chọn. Khoảng thời gian và loại biểu đồ quyết định cách trình bày chuỗi
// giá.
export function DashboardPage() {
  // Lấy mã chứng khoán và ngôn ngữ đang chọn.
  const { symbol } = useMarket();
  const { locale } = useI18n();
  // Lưu khoảng thời gian, độ phân giải và dạng biểu đồ.
  const [range, setRange] = useState<TimeRange>("3M");
  // Granularity of the drawn bars. The lakehouse only stores daily bars, so
  // the weekly and monthly series are folded from the daily ones on the
  // client - see `utils/resample`.
  // useState trả về một cặp. barInterval là giá trị của lần hiển thị hiện tại, setBarInterval yêu cầu
  // React cập nhật giá trị và vẽ lại giao diện.
  const [barInterval, setBarInterval] = useState<BarInterval>("1d");
  // Line or candles. Both read the same bars; they answer different
  // questions, so the reader picks.
  const [view, setView] = useState<ChartView>("line");
  // The sub-tab. A quote page on a big finance site splits one symbol into
  // several readings; here the split is "what it did" / "what it looks
  // like" / "what is expected" / "what has actually run".
  const [tab, setTab] = useState<ViewId>("overview");

  // The window, applied SERVER-SIDE.
  //
  // WHY: the stored history of a ten-year daily ticker is ~121 monthly
  // parquet partitions. Asking the backend for the last three months
  // lets it download three of them instead of all 121 - the page opens
  // in a fraction of the time, and the response shrinks with it.
  //
  // The anchor is the newest stored bar, which is not known before the
  // first request, so the first request measures the window from now
  // and the second - triggered by the anchor arriving - asks for the
  // exact window.
  // Dùng phiên mới nhất làm mốc tính ngày bắt đầu truy vấn.
  const [anchorMs, setAnchorMs] = useState<number | null>(null);
  // useMemo giữ lại kết quả tính startDate giữa các lần hiển thị khi các giá trị phụ thuộc còn như cũ.
  const startDate = useMemo(() => rangeStartDate(range, anchorMs), [range, anchorMs]);

  // Tải dữ liệu của mã theo khoảng thời gian đã chọn.
  const query = useQuery({
    queryKey: ["dashboard", symbol, startDate ?? "all"],
    queryFn: () => fetchDashboard(symbol, startDate),
    retry: 1,
  });

  /**
   * The year's statistics, for the key-statistics panel.
   *
   * WHY A SECOND REQUEST AND NOT THE CANDLE WINDOW: the 52-week high and
   * low cannot be read from a three-month window, and the window the
   * reader picked is a chart setting, not a fact about the instrument.
   * The backend computes the extremes where the data already is, so this
   * is one cheap request that never changes with the chart's range.
   */
  // Tải thống kê bổ sung cho trang tổng quan.
  const statsQuery = useQuery({
    queryKey: ["stock-stats", symbol, 365],
    queryFn: () => fetchStats(symbol, 365),
    retry: 1,
    staleTime: 60_000,
  });

  // useEffect chạy phần xử lý sau khi React cập nhật giao diện. Mảng phụ thuộc ở cuối quyết định khi
  // nào hiệu ứng cần chạy lại.
  useEffect(() => {
    const candles = (query.data?.candles as { timestamp?: string }[] | undefined) ?? [];
    const last = candles[candles.length - 1];
    if (!last?.timestamp) return;
    const parsed = Date.parse(last.timestamp);
    if (!Number.isNaN(parsed)) setAnchorMs(parsed);
  }, [query.data?.candles]);

  // Sanitize the series once, up front.
  //
  // WHY: the old code did `candles.at(-1)?.close ?? current_price ?? 0` and
  // `candles.at(-2)?.close ?? lastClose`. `??` only covers null/undefined, so a
  // single NaN close propagated straight into `changePct` — and because the
  // guard was `prevClose ? ... : 0`, a truthy NaN passed it and produced
  // `changePct = NaN`, which rendered as the literal string "NaN%".
  //
  // WHY this is a useMemo placed BEFORE the early returns: hooks must run in
  // the same order on every render, so a `useMemo` below `if (query.isLoading)
  // return <Loading />` would change the hook count between the loading and
  // the loaded render and crash React.
  // Lọc và chuẩn hóa các phiên hợp lệ; chỉ tính lại khi dữ liệu nguồn đổi.
  const candles = useMemo<SolidBar[]>(() => {
    const rows = (query.data?.candles as OHLCVPoint[]) || [];
    return rows
      .filter(
        (c): c is OHLCVPoint & { open: number; high: number; low: number; close: number } =>
          isUsableNumber(c.open) &&
          isUsableNumber(c.high) &&
          isUsableNumber(c.low) &&
          isUsableNumber(c.close),
      )
      .map((c) => ({ ...c, open: c.open, high: c.high, low: c.low, close: c.close }));
  }, [query.data]);

  // Memoise the range slice: `applyTimeRange` re-parses every timestamp with
  // `Date.parse`, which repeats for every stored session in the "Tất cả"
  // range. Cache that work until the source candles or range changes.
  // Cắt dữ liệu ngày theo khoảng chọn trước khi gộp theo tuần hoặc tháng.
  const rangedDaily = useMemo(
    () => applyTimeRange(candles, range),
    [candles, range],
  );

  // Fold the daily bars into the requested granularity.
  //
  // WHY THIS ORDER MATTERS: the range slice is applied to the DAILY bars
  // first, so "all + monthly" folds the whole 10-year history into ~120
  // monthly bars, and "3 months + weekly" folds ~63 daily bars into ~9
  // weekly bars. Resampling first and slicing afterwards would give the
  // wrong answer: a month bucket that straddles the range boundary would
  // be counted in full even though only part of it is inside the window.
  // Gộp các phiên đã lọc theo độ phân giải biểu đồ.
  const rangedCandles = useMemo(
    () => resampleSolidBars(rangedDaily, barInterval),
    [rangedDaily, barInterval],
  );

  const priceSeries = useMemo(
    () => rangedCandles.map((c) => ({ timestamp: c.timestamp, price: c.close })),
    [rangedCandles],
  );

  // Xử lý trạng thái tải và lỗi sau khi các hook đã được gọi.
  if (query.isLoading) return <Loading />;
  if (query.isError)
    return (
      <ErrorState
        message={errorMessage(query.error, t("dashboard.err_connect", locale))}
        onRetry={() => query.refetch()}
      />
    );

  const data = query.data;
  if (!data) return <EmptyState message={t("dashboard.empty_symbol", locale)} />;

  const prediction = data.latest_prediction as Record<string, unknown> | null;

  // Lấy phiên mới nhất và phiên trước để tính giá và mức thay đổi.
  const lastBar = candles.at(-1);
  const lastClose = lastBar?.close ?? (isUsableNumber(data.current_price) ? data.current_price : null);
  // Toán tử ?? dùng null khi candles.at(-2)?.close có giá trị null hoặc undefined. Các giá trị như 0
  // vẫn được giữ.
  const prevClose = candles.at(-2)?.close ?? null;
  // The quote currency of this symbol. Prices in the lakehouse are unitless,
  // so the unit has to come from the backend rather than being assumed.
  const currency = (data.currency as string | undefined) ?? null;
  // Chỉ tính phần trăm thay đổi khi có giá đóng cửa phiên trước hợp lệ và khác 0.
  // Giá trị null hiển thị dấu gạch ngang để phân biệt dữ liệu thiếu với mức thay đổi 0%.
  const changePct =
    isUsableNumber(lastClose) && isUsableNumber(prevClose) && prevClose !== 0
      ? (lastClose - prevClose) / prevClose
      : null;

  // The session's own low and high, for the range bar in the quote header.
  const sessionLow = lastBar?.low ?? null;
  const sessionHigh = lastBar?.high ?? null;

  // The year's extremes, for the key-statistics panel.
  const yearStats = statsQuery.data;

  // The key-statistics rows.
  //
  // WHY THESE ARE THE STATISTICS A READER ACTUALLY COMPARES: open against
  // the previous close (did it gap?), the close against the year's range
  // (is it near the top?), volume against the average (was the day heavy?).
  // Tạo danh sách chỉ số để hiển thị trong bảng thống kê.
  const keyStats: KeyStat[] = [
    {
      label: locale === "vi" ? "Mở cửa" : "Open",
      value: formatPrice(lastBar?.open ?? null, currency),
    },
    {
      label: locale === "vi" ? "Đóng cửa trước" : "Previous close",
      value: formatPrice(prevClose, currency),
    },
    {
      label: locale === "vi" ? "Cao nhất 52 tuần" : "52-week high",
      value: formatPrice(yearStats?.high ?? null, currency),
    },
    {
      label: locale === "vi" ? "Thấp nhất 52 tuần" : "52-week low",
      value: formatPrice(yearStats?.low ?? null, currency),
    },
    {
      label: locale === "vi" ? "Khối lượng" : "Volume",
      value: formatVolume(lastBar?.volume ?? null),
    },
    {
      label: locale === "vi" ? "KL bình quân 52 tuần" : "52-week avg volume",
      value: formatVolume(yearStats?.avg_volume ?? null),
    },
    {
      label: "RSI (14)",
      value: formatNumber(data.rsi as number),
    },
    {
      label: locale === "vi" ? "Lợi nhuận 52 tuần" : "52-week return",
      value: formatSignedPercent(yearStats ? yearStats.total_return_pct / 100 : null),
      tone: yearStats ? yearStats.total_return_pct / 100 : null,
    },
  ];

  // The sub-tabs. The counts come from the data, so a reader knows which
  // reading has something in it before clicking.
  const publishedCount = Array.isArray(data.published_forecasts)
    ? data.published_forecasts.length
    : 0;
  const tabs = [
    {
      id: "overview" as ViewId,
      label: locale === "vi" ? "Biểu đồ giá" : "Price chart",

    },
    {
      id: "analysis" as ViewId,
      label: locale === "vi" ? "Xu hướng nhanh" : "Trend summary",
    },
    {
      id: "forecast" as ViewId,
      label: locale === "vi" ? "Dự báo đã lưu" : "Saved forecasts",
    },
    {
      id: "activity" as ViewId,
      label: locale === "vi" ? "Cập nhật dữ liệu" : "Data updates",

    },
  ];

  return (
    <div className="space-y-6">
      {/*
        ── The quote header ───────────────────────────────────────────
        Everything a reader needs to know about this instrument before
        looking at a single chart: what it is, what it costs, how much it
        moved, and where it sits inside the session's range.
      */}
      <QuoteHeader
        symbol={symbol}
        currency={currency}
        bar={{
          open: lastBar?.open ?? null,
          high: sessionHigh,
          low: sessionLow,
          close: lastClose,
          prevClose,
          volume: lastBar?.volume ?? null,
        }}
        change={changePct}
        spark={rangedDaily.map((c) => c.close)}
        range={{ high: sessionHigh, low: sessionLow }}
        session={lastBar?.timestamp?.slice(0, 10) ?? null}
      />

      {/*
        ── The sub-tabs ───────────────────────────────────────────────
        The four readings of this symbol. One row, one underline for the
        active one, and the row is a hairline above the content so the
        switch reads as a change of view rather than a new page.
      */}
      <SubTabs tabs={tabs} active={tab} onChange={setTab} />

      {/*
        ── Two-column body ────────────────────────────────────────────
        The wide column holds the charts (the reason to open this page);
        the narrow column holds the reference material (statistics,
        forecast, watchlist). The chart column is wider because a chart
        squeezed into a third of the width is not readable.
      */}

      <div className="grid gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(280px,1fr)]">
        <div className="min-w-0 space-y-8">
          {tab === "overview" ? (
            <>
              {/* Price chart */}
              <section>
                <div className="section-head">
                  <div>
                    <h2 className="section-title">
                      {locale === "vi" ? "Diễn biến giá" : "Price history"}
                    </h2>

                  </div>
                </div>
                <div className="mb-3"><PriceMovement points={rangedDaily} /></div>
                <ChartTimeControls
                  barInterval={barInterval}
                  onBarIntervalChange={setBarInterval}
                  range={range}
                  onRangeChange={setRange}
                  dailyPoints={rangedDaily}
                  barCount={rangedCandles.length}
                >
                  <ChartViewToggle value={view} onChange={setView} />
                </ChartTimeControls>
                <div className="pt-4">
                  <div className="h-80">
                    {view === "line" ? (
                      priceSeries.length ? (
                        <Suspense fallback={<Loading variant="skeleton" className="h-80" />}>
                          <PriceAreaChart data={priceSeries} barInterval={barInterval} currency={currency} />
                        </Suspense>
                      ) : (
                        <EmptyState message={locale === "vi" ? "Không có dữ liệu giá." : "No price data."} />
                      )
                    ) : rangedCandles.length ? (
                      <Suspense fallback={<Loading variant="skeleton" className="h-80" />}>
                        <CandlestickPanel
                          points={rangedCandles}
                          currency={currency}
                          barInterval={barInterval}
                        />
                      </Suspense>
                    ) : (
                      <EmptyState message={locale === "vi" ? "Không có dữ liệu nến." : "No candle data."} />
                    )}
                  </div>
                </div>
              </section>

              <Details title={locale === "vi" ? "Xem khối lượng giao dịch" : "Trading volume"}>
                <div className="h-48 pt-4">
                  {rangedCandles.length ? (
                    <Suspense fallback={<Loading variant="skeleton" className="h-48" />}>
                      <VolumePanel data={rangedCandles} barInterval={barInterval} />
                    </Suspense>
                  ) : (
                    <EmptyState message={locale === "vi" ? "Không có khối lượng." : "No volume data."} />
                  )}
                </div>
              </Details>
            </>
          ) : null}

          {/*
            ── The analysis reading ─────────────────────────────────────
            The technical page is a full page of its own, so this tab
            shows the same indicators in the compact form a quote page
            uses: the price with its moving averages, and the oscillator
            that describes it.
          */}
          {tab === "analysis" ? (
            <Suspense fallback={<Loading variant="skeleton" className="h-80" />}>
              <AnalysisPanel symbol={symbol} currency={currency} />
            </Suspense>
          ) : null}

          {/*
            ── The forecast reading ─────────────────────────────────────
            The published forecasts, read from the same `predictions`
            table the Forecast page reads, so the two cannot disagree.
          */}
          {tab === "forecast" ? (
            <Suspense fallback={<Loading variant="skeleton" className="h-32" />}>
              <ForecastPanel symbol={symbol} currency={currency} />
            </Suspense>
          ) : null}

          {tab === "activity" ? (
            <section>
              <GoldContext symbol={symbol} />
              <div className="section-head">
                <div>
                  <h2 className="section-title">
                    {locale === "vi" ? "Lần xử lý gần nhất" : "Latest data processing run"}
                  </h2>

                </div>
              </div>
              <div className="metric-grid grid-cols-2">
                <MetricCard
                  label={t("dashboard.volume", locale)}
                  value={formatVolume((data.volume as number) ?? candles.at(-1)?.volume)}
                  hint={t("dashboard.volume_hint", locale)}
                />
                <MetricCard
                  label={t("dashboard.rsi", locale)}
                  value={formatNumber(data.rsi as number)}
                  hint={t("dashboard.rsi_hint", locale)}
                />
              </div>
              <RecentActivity
                pipeline={data.pipeline as Record<string, unknown> | null}
                model={prediction}
                backtest={data.latest_backtest as Record<string, unknown> | null}
              />
            </section>
          ) : null}
        </div>

        <aside className="min-w-0 space-y-6 lg:border-l lg:border-hairline lg:pl-8">
          <nav aria-label={locale === "vi" ? "Khám phá Anchor" : "Explore Anchor"}>
            <h2 className="section-title">{locale === "vi" ? "Bạn muốn tìm hiểu gì?" : "Explore Anchor"}</h2>
            <div className="mt-3 divide-y divide-hairline">
              {[
                ["/system", "Dữ liệu được xử lý thế nào?", "How is the data processed?"],
                ["/forecast", "Dự báo có sát giá thật?", "How accurate were forecasts?"],
                ["/backtesting", "Thử giao dịch với dữ liệu cũ", "Simulate past trades"],
                ["/agent", "Hỏi trợ lý về " + symbol, "Ask about " + symbol],
              ].map(([to, vi, en]) => (
                <Link key={to} to={to} className="flex items-center justify-between gap-3 py-3 text-body text-primary hover:underline">
                  {locale === "vi" ? vi : en}<span aria-hidden>→</span>
                </Link>
              ))}
            </div>
          </nav>
          <div>
          <Details title={locale === "vi" ? "Thống kê " + symbol : symbol + " statistics"}>
          <KeyStatistics
            title={locale === "vi" ? "Chỉ số chính" : "Key statistics"}
            stats={keyStats}
          />
          </Details>
          <Details title={locale === "vi" ? "Danh sách theo dõi" : "Watchlist"}>
            <LakehouseWatchlist />
          </Details>
          </div>
          {tab === "forecast" && <>
          <NextSessionCard
            forecast={(data.next_session_forecast as NextSessionForecast | null) ?? null}
            currency={currency}
            modelCount={publishedCount}
          />

          <ForecastVerification symbol={symbol} currency={currency} compact />
          </>}
        </aside>
      </div>
    </div>
  );
}

/**
 * The technical reading, in the compact form a quote page uses.
 *
 * WHY THIS READS THE INDICATOR ENDPOINT DIRECTLY: the full Technical
 * Analysis page has its own controls (which indicators, which RSI
 * period). Inside a quote page the reader wants the default set and the
 * numbers, not another control panel — so this takes the same endpoint
 * with the same defaults and shows the result.
 */
// React dùng phần JSX trả về để dựng giao diện của AnalysisPanel. Phần tử ngoài cùng ở nhánh này là
// <div>.
function AnalysisPanel({
  symbol,
  currency,
}: {
  symbol: string;
  currency?: string | null;
}) {
  const { locale } = useI18n();
  // useQuery quản lý việc tải dữ liệu. queryKey nhận diện kết quả trong bộ nhớ đệm, queryFn là hàm
  // được gọi để lấy dữ liệu.
  const query = useQuery({
    queryKey: ["indicators", symbol, true, false, true, false, false, 14],
    queryFn: () =>
      fetchIndicators(symbol, {
        sma: true,
        ema: false,
        rsi: true,
        macd: false,
        bollinger: false,
        rsi_period: 14,
      }),
    retry: 1,
  });

  const series = useMemo(
    () => (query.data?.series as Array<Record<string, string | number | null>>) ?? [],
    [query.data],
  );

  if (query.isLoading) return <Loading variant="skeleton" className="h-80" />;
  if (query.isError)
    return (
      <ErrorState
        message={errorMessage(query.error, t("analysis.err_connect", locale))}
        onRetry={() => query.refetch()}
      />
    );
  if (!series.length) {
    return (
      <EmptyState
        message={locale === "vi" ? "Không có chỉ báo cho mã này." : "No indicators for this symbol."}
        hint={
          locale === "vi"
            ? "Mở trang Xu hướng để tùy chỉnh biểu đồ."
            : "Open the Analysis page to choose indicators."
        }
      />
    );
  }

  return (
    <div className="space-y-8">
      <section>
        <div className="section-head">
          <div>
            <h2 className="section-title">
              {locale === "vi" ? "Giá và các đường trung bình" : "Price and moving averages"}
            </h2>
            <p className="section-sub">
              {locale === "vi"
                ? "Đường liền mảnh là trung bình 20 phiên, đường nét đứt là trung bình 50 phiên."
                : "Thin line for the 20-session average, dashed line for the 50-session average."}
            </p>
          </div>
        </div>
        <div className="pt-4">
          <PriceChartWithOverlays
            data={series.filter(row => toFinite(row.close) !== undefined).map((row) => ({
              timestamp: String(row.timestamp),
              close: toFinite(row.close)!,
              sma_20: toFinite(row.sma_20),
              sma_50: toFinite(row.sma_50),
              ema_12: toFinite(row.ema_12),
              bb_upper: toFinite(row.bb_upper),
              bb_lower: toFinite(row.bb_lower),
            }))}
          />
        </div>
      </section>

      <Details title={locale === "vi" ? "Sức tăng giảm của giá · RSI (14)" : "Price momentum · RSI (14)"}>
        <div className="pt-4">
          <IndicatorChart
            data={series}
            lines={[{ key: "rsi_14", color: "hsl(var(--ink))", name: "RSI" }]}
            referenceLines={[
              { y: 70, label: "70", color: "hsl(var(--negative))" },
              { y: 30, label: "30", color: "hsl(var(--muted))" },
            ]}
            height={200}
          />
        </div>
      </Details>
      <Link className="inline-block text-primary hover:underline" to="/analysis">
        {locale === "vi" ? "Tùy chỉnh biểu đồ xu hướng →" : "Customize the trend chart →"}
      </Link>
      <p className="font-mono text-label text-muted">
        {series.length.toLocaleString("en-US")} {locale === "vi" ? "phiên" : "sessions"} ·{" "}
        {currency ?? "—"}
      </p>
    </div>
  );
}

/**
 * The forecast reading: the forecasts the system published, next to the
 * real close once it exists.
 */
// React dùng phần JSX trả về để dựng giao diện của ForecastPanel. Phần tử ngoài cùng ở nhánh này là
// <PublishedForecastComparison>.
function ForecastPanel({ symbol, currency }: { symbol: string; currency?: string | null }) {
  const { locale } = useI18n();
  const query = useQuery({
    queryKey: ["published-forecasts", symbol],
    queryFn: () => fetchPublishedForecasts(symbol),
    staleTime: 60_000,
    retry: 1,
  });

  if (query.isLoading) return <Loading variant="skeleton" className="h-32" />;
  if (query.isError)
    return (
      <ErrorState
        message={errorMessage(query.error, t("forecast.published_empty", locale))}
        onRetry={() => query.refetch()}
      />
    );

  const forecasts = query.data?.forecasts ?? [];
  if (!forecasts.length) {
    return (
      <EmptyState
        message={
          locale === "vi" ? "Chưa có dự báo nào cho mã này." : "No published forecast for this symbol."
        }
        hint={
          locale === "vi"
            ? "Mở trang Dự báo để xem kết quả đối chiếu với giá thật."
            : "Open Forecasts for published results and historical replay."
        }
      />
    );
  }

  return (
    <PublishedForecastComparison
      symbol={symbol}
      targetSession={query.data?.target_session ?? null}
      targetClosed={query.data?.target_closed}
      forecasts={forecasts}
      trainedModels={query.data?.trained_models ?? []}
      currency={currency}
    />
  );
}
