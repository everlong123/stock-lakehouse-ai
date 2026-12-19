export type PriceBasis = {
  latest_session?: string | null;
  close?: number | null;
  data_version?: string | null;
  data_status?: string;
  missing_sessions?: number | null;
};

export type ForecastBasis = {
  input_session?: string | null;
  reference_close?: number | null;
  data_version?: string | null;
};

export function matchesPrice(quote: PriceBasis, other: PriceBasis) {
  if (!quote.latest_session || quote.latest_session !== other.latest_session) return false;
  if (quote.data_version && other.data_version && quote.data_version !== other.data_version) return false;
  if (quote.close == null || other.close == null) return false;
  return Math.abs(quote.close - other.close) <= Math.max(1, Math.abs(quote.close)) * 1e-8;
}

export function distinctInputs(rows: ForecastBasis[]) {
  const inputs = new Map<string, PriceBasis>();
  for (const row of rows) {
    const input = {latest_session: row.input_session, close: row.reference_close, data_version: row.data_version};
    inputs.set(JSON.stringify(input), input);
  }
  return [...inputs.values()];
}
