import { GoldContext } from "@/components/forecasting/GoldContext";
import { useQuery } from "@tanstack/react-query";
import { PriceMovement } from "@/components/common/PriceMovement";
import { Details } from "@/components/common/Details";
import { useMemo, useState } from "react";
import { PriceBasisNotice } from "@/components/common/PriceBasisNotice";
import type { PriceBasis } from "@/lib/priceBasis";
import { fetchIndicators } from "@/api/indicators";
import { errorMessage } from "@/api/client";
import { PriceChart } from "@/components/charts/PriceChart";
import { IndicatorChart } from "@/components/charts/IndicatorChart";
import { EmptyState } from "@/components/common/EmptyState";
import { ErrorState } from "@/components/common/ErrorState";
import { Loading } from "@/components/common/Loading";
import { PageHeader } from "@/components/common/PageHeader";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { useMarket } from "@/hooks/useMarket";
import { useI18n, t } from "@/lib/i18n";
import { toFinite } from "@/utils/format";

/**
 * The backend's structured indicator facts.
 *
 * WHY FACTS AND NOT PROSE: the backend reports WHAT it observed (a code
 * plus the numbers it rests on) and this page writes the sentence in the
 * reader's language. If the prose came from the API it would be English
 * inside a Vietnamese UI.
 */
// Kiểu IndicatorFact mô tả dữ liệu có các trường như code, rsi, width. TypeScript dùng mô tả này để
// kiểm tra cách truyền và đọc dữ liệu.
interface IndicatorFact {
  code: string;
  rsi?: number;
  width?: number;
}
// Kiểu IndicatorSummary mô tả dữ liệu có các trường như trend, momentum, volatility. TypeScript dùng
// mô tả này để kiểm tra cách truyền và đọc dữ liệu.
interface IndicatorSummary {
  trend?: IndicatorFact;
  momentum?: IndicatorFact;
  volatility?: IndicatorFact;
}

/**
 * Turn one fact into a sentence in the active locale.
 *
 * The mapping is a CLOSED set of codes, and an unknown code falls back to
 * "not enough data" rather than being printed raw — a machine key like
 * `rsi_elevated` appearing on screen would be a bug, not a message.
 */
// Chuyển thông tin chỉ báo thành mô tả theo ngôn ngữ đang chọn.
function describeFact(fact: IndicatorFact | undefined, locale: "vi" | "en"): string {
  if (!fact) return t("analysis.not_enough_data", locale);
  switch (fact.code) {
    case "uptrend":
      return t("close_above_sma20_sma50", locale);
    case "downtrend":
      return t("close_below_sma20_sma50", locale);
    case "mixed":
      return t("ma_mixed", locale);
    case "rsi_elevated":
      return `${t("rsi_elevated", locale)} RSI ${fact.rsi?.toFixed(2) ?? "—"}.`;
    case "rsi_depressed":
      return `${t("rsi_depressed", locale)} RSI ${fact.rsi?.toFixed(2) ?? "—"}.`;
    case "rsi_mid":
      return `${t("rsi_mid", locale)} RSI ${fact.rsi?.toFixed(2) ?? "—"}.`;
    case "bb_above":
      return t("bb_above", locale);
    case "bb_below":
      return t("bb_below", locale);
    case "bb_inside": {
      const width =
        fact.width != null
          ? t("bb_width", locale).replace("{width}", fact.width.toFixed(2))
          : "";
      return width ? `${t("bb_inside", locale)} ${width}` : t("bb_inside", locale);
    }
    default:
      return t("analysis.not_enough_data", locale);
  }
}

/**
 * TECHNICAL ANALYSIS — the indicator workbench.
 *
 * WHY THE INDICATOR STRIP IS A RECESSED BAR AND NOT A PANEL OF SETTINGS
 * -------------------------------------------------------------------
 * The toggles are FILTERS, not content. They sit on one row in a single
 * recessed strip so they read as a control bar, and so the chart below
 * owns the page. A column of checkboxes in a bordered box would make the
 * filters look like a section of their own.
 *
 * WHY THE CHARTS ARE STACKED AND NOT IN A GRID
 * --------------------------------------------
 * The price chart and the oscillator charts share one x-axis: the same
 * sessions, at the same scale. Stacking them means a reader can move
 * their eye down from a price move to the RSI that explains it without
 * re-aligning two separate plots. A side-by-side grid would put the
 * RSI's time axis at a different horizontal offset from the price's, and
 * "the RSI crossed 30 on the day the price fell" becomes a claim the
 * reader has to make by eye.
 */
