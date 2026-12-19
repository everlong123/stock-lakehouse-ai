// Tìm và chọn mã để các truy vấn của trang dùng đúng công cụ tài chính.
import { useEffect, useId, useMemo, useRef, useState } from "react";
import { useI18n } from "@/lib/i18n";
import { Search, X } from "lucide-react";
import { cn } from "@/lib/utils";
import { useMarket } from "@/hooks/useMarket";

interface SymbolSearchProps {
  value: string;
  exclude?: readonly string[];
  onSelect: (symbol: string) => void;
  placeholder?: string;
  className?: string;
}

export function SymbolSearch({
  value,
  exclude,
  onSelect,
  placeholder = "Mã chứng khoán",
  className,
}: SymbolSearchProps) {
  // useState trả về một cặp. query là giá trị của lần hiển thị hiện tại, setQuery yêu cầu React cập
  // nhật giá trị và vẽ lại giao diện.
  const vi = useI18n().locale === "vi";
  const { symbols, loading, unavailable, isUnpublished } = useMarket();
  const listId = useId();
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const needle = query.trim().toUpperCase();
  const blocked = isUnpublished(needle);
  const [highlight, setHighlight] = useState<number | null>(null);
  const cursor = highlight ?? (blocked ? -1 : 0);
  // useRef giữ rootRef qua nhiều lần hiển thị. Đọc hoặc gán .current để lấy hoặc đổi giá trị đang giữ.
  const rootRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  // The matches, in the lakehouse's own order, capped so the empty query
  // does not render the whole universe.
  // Tạo danh sách mã khớp với từ khóa tìm kiếm.
  const matches = useMemo(() => {
    const choices = exclude ? symbols.filter(s => !exclude.includes(s)) : symbols;
    const list = needle
      ? choices.filter((symbol) => symbol.includes(needle))
          .sort((a, b) => Number(b === needle) - Number(a === needle)
            || Number(b.startsWith(needle)) - Number(a.startsWith(needle)))
      : choices;
    return list.slice(0, 40);
  }, [needle, symbols, exclude]);

  // Close the dropdown when the pointer lands outside the widget.
  // useEffect chạy phần xử lý sau khi React cập nhật giao diện. Mảng phụ thuộc ở cuối quyết định khi
  // nào hiệu ứng cần chạy lại.
  useEffect(() => {
    if (!open) return;
    // Khi người dùng bấm bên ngoài vùng tìm mã, đóng danh sách gợi ý.
    const onPointerDown = (event: MouseEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onPointerDown);
    return () => document.removeEventListener("mousedown", onPointerDown);
  }, [open]);

  // The highlighted row follows the filtered list.
  useEffect(() => setHighlight(null), [query, open, blocked]);
  useEffect(() => {
    if (open) document.getElementById(listId + cursor)?.scrollIntoView({ block: "nearest" });
  }, [open, cursor, listId]);

  // Xác nhận mã được chọn và cập nhật trạng thái tìm kiếm.
  const commit = (symbol: string) => {
    onSelect(symbol);
    setQuery("");
    setOpen(false);
    inputRef.current?.blur();
  };

  return (
    <div ref={rootRef} onBlur={(event) => {
      if (!event.currentTarget.contains(event.relatedTarget)) {
        setOpen(false);
        setQuery("");
      }
    }} className={cn("relative w-full", className)}>
      <label className="flex h-10 items-center gap-2.5 rounded-lg border border-hairline bg-surface-2 px-3 transition-colors focus-within:border-primary focus-within:bg-surface focus-within:ring-2 focus-within:ring-primary/20">
        <Search size={16} className="shrink-0 text-muted" aria-hidden="true" />
        <span className="sr-only">{placeholder}</span>
        {value && !open && (
          <span aria-hidden className="shrink-0 text-small font-semibold text-ink md:border-r md:border-hairline md:pr-2.5">
            {value}
          </span>
        )}
        <input
          ref={inputRef}
          value={open ? query : ""}
          placeholder={placeholder}
          aria-label={value ? placeholder + " · " + value : placeholder}
          role="combobox"
          aria-expanded={open}
          aria-autocomplete="list"
          aria-controls={open ? listId : undefined}
          aria-activedescendant={open && matches[cursor] ? listId + cursor : undefined}
          onChange={(event) => {
            setHighlight(null);
            setQuery(event.target.value.toUpperCase());
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onClick={() => setOpen(true)}
          onKeyDown={(event) => {
            if (event.key === "ArrowDown") {
              event.preventDefault();
              setOpen(true);
              setHighlight(Math.min(cursor + 1, matches.length - 1));
            } else if (event.key === "ArrowUp") {
              event.preventDefault();
              setHighlight(Math.max(cursor - 1, blocked ? -1 : 0));
            } else if (event.key === "Enter") {
              event.preventDefault();
              const pick = matches[cursor];
              if (open && pick) commit(pick);
            } else if (event.key === "Escape") {
              setOpen(false);
              setQuery("");
            }
          }}
          className={cn(
            "min-w-0 flex-1 bg-transparent font-mono text-small font-semibold text-ink outline-none placeholder:font-sans placeholder:font-normal placeholder:text-muted",
            value && !open && "max-md:placeholder:text-transparent",
          )}
          autoComplete="off"
          spellCheck={false}
        />
        {open && query ? (
          <button
            type="button"
            onClick={() => {
              setQuery("");
              inputRef.current?.focus();
            }}
            aria-label={vi ? "Xoá tìm kiếm" : "Clear search"}
            className="flex h-6 w-6 shrink-0 items-center justify-center rounded text-muted hover:text-ink"
          >
            <X size={14} />
          </button>
        ) : null}
      </label>

      {open ? (
        <div className="absolute left-0 right-0 top-[calc(100%+4px)] z-50 max-h-[min(20rem,55dvh)] min-w-48 overflow-y-auto rounded-lg border border-hairline bg-elevated shadow-popover">
          {blocked && (
            <p role="status" className="border-b border-hairline px-3 py-2 text-small text-muted">
              <strong className="text-ink">{needle}</strong>
              {vi ? " chưa có dữ liệu được duyệt trong đợt này." : " has no approved data in this release."}
            </p>
          )}
          {matches.length === 0 && !blocked ? (
            <p className="px-3 py-3 text-small text-muted">
              {loading ? (vi ? "Đang tải mã…" : "Loading symbols…")
                : unavailable ? (vi ? "Không tải được danh sách mã." : "Symbol list unavailable.")
                : (vi ? "Không tìm thấy mã." : "No matching symbols.")}
            </p>
          ) : (
            <ul role="listbox" id={listId} aria-label={placeholder}>
              {matches.map((symbol, index) => {
                const active = symbol === value;
                return (
                  <li key={symbol} id={listId + index} role="option" aria-selected={index === cursor}
                    onMouseDown={(event) => event.preventDefault()}
                    onMouseMove={() => { if (!blocked) setHighlight(index); }}
                      onClick={() => commit(symbol)}
                      className={cn(
                        "flex min-h-10 w-full cursor-pointer items-center justify-between gap-3 px-3 text-left transition-colors",
                        index === cursor ? "bg-primary/10" : "hover:bg-surface-2",
                      )}
                    >
                      <span
                        className={cn(
                          "font-mono text-small font-semibold",
                          active ? "text-primary" : "text-ink",
                        )}
                      >
                        {symbol}
                      </span>
                      {active ? (
                        <span className="font-mono text-label uppercase text-primary">
                          {vi ? "đang xem" : "selected"}
                        </span>
                      ) : null}
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      ) : null}
    </div>
  );
}
