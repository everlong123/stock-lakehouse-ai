import { useI18n } from "@/lib/i18n";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { ChevronRight, TrendingDown, TrendingUp } from "lucide-react";
import { Sparkline } from "@/components/common/Sparkline";
import {
  formatPercent,
  formatPrice,
  formatVolume,
  isUsableNumber,
} from "@/utils/format";
import { cn } from "@/lib/utils";

export interface QuoteBar {
  open: number | null;
  high: number | null;
  low: number | null;
  close: number | null;
  prevClose: number | null;
  volume: number | null;
}

interface QuoteHeaderProps {
  symbol: string;
  currency?: string | null;
  bar: QuoteBar;
  change?: number | null;
  spark?: number[];
  range?: { high: number | null; low: number | null };
  session?: string | null;
  links?: Array<{ to: string; label: string }>;
  stale?: boolean;
}

export function QuoteHeader({
  symbol,
  currency,
  bar,
  change,
  spark,
  range,
  session,
  links,
  stale,
}: QuoteHeaderProps) {
  const up = isUsableNumber(change) ? change > 0 : false;
  const down = isUsableNumber(change) ? change < 0 : false;
  const vi = useI18n().locale === "vi";

  const position = useMemo(() => {
    if (!isUsableNumber(range?.high) || !isUsableNumber(range?.low)) return null;
    if (!isUsableNumber(bar.close)) return null;
    const span = range.high - range.low;
    if (span <= 0) return null;
    const raw = ((bar.close - range.low) / span) * 100;
    if (!Number.isFinite(raw)) return null;
    return Math.min(100, Math.max(0, raw));
  }, [range?.high, range?.low, bar.close]);

  const DirectionIcon = up ? TrendingUp : down ? TrendingDown : null;
  const changeAmount = isUsableNumber(bar.close) && isUsableNumber(bar.prevClose)
    ? Math.abs(bar.close - bar.prevClose)
    : null;

  return (
    <header className="flex flex-wrap items-center justify-between gap-x-8 gap-y-4 py-1">
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="font-display text-[23px] font-bold tracking-tight">{symbol}</h1>
          {currency && <span className="rounded bg-surface-3 px-2 py-0.5 text-label text-secondary">{currency}</span>}
          <span className="text-label text-muted">
            {vi ? "Giá đóng cửa" : "Closing price"}{session && " · " + session}
          </span>
          {stale && <span className="text-label text-warning">{vi ? "Dữ liệu cũ" : "Stale data"}</span>}
        </div>
        <div className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-2">
          <strong className="text-[clamp(30px,3vw,40px)] font-bold leading-tight tracking-tight tabular-nums">
            <FlashNumber value={bar.close} direction={up ? "up" : down ? "down" : "flat"}
              text={formatPrice(bar.close, currency)} />
          </strong>
          {isUsableNumber(change) && (
            <span className={cn("inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-body font-semibold tabular-nums",
              up ? "bg-up/10 text-up" : down ? "bg-negative/10 text-negative" : "bg-surface-3 text-muted")}>
              {DirectionIcon && <DirectionIcon size={17} aria-hidden />}
              {change === 0 ? (vi ? "Không đổi" : "Unchanged") : <>
                {up ? "+" : "−"}
                {changeAmount !== null && changeAmount >= 0.01
                  ? `${formatPrice(changeAmount, currency)} (${formatPercent(Math.abs(change))})`
                  : formatPercent(Math.abs(change))}
              </>}
              <span className="sr-only">{vi ? " so với phiên trước" : " vs previous close"}</span>
            </span>
          )}
        </div>
      </div>
      <div className="flex min-w-0 flex-1 items-center justify-end gap-6 max-sm:basis-full xl:gap-10">
        {spark && spark.length > 1 && (
          <figure className="hidden shrink-0 text-right xl:block">
            <Sparkline values={spark} width={152} height={40} tone="brand" className="ml-auto" />
            <figcaption className="text-label text-muted">
              {vi ? `Giá đóng cửa · ${spark.length} phiên` : `Closes · ${spark.length} sessions`}
            </figcaption>
          </figure>
        )}
        <dl className="flex w-full flex-wrap justify-between gap-x-5 gap-y-2 sm:w-auto sm:border-l sm:border-hairline sm:pl-6 lg:gap-x-8">
          <div className="hidden lg:block">
            <dt className="label">{vi ? "Mở cửa" : "Open"}</dt>
            <dd className="mt-1 font-semibold">{formatPrice(bar.open, currency)}</dd>
          </div>
          <div className="hidden lg:block">
            <dt className="label">{vi ? "Đóng cửa trước" : "Previous close"}</dt>
            <dd className="mt-1 font-semibold">{formatPrice(bar.prevClose, currency)}</dd>
          </div>
          <div>
            <dt className="label">{vi ? "Biên độ phiên" : "Day’s range"}</dt>
            <dd className="mt-1 font-semibold">
              {formatPrice(bar.low, currency)} – {formatPrice(bar.high, currency)}
              {position !== null && (
                <div className="relative mt-1 h-1 rounded-full bg-surface-3">
                  <span className="absolute -top-0.5 h-2 w-2 -translate-x-1/2 rounded-full bg-primary"
                    style={{ left: position + "%" }} title={position.toFixed(0) + "%"} />
                </div>
              )}
            </dd>
          </div>
          <div>
            <dt className="label">{vi ? "Khối lượng" : "Volume"}</dt>
            <dd className="mt-1 font-semibold">{formatVolume(bar.volume)}</dd>
          </div>
        </dl>
      </div>
      {links?.length ? (
        <div className="flex w-full flex-wrap gap-4">
          {links.map(link => (
            <Link key={link.to} to={link.to} className="inline-flex items-center text-small font-semibold text-primary">
              {link.label}<ChevronRight size={14} />
            </Link>
          ))}
        </div>
      ) : null}
    </header>
  );
}

function FlashNumber({
  value,
  direction,
  text,
}: {
  value: number | null;
  direction: "up" | "down" | "flat";
  text: string;
}) {
  // useState trả về một cặp. flash là giá trị của lần hiển thị hiện tại, setFlash yêu cầu React cập
  // nhật giá trị và vẽ lại giao diện.
  const [flash, setFlash] = useState<"up" | "down" | null>(null);
  // useRef giữ previous qua nhiều lần hiển thị. Đọc hoặc gán .current để lấy hoặc đổi giá trị đang
  // giữ.
  const previous = useRef<number | null>(null);

  // So sánh giá hiện tại với giá trước đó để kích hoạt hiệu ứng đổi giá.
  useEffect(() => {
    if (previous.current !== null && previous.current !== value) {
      setFlash(direction === "flat" ? null : direction);
      const timer = setTimeout(() => setFlash(null), 640);
      previous.current = value;
      return () => clearTimeout(timer);
    }
    previous.current = value;
    return undefined;
  }, [value, direction]);

  return (
    <span
      className={cn(
        "rounded",
        flash === "up" ? "flash-up" : flash === "down" ? "flash-down" : "",
      )}
    >
      {text}
    </span>
  );
}