// Hiển thị các chỉ báo tính từ lịch sử giá của mã đang chọn.
export function TechnicalAnalysisPage() {
  const { symbol } = useMarket();
  const { locale } = useI18n();

  // Lưu lựa chọn bật chỉ báo và chu kỳ RSI.
  const [sma, setSma] = useState(true);
  // useState trả về một cặp. ema là giá trị của lần hiển thị hiện tại, setEma yêu cầu React cập nhật
  // giá trị và vẽ lại giao diện.
  const [ema, setEma] = useState(false);
  const [rsiOn, setRsiOn] = useState(false);
  const [macdOn, setMacdOn] = useState(false);
  const [bb, setBb] = useState(false);
  const [rsiPeriod, setRsiPeriod] = useState(14);
  const [periodInput, setPeriodInput] = useState(String(rsiPeriod));
  // Truy vấn lại chỉ báo khi mã hoặc các tùy chọn thay đổi.
  const query = useQuery({
    queryKey: ["indicators", symbol, sma, ema, rsiOn, macdOn, bb, rsiPeriod],
    queryFn: () => fetchIndicators(symbol, {
      sma, ema, rsi: rsiOn, macd: macdOn, bollinger: bb, rsi_period: rsiPeriod,
    }),
    retry: 1,
  });

  // Lấy chuỗi dữ liệu từ kết quả; dùng mảng rỗng khi chưa có dữ liệu.
  const series = useMemo(() => (query.data?.series as Array<Record<string, string | number | null>>) || [], [query.data]);

  // Xử lý lần lượt trạng thái đang tải, lỗi và không có dữ liệu.


  const quote: PriceBasis | undefined = query.data ? {
    latest_session: query.data.latest_session as string | null,
    close: toFinite(series.at(-1)?.close),
    data_version: query.data.data_version as string | null,
    data_status: query.data.data_status as string,
    missing_sessions: query.data.missing_sessions as number | null,
  } : undefined;
  const summary = (query.data?.summary as IndicatorSummary) || {};

  // Duyệt từ phiên mới nhất để lấy RSI hợp lệ gần nhất. toFinite lọc dữ liệu trống hoặc vô cực.
  const latestRSI = (() => {
    for (let i = series.length - 1; i >= 0; i--) {
      const v = toFinite(series[i][`rsi_${rsiPeriod}`]);
      if (v !== undefined) return v;
    }
    return null;
  })();

  return (
    <div className="space-y-4">
      {/*
        ── The page header ───────────────────────────────────────────
        The symbol is the subject, so it leads the title line.
      */}
      <PageHeader
        section={t("nav.data", locale)}
        title={t("analysis.title", locale)}
        aside={
          <span className="rounded border border-hairline bg-surface-2 px-2 py-1 font-mono text-small font-semibold text-ink">
            {symbol}
          </span>
        }
      />

      <PriceBasisNotice symbol={symbol} quote={quote} />
      <PriceMovement points={series.slice(-6).map(row => ({ timestamp: row.timestamp, close: toFinite(row.close) }))} />
      <Details defaultOpen keepMounted title={locale === "vi" ? "Tùy chỉnh các đường trên biểu đồ" : "Choose indicators"}>
      {/* Các ô chọn quyết định chỉ báo nào được tải và vẽ. Ô số đặt chu kỳ RSI. */}
      <div className="flex flex-wrap items-center gap-x-5 gap-y-3 rounded-lg border border-hairline bg-surface px-4 py-3">
        <span className="label">{t("analysis.indicator_label", locale)}</span>
        <Checkbox label={locale === "vi" ? "Trung bình giá (SMA)" : "Moving averages (SMA)"} checked={sma} onChange={(e) => setSma(e.target.checked)} />
        <Checkbox label="EMA" checked={ema} onChange={(e) => setEma(e.target.checked)} />
        <Checkbox label={locale === "vi" ? "Sức tăng giảm (RSI)" : "Momentum (RSI)"} checked={rsiOn} onChange={(e) => setRsiOn(e.target.checked)} />
        <Checkbox label="MACD" checked={macdOn} onChange={(e) => setMacdOn(e.target.checked)} />
        <Checkbox label="Bollinger" checked={bb} onChange={(e) => setBb(e.target.checked)} />
        <label className="flex items-center gap-2 text-small text-ink">
          <span className="label">{t("analysis.rsi_period", locale)}</span>
          <Input
            type="number"
            disabled={!rsiOn}
            min={1}
            max={5000}
            value={periodInput}
            onChange={(event) => setPeriodInput(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") event.currentTarget.blur();
            }}
            onBlur={(event) => {
              const next = event.currentTarget.valueAsNumber;
              if (Number.isSafeInteger(next) && next >= 1 && next <= 5000) setRsiPeriod(next);
              else setPeriodInput(String(rsiPeriod));
            }}
            className="w-20 tabular-nums"
          />
        </label>
        <span className="ml-auto font-mono text-label text-muted">
          {series.length} {t("analysis.bars", locale)}
        </span>
      </div>
      </Details>
      {query.isLoading ? <Loading /> : query.isError ? (
        <ErrorState message={errorMessage(query.error, t("analysis.err_connect", locale))} onRetry={() => query.refetch()} />
      ) : !series.length ? <EmptyState message={t("analysis.empty_symbol", locale)} /> : <>
          {/* Price + overlays */}
          <section className="panel p-3 sm:p-5">
            <div className="section-head">
              <h2 className="section-title">{t("analysis.price_title", locale)}</h2>
              <p className="section-sub">
                {locale === "vi" ? "Giá đóng cửa theo ngày." : "Daily closing prices."}
                {sma && (locale === "vi" ? " Đường mảnh là trung bình 20 phiên, nét đứt là trung bình 50 phiên." : " Thin line for the 20-session average, dashed line for the 50-session average.")}
                {bb && (locale === "vi" ? " Hai đường chấm tím là dải Bollinger." : " Purple dotted lines show the Bollinger bands.")}
              </p>
            </div>
            <div className="pt-4">
              <PriceChart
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
      {/*
        The oscillator charts, STACKED UNDER the price chart.
        Same x-axis, same sessions, so a price move and the indicator that
        describes it sit directly above one another.
      */}
      {rsiOn ? (
        <section className="panel p-3 sm:p-5">
          <div className="section-head">
            <h2 className="section-title">RSI ({rsiPeriod})</h2>
            {latestRSI !== null ? (
              <Badge variant={latestRSI >= 70 ? "negative" : "default"}>
                {latestRSI.toFixed(2)} ·{" "}
                {latestRSI >= 70
                  ? t("analysis.overbought", locale)
                  : latestRSI <= 30
                    ? t("analysis.oversold", locale)
                    : t("analysis.neutral", locale)}
              </Badge>
            ) : null}
          </div>
          <div className="pt-4">
              <p className="my-2 text-small leading-relaxed text-muted">
                {locale === "vi"
                  ? "RSI từ 70 trở lên cho thấy đà tăng mạnh, từ 30 trở xuống cho thấy đà giảm mạnh. Hai mốc này không xác nhận giá sắp đảo chiều."
                  : "An RSI of 70 or more indicates strong gains, 30 or less strong losses. Neither threshold confirms a reversal."}
              </p>
            <IndicatorChart
              data={series}
              lines={[{ key: `rsi_${rsiPeriod}`, color: "hsl(var(--primary))", name: "RSI" }]}
              referenceLines={[
                { y: 70, label: "70", color: "hsl(var(--negative))" },
                { y: 30, label: "30", color: "hsl(var(--muted))" },
                { y: 50, label: "50", color: "hsl(var(--muted))" },
              ]}
              height={220}
            />
          </div>
        </section>
      ) : null}

      {macdOn ? (
        <section className="panel p-3 sm:p-5">
          <div className="section-head">
            <h2 className="section-title">MACD (12,26,9)</h2>
          </div>
          <div className="pt-4">
            <IndicatorChart
              data={series}
              lines={[
                { key: "macd", color: "hsl(var(--primary))", name: "MACD" },
                { key: "macd_signal", color: "hsl(var(--chart-amber))", name: locale === "vi" ? "Tín hiệu" : "Signal" },
                { key: "macd_hist", color: "hsl(var(--chart-violet))", name: locale === "vi" ? "Chênh lệch" : "Histogram" },
              ]}
              height={220}
            />
          </div>
        </section>
      ) : null}

      {/* Narrative summary: three short paragraphs, NOT three cards.
          These are readings, not widgets, so they run as a three-column
          text block under one rule. */}
      <Details title={t("analysis.summary_title", locale)}>
        <div className="grid gap-x-8 gap-y-6 pt-6 md:grid-cols-3">
          {[
            { key: "trend", label: t("analysis.trend", locale) },
            { key: "momentum", label: t("analysis.momentum", locale) },
            { key: "volatility", label: t("analysis.volatility", locale) },
          ].map(({ key, label }) => (
            <div key={key}>
              <div className="label">{label}</div>
              <p className="mt-2 text-small text-ink">
                {describeFact(summary[key as keyof IndicatorSummary], locale)}
              </p>
            </div>
          ))}
        </div>
      </Details>
      <Details title={locale === "vi" ? "So sánh với thị trường" : "Processed data"}>
        <GoldContext symbol={symbol} quote={quote} />
      </Details>
      </>}
    </div>
  );
}
