export function marketFilters(params: URLSearchParams) {
  const range = params.get("range");
  const bar = params.get("bar");
  return {
    range: range === "1M" || range === "3M" || range === "6M" || range === "ALL" ? range : "1Y",
    barInterval: bar === "1w" || bar === "1mo" ? bar : "1d",
  } as const;
}

export function withMarketFilter(params: URLSearchParams, key: "range" | "bar", value: string) {
  const next = new URLSearchParams(params);
  next.set(key, value);
  return next;
}
