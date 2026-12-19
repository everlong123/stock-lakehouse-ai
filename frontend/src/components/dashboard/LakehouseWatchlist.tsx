// Danh sách theo dõi do người dùng chọn; mỗi dòng hiện đủ giá, %, ngày và sparkline từ lakehouse.
import { Plus, RefreshCw, X } from "lucide-react";
import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { fetchCompare, fetchTape, type TapeQuote } from "@/api/stocks";
import { Sparkline } from "@/components/common/Sparkline";
import { SymbolSearch } from "@/components/common/SymbolSearch";
import { useMarket } from "@/hooks/useMarket";
import { useWatchlist } from "@/hooks/useWatchlist";
import { changeClass, currencyForSymbol, formatPrice, formatSignedPercent } from "@/utils/format";
import { cn } from "@/lib/utils";
import { useI18n } from "@/lib/i18n";
import { Button } from "@/components/ui/button";

// React dùng phần JSX trả về để dựng giao diện của LakehouseWatchlist. Phần tử ngoài cùng ở nhánh này
// là <section>.
export function LakehouseWatchlist() {
  const { symbol, setSymbol, isAvailable, isUnpublished, loading } = useMarket();
  const { locale } = useI18n();
  const { symbols: watched, add, remove } = useWatchlist();

  const eligible = watched.filter(isAvailable);
  const query = useQuery({
    queryKey: ["tape", eligible.join(",")],
    queryFn: () => fetchTape(eligible),
    enabled: eligible.length > 0,
    refetchInterval: 60_000,
    staleTime: 30_000,
    retry: 1,
  });

  const sparkQuery = useQuery({
    queryKey: ["watchlist-spark", eligible.join(",")],
    queryFn: () => fetchCompare(eligible, 30),
    enabled: eligible.length > 0,
    staleTime: 5 * 60_000,
    retry: 1,
  });

  // useMemo giữ lại kết quả tính sparkBySymbol giữa các lần hiển thị khi các giá trị phụ thuộc còn như
  // cũ.
  const sparkBySymbol = useMemo(() => {
    const map = new Map<string, number[]>();
    for (const series of sparkQuery.data?.series ?? []) {
      map.set(
        series.symbol,
        series.points.map((p) => p.close),
      );
    }
    return map;
  }, [sparkQuery.data]);

  const quoteBySymbol = useMemo(() => {
    const map = new Map<string, TapeQuote>();
    for (const row of query.data ?? []) map.set(row.symbol, row);
    return map;
  }, [query.data]);

  const rows = watched;

  return (
    <section className="rounded-lg border border-hairline bg-surface shadow-sm">
      <div className="flex items-center justify-between gap-3 border-b border-hairline px-5 py-4">
        <div className="flex items-center gap-2.5">
          <h2 className="font-display text-heading font-semibold text-ink">
            {locale === "vi" ? "Danh sách theo dõi" : "Watchlist"}
          </h2>
          <span className="font-mono text-label text-muted">{rows.length}</span>
        </div>
        <Button
          disabled={!eligible.length}
          variant="text"
          size="sm"
          onClick={() => {
            void query.refetch();
            void sparkQuery.refetch();
          }}
          aria-label={locale === "vi" ? "Làm mới" : "Refresh"}
        >
          <RefreshCw size={13} className={query.isFetching ? "animate-spin" : ""} />
        </Button>
      </div>

      <div className="border-b border-hairline px-5 py-3">
        <div className="flex items-center gap-2">
          <Plus size={14} className="shrink-0 text-muted" aria-hidden="true" />
          <SymbolSearch
            value=""
            exclude={watched}
            onSelect={(picked) => add(picked)}
            placeholder={locale === "vi" ? "Thêm mã từ lakehouse" : "Add a lakehouse symbol"}
            className="min-w-0 flex-1"
          />
        </div>
      </div>

      {rows.length === 0 ? (
        <p className="px-5 py-5 text-small text-muted">
          {locale === "vi"
            ? "Tìm mã có dữ liệu để thêm vào danh sách theo dõi."
            : "Search available symbols to add to your watchlist."}
        </p>
      ) : (
        <ul>
          {rows.map((ticker) => {
            const row = quoteBySymbol.get(ticker);
            const active = ticker === symbol;
            const currency = row?.currency || currencyForSymbol(ticker);
            const spark = sparkBySymbol.get(ticker);
            return (
              <li key={ticker} className="flex items-stretch border-b border-hairline last:border-b-0">
                <button
                  type="button"
                  disabled={!isAvailable(ticker)}
                  onClick={() => setSymbol(ticker)}
                  className={cn(
                    "pressable flex min-h-16 min-w-0 flex-1 items-center gap-3 px-5 py-2.5 text-left",
                    active ? "bg-primary/10" : "hover:bg-surface-2",
                  )}
                >
                  <span className="min-w-0 flex-1">
                    <span
                      className={cn(
                        "block truncate font-mono text-body font-semibold",
                        active ? "text-primary" : "text-ink",
                      )}
                    >
                      {ticker}
                    </span>
                    <span
                      className={cn(
                        "block font-mono text-small font-medium tabular-nums",
                        changeClass(row?.change_pct),
                      )}
                    >
                      {isUnpublished(ticker) ? (locale === "vi" ? "Chưa công bố" : "Unpublished")
                        : loading ? "…" : !isAvailable(ticker) ? (locale === "vi" ? "Chưa xác minh" : "Unverified")
                        : row
                        ? formatSignedPercent(row.change_pct)
                        : query.isFetching
                          ? "…"
                          : locale === "vi"
                            ? "Chưa có bar"
                            : "No bar"}
                    </span>
                  </span>

                  <Sparkline
                    values={spark ?? []}
                    width={56}
                    height={22}
                    className="hidden sm:block"
                  />

                  <span className="shrink-0 text-right">
                    <span className="block font-mono text-body font-semibold tabular-nums text-ink">
                      {row ? formatPrice(row.close, currency) : "—"}
                    </span>
                    <span className="block font-mono text-label text-muted">
                      {row?.timestamp?.slice(0, 10) ?? "—"}
                    </span>
                  </span>
                </button>
                <button
                  type="button"
                  onClick={() => remove(ticker)}
                  className="flex w-10 shrink-0 items-center justify-center text-muted hover:bg-surface-2 hover:text-ink"
                  aria-label={locale === "vi" ? `Gỡ ${ticker}` : `Remove ${ticker}`}
                >
                  <X size={14} />
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
