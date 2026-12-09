import { useCallback, useEffect, useState } from "react";

const STORAGE_KEY = "anchor.watchlist";

function readStored(): string[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as unknown;
    if (!Array.isArray(parsed)) return [];
    return [
      ...new Set(
        parsed
          .map((item) => String(item).trim().toUpperCase())
          .filter((item) => item.length > 0 && item.length <= 16),
      ),
    ];
  } catch {
    return [];
  }
}

function writeStored(symbols: string[]) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(symbols));
}

/** User-picked tickers, stored in this browser. Not a product-wide fixed list. */
export function useWatchlist() {
  const [symbols, setSymbols] = useState<string[]>(() =>
    typeof window === "undefined" ? [] : readStored(),
  );

  useEffect(() => {
    const onStorage = (event: StorageEvent) => {
      if (event.key === STORAGE_KEY) setSymbols(readStored());
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  const add = useCallback((symbol: string) => {
    const next = symbol.trim().toUpperCase();
    if (!next) return;
    setSymbols((current) => {
      if (current.includes(next)) return current;
      const updated = [...current, next];
      writeStored(updated);
      return updated;
    });
  }, []);

  const remove = useCallback((symbol: string) => {
    const target = symbol.trim().toUpperCase();
    setSymbols((current) => {
      const updated = current.filter((item) => item !== target);
      writeStored(updated);
      return updated;
    });
  }, []);

  return { symbols, add, remove };
}
