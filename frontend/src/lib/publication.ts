type Report = {
  enabled: boolean;
  head?: string | null;
  batch?: { id: string; committed?: string | null };
  members?: { symbol: string; version?: string | null; decision: string }[];
};

// The latest run may still be building. Only the committed head serves quotes.
export function publishedSymbols(configured: string[] | undefined, latest?: Report, pinned?: Report) {
  if (!configured || !latest) return undefined;
  if (latest.enabled === false || latest.head === null) return configured;
  const report = latest.batch?.id === latest.head ? latest : pinned;
  if (!latest.head || !report?.enabled || report.head !== latest.head ||
      report.batch?.id !== latest.head || !report.batch.committed || !report.members) return undefined;

  const approved = new Set(report.members.filter(m =>
    m.version && (m.decision === "PASS" || m.decision === "WARNING")
  ).map(m => m.symbol));
  return configured.filter(s => approved.has(s));
}
