import { createContext, ReactNode, useContext, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { fetchSymbols } from "@/api/stocks";
import { batchQuery } from "@/api/snapshots";
import { publishedSymbols } from "@/lib/publication";

function useMarketSelection() {
  const [symbol, select] = useState("AAPL");
  const [interval, setInterval] = useState("1d");
  const universe = useQuery({
    queryKey: ["symbols"], queryFn: fetchSymbols, staleTime: 300_000, retry: 1,
  });
  const latest = useQuery({
    ...batchQuery(), refetchInterval: 60_000, refetchOnWindowFocus: true,
  });
  const head = latest.data?.head;
  const needHead = !!head && latest.data?.batch?.id !== head;
  const pinned = useQuery({
    ...batchQuery(head || ""), enabled: needHead, refetchOnWindowFocus: true,
    refetchInterval: needHead ? 60_000 : false,
  });
  const loading = universe.isLoading || latest.isLoading || (needHead && pinned.isLoading);
  const failed = universe.isError || latest.isError || (needHead && pinned.isError);
  const catalog = universe.data;
  const published = useMemo(() => failed ? undefined :
    publishedSymbols(catalog?.symbols, latest.data, pinned.data),
    [catalog, failed, latest.data, pinned.data]);
  return useMemo(() => {
    const available = new Set(published);
    const isAvailable = (ticker: string) => available.has(ticker);
    return {
      symbol, interval, setInterval, catalog, symbols: published ?? [], loading,
      unavailable: !loading && !published,
      isAvailable,
      isUnpublished: (ticker: string) => !!published && !isAvailable(ticker)
        && !!catalog?.symbols.includes(ticker),
      setSymbol: (ticker: string) => { if (isAvailable(ticker)) select(ticker); },
    };
  }, [symbol, interval, catalog, published, loading]);
}

const MarketContext = createContext<ReturnType<typeof useMarketSelection> | null>(null);

export function MarketProvider({ children }: { children: ReactNode }) {
  const value = useMarketSelection();
  return <MarketContext.Provider value={value}>{children}</MarketContext.Provider>;
}

export function useMarket() {
  const ctx = useContext(MarketContext);
  if (!ctx) throw new Error("useMarket must be used within MarketProvider");
  return ctx;
}
