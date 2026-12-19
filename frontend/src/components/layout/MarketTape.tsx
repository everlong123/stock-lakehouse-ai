import { ChevronLeft, ChevronRight } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { fetchTape, type TapeQuote } from "@/api/stocks";
import { useMarket } from "@/hooks/useMarket";
import { changeClass, formatSignedPercent, formatPrice, isUsableNumber } from "@/utils/format";
import { cn } from "@/lib/utils";
import { useI18n } from "@/lib/i18n";
import { useWatchlist } from "@/hooks/useWatchlist";

export function MarketTape() {
  const { locale } = useI18n();
  const { symbol, setSymbol, isAvailable, loading, unavailable } = useMarket();
  const { symbols: watched } = useWatchlist();
  const tapeSymbols = [
    ...new Set(
      [
        ...watched,
        symbol,
        "AAPL",
        "MSFT",
        "NVDA",
        "GOOGL",
        "AMZN",
        "META",
        "TSLA",
        "FPT",
        "VCB",
        "VNM",
      ].filter(isAvailable),
    ),
  ];

  // useQuery quản lý việc tải dữ liệu. queryKey nhận diện kết quả trong bộ nhớ đệm, queryFn là hàm
  // được gọi để lấy dữ liệu.
  const tape = useQuery({
    queryKey: ["tape", tapeSymbols.join(",")],
    enabled: tapeSymbols.length > 0,
    queryFn: () => fetchTape(tapeSymbols),
    refetchInterval: 60_000,
    staleTime: 30_000,
    retry: 1,
  });

  const quotes = [...new Map((tape.data ?? []).map((q) => [q.symbol, q])).values()];
  const viewport = useRef<HTMLDivElement>(null);
  const [edges, setEdges] = useState({ start: true, end: false });
  const vi = locale === "vi";

  useEffect(() => {
    const node = viewport.current;
    if (!node) return;
    const update = () => setEdges({
      start: node.scrollLeft < 1,
      end: node.scrollLeft + node.clientWidth >= node.scrollWidth - 1,
    });
    const observer = new ResizeObserver(update);
    observer.observe(node);
    node.addEventListener("scroll", update);
    return () => {
      observer.disconnect();
      node.removeEventListener("scroll", update);
    };
  }, [quotes.length]);

  function step(direction: number) {
    const node = viewport.current;
    if (node) node.scrollBy({ left: direction * node.clientWidth });
  }

  const arrow = "flex h-9 w-7 shrink-0 items-center justify-center rounded text-secondary hover:bg-surface-2 disabled:opacity-30";
  return (
    <section aria-label={vi ? "Giá đóng cửa" : "Closing prices"} className="border-b border-hairline bg-surface">
      <div className="shell flex min-h-[68px] items-center gap-1">
        {!quotes.length ? (
          <p role="status" className="text-small text-muted">
            {tape.isError || unavailable ? (vi ? "Không tải được bảng giá." : "Could not load prices.")
              : loading || tape.isLoading ? (vi ? "Đang tải bảng giá…" : "Loading prices…")
              : (vi ? "Chưa có dữ liệu giá." : "No prices available.")}
          </p>
        ) : (
          <>
            <button type="button" className={arrow} disabled={edges.start}
              aria-label={vi ? "Nhóm mã trước" : "Previous quotes"} onClick={() => step(-1)}>
              <ChevronLeft size={17} />
            </button>
            <div className="ticker min-w-0 flex-1 divide-x divide-hairline" ref={viewport}>
              {quotes.map(quote => (
                <TapeRow key={quote.symbol} quote={quote} active={quote.symbol === symbol}
                  onSelect={() => setSymbol(quote.symbol)} />
              ))}
            </div>
            <button type="button" className={arrow} disabled={edges.end}
              aria-label={vi ? "Nhóm mã tiếp" : "Next quotes"} onClick={() => step(1)}>
              <ChevronRight size={17} />
            </button>
          </>
        )}
      </div>
    </section>
  );
}

function TapeRow({ quote, active, onSelect }: {
  quote: TapeQuote;
  active: boolean;
  onSelect: () => void;
}) {
  const { close, change_pct: change, currency, symbol, timestamp } = quote;
  const flash = usePriceFlash(close, !isUsableNumber(change) || change === 0 ? "flat" : change > 0 ? "up" : "down");
  // The tape supplies a fractional return. Recover the previous close only when defined.
  const delta = isUsableNumber(close) && isUsableNumber(change) && change > -1
    ? close - close / (1 + change) : null;
  return (
    <button type="button" aria-pressed={active} onClick={onSelect}
      title={symbol + " · " + timestamp}
      className={cn("pressable px-3 py-1 text-small leading-5 hover:bg-surface-2 focus-visible:-outline-offset-2",
        active && "bg-primary/5")}>
      <span className="flex items-baseline justify-between gap-1">
        <strong className={active ? "text-primary" : "text-ink"}>{symbol}</strong>
        <span className={cn("font-semibold", flash === "up" && "flash-up", flash === "down" && "flash-down")}>
          {formatPrice(close, currency)}
        </span>
      </span>
      <span className={cn("flex justify-between gap-1 text-label tabular-nums", changeClass(change))}>
        <span>{delta === null ? "—" : (delta > 0 ? "+" : delta < 0 ? "−" : "") + formatPrice(Math.abs(delta), currency)}</span>
        <span className="font-semibold">{formatSignedPercent(change)}</span>
      </span>
    </button>
  );
}

function usePriceFlash(value: number, direction: "up" | "down" | "flat"): "up" | "down" | null {
  // useState trả về một cặp. flash là giá trị của lần hiển thị hiện tại, setFlash yêu cầu React cập
  // nhật giá trị và vẽ lại giao diện.
  const [flash, setFlash] = useState<"up" | "down" | null>(null);
  // useRef giữ previous qua nhiều lần hiển thị. Đọc hoặc gán .current để lấy hoặc đổi giá trị đang
  // giữ.
  const previous = useRef<number | null>(null);

  // useEffect chạy phần xử lý sau khi React cập nhật giao diện. Mảng phụ thuộc ở cuối quyết định khi
  // nào hiệu ứng cần chạy lại.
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

  return flash;
}
