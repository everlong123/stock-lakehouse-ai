import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { fetchSymbols } from "@/api/stocks";
import { useMarket } from "@/hooks/useMarket";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

// Hiển thị danh mục mã để người dùng tìm và chọn mã cần xem.
export function SymbolUniverse() {
  const { symbol, setSymbol } = useMarket();
  const { locale } = useI18n();
  // useState trả về một cặp. query là giá trị của lần hiển thị hiện tại, setQuery yêu cầu React cập
  // nhật giá trị và vẽ lại giao diện.
  const [query, setQuery] = useState("");
  // useQuery quản lý việc tải dữ liệu. queryKey nhận diện kết quả trong bộ nhớ đệm, queryFn là hàm
  // được gọi để lấy dữ liệu.
  const symbolsQuery = useQuery({
    queryKey: ["symbols", "universe-v2"],
    queryFn: fetchSymbols,
    staleTime: 5 * 60 * 1000,
  });
  const symbols = [...new Set(symbolsQuery.data?.symbols ?? [])];
  // Toán tử ?? dùng symbols.length khi symbolsQuery.data?.configured_count có giá trị null hoặc
  // undefined. Các giá trị như 0 vẫn được giữ.
  const count = symbolsQuery.data?.configured_count ?? symbols.length;
  const groups = symbolsQuery.data?.groups;

  // useMemo giữ lại kết quả tính filtered giữa các lần hiển thị khi các giá trị phụ thuộc còn như cũ.
  const filtered = useMemo(() => {
    const needle = query.trim().toUpperCase();
    if (!needle) return symbols;
    return symbols.filter((item) => item.includes(needle));
  }, [query, symbols]);

  return (
    <details className="rounded-lg border border-hairline bg-surface px-4 py-3">
      <summary className="cursor-pointer text-small font-medium text-ink">
        {locale === "vi" ? `Đang xem ${symbol} · Chọn mã khác` : `Viewing ${symbol} · Change symbol`}
      </summary>
      <div className="my-3 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="text-small font-semibold uppercase tracking-wide text-muted">
            {locale === "vi" ? "Danh sách mã đang hỗ trợ" : "Supported tickers"}
          </h2>
          <p className="mt-1 text-small text-ink">
            {locale === "vi"
              ? `${count} mã trong danh mục. Nhập một phần mã để tìm nhanh.`
              : `${count} tickers with recent source bars. Pick one to load.`}
          </p>
          {groups ? (
            <p className="mt-1 font-mono text-label text-muted">
              {locale === "vi" ? "Quốc tế" : "Global"} {groups.global} · VN {groups.vn} · {locale === "vi" ? "Tiền mã hóa" : "Crypto"} {groups.crypto} · {locale === "vi" ? "Chỉ số" : "Indices"} {groups.index}
            </p>
          ) : null}
        </div>
        <input
          aria-label={locale === "vi" ? "Lọc mã" : "Filter tickers"}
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
                  aria-pressed={item === symbol}
                  onClick={(event) => {
                    const details = event.currentTarget.closest("details");
                    if (details) {
                      details.open = false;
                      details.querySelector("summary")?.focus();
                    }
                    setQuery("");
                    setSymbol(item);
                  }}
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
    </details>
  );
}
