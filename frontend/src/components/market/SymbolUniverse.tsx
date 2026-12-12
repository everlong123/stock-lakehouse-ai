import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { fetchSymbols } from "@/api/stocks";
import { useMarket } from "@/hooks/useMarket";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

export function SymbolUniverse() {
  const { symbol, setSymbol } = useMarket();
  const { locale } = useI18n();
  const [query, setQuery] = useState("");
  const symbolsQuery = useQuery({
    queryKey: ["symbols", "universe-v2"],
    queryFn: fetchSymbols,
    staleTime: 5 * 60 * 1000,
  });
  const symbols = [...new Set(symbolsQuery.data?.symbols ?? [])];
  const count = symbolsQuery.data?.configured_count ?? symbols.length;
  const groups = symbolsQuery.data?.groups;

  const filtered = useMemo(() => {
    const needle = query.trim().toUpperCase();
    if (!needle) return symbols;
    return symbols.filter((item) => item.includes(needle));
  }, [query, symbols]);

  return (
    <section className="rounded-lg border border-hairline bg-surface p-4">
      <div className="mb-3 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="text-small font-semibold uppercase tracking-wide text-muted">
            {locale === "vi" ? "Danh sách mã đang hỗ trợ" : "Supported tickers"}
          </h2>
          <p className="mt-1 text-small text-ink">
            {locale === "vi"
              ? `${count} mã đã rà soát nguồn còn nến gần đây. Chọn một mã để xem dữ liệu.`
              : `${count} tickers with recent source bars. Pick one to load.`}
          </p>
          {groups ? (
            <p className="mt-1 font-mono text-label text-muted">
              Global {groups.global} · VN {groups.vn} · Crypto {groups.crypto} · Index {groups.index}
            </p>
          ) : null}
        </div>
        <input
          value={query}
          onChange={(event) => setQuery(event.target.value.toUpperCase())}
          placeholder={locale === "vi" ? "Lọc mã…" : "Filter…"}
          className="h-9 w-44 rounded-md border border-hairline bg-surface-2 px-3 font-mono text-small text-ink"
        />
      </div>
      {symbolsQuery.isError ? (
        <p className="text-small text-negative">
          {locale === "vi" ? "Không tải được danh sách mã." : "Could not load the ticker list."}
        </p>
      ) : (
        <div className="max-h-56 overflow-auto">
          <ul className="flex flex-wrap gap-1.5">
            {filtered.map((item) => (
              <li key={item}>
                <button
                  type="button"
                  onClick={() => setSymbol(item)}
                  className={cn(
                    "rounded border px-2 py-1 font-mono text-label",
                    item === symbol
                      ? "border-primary bg-primary/10 text-primary"
                      : "border-hairline bg-surface-2 text-ink hover:border-primary/40",
                  )}
                >
                  {item}
                </button>
              </li>
            ))}
          </ul>
          {filtered.length === 0 ? (
            <p className="text-small text-muted">
              {locale === "vi" ? "Không có mã khớp." : "No matching tickers."}
            </p>
          ) : null}
        </div>
      )}
    </section>
  );
}
