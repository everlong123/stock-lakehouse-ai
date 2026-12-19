import { api, type ApiEnvelope } from "@/api/client";

type Member = {
  symbol: string; version?: string; decision: string; mode?: string; watermark?: string;
  expected?: number; consistent?: boolean; rule_version?: string;
  rejected?: number; checked_count?: number; invalid?: number; duplicate_count?: number; updated_rows?: number;
  warnings: string[]; issues: string[]; repaired: string[]; missing: string[]; no_trade: string[];
};
type Report = {
  enabled: boolean; head?: string;
  recent: { id: string; started: string; status: string }[];
  batch?: { id: string; committed?: string; status: string; summary: { approved: number; repaired: number; missing: number; no_trade?: number } };
  tasks: { stage: string; attempt: number; elapsed_seconds: number; budget_seconds?: number; over_budget?: boolean; status: string; metrics?: { [key:string]: number | string | undefined; errors?: number; exception?: string } }[];
  members: Member[];
};

export function batchQuery(batch = "") {
  return {
    queryKey: ["lake-batches", batch],
    queryFn: async ({ signal }: { signal: AbortSignal }) =>
      (await api.get<ApiEnvelope<Report>>("/quality/batches", {
        params: { batch: batch || undefined }, signal,
      })).data.data,
    retry: 1,
  };
}
