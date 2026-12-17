import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, ApiEnvelope } from "@/api/client";
import { useI18n } from "@/lib/i18n";

type Member = {
  symbol: string; decision: string; mode?: string; watermark?: string;
  warnings: string[]; issues: string[]; repaired: string[]; missing: string[];
};
type Report = {
  enabled: boolean; head?: string;
  recent: { id: string; started: string; status: string }[];
  batch?: { id: string; status: string; summary: { approved: number; repaired: number; missing: number } };
  tasks: { stage: string; attempt: number; elapsed_seconds: number; budget_seconds?: number; over_budget?: boolean; status: string; metrics?: { errors?: number; exception?: string } }[];
  members: Member[];
};

export function SnapshotPanel() {
  const vi = useI18n().locale === "vi";
  const [batch, choose] = useState("");
  const [filter, search] = useState("");
  const [symbol, inspect] = useState("");
  const report = useQuery({
    queryKey: ["lake-batches", batch],
    queryFn: async () => (await api.get<ApiEnvelope<Report>>("/quality/batches",
      { params: { batch: batch || undefined } })).data.data,
    refetchInterval: 30000,
  });
  const data = report.data;
  const id = data?.batch?.id;
  const lineage = useQuery({
    queryKey: ["lake-lineage", id, symbol],
    enabled: Boolean(id && symbol),
    queryFn: async () => (await api.get<ApiEnvelope<unknown>>("/quality/lineage",
      { params: { batch: id, symbol } })).data.data,
  });
  if (report.isError) return <p role="alert">{vi ? "Không đọc được lịch sử công bố." : "Publication history unavailable."}</p>;
  if (!data?.enabled) return null;
  const members = data.members ?? [];
  const summary = data.batch?.summary;
  const matches = members.filter(m => [m.symbol, m.decision, ...m.issues, ...m.warnings]
    .join(" ").toLowerCase().includes(filter.trim().toLowerCase()))
    .sort((a, b) => Number(a.decision === "PASS") - Number(b.decision === "PASS") || a.decision.localeCompare(b.decision));
  return <section className="min-w-0 space-y-4 rounded-lg border border-hairline bg-surface-2 p-5">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h2 className="font-semibold">{vi ? "Công bố dữ liệu Gold" : "Gold publications"}</h2>
      <select className="max-w-full rounded border border-hairline bg-surface-2 p-2 text-sm"
        aria-label={vi ? "Chọn lô dữ liệu" : "Select batch"} value={batch}
        onChange={e => { choose(e.target.value); inspect(""); search(""); }}>
        <option value="">{vi ? "Lần chạy mới nhất" : "Latest run"}</option>
        {data.recent.map(r => <option key={r.id} value={r.id}>{r.started} UTC · {r.id.slice(0, 8)} · {r.status}</option>)}
      </select>
    </div>
    <p className="text-sm text-muted">{vi ? "Đang phục vụ" : "Serving"} <code>{data.head?.slice(0, 12) ?? "—"}</code>
      {id && <> · {vi ? "Đang xem" : "Viewing"} <code>{id.slice(0, 12)}</code> · {data.batch?.status}</>}</p>
    {id && <><div className="flex flex-wrap gap-2">
      {data.tasks.map(t => <span key={t.stage + t.attempt}
        className={"rounded border border-hairline px-2 py-1 text-xs " + (t.status === "FAILED" || t.over_budget ? "text-negative" : "")}>
        {t.stage} #{t.attempt} · {t.status} · {t.elapsed_seconds}s
        {t.budget_seconds && ` / ${t.budget_seconds}s`}
        {t.over_budget && (vi ? " · Quá thời gian mục tiêu" : " · Over target")}
        {" "}{t.metrics?.exception}
        {!!t.metrics?.errors && " · " + t.metrics.errors + (vi ? " lỗi" : " errors")}
      </span>)}
    </div>
    {!!members.length && <>
      <p className="text-sm">{summary?.approved}/{members.length} {vi ? "mã đạt" : "approved"}
        {" · "}{members.filter(m => m.decision === "FAIL").length} {vi ? "cách ly" : "quarantined"}
        {" · "}{summary?.repaired}/{summary?.missing} {vi ? "phiên thiếu đã khôi phục" : "gaps repaired"}</p>
      <input type="search" value={filter} onChange={e => search(e.target.value)}
        placeholder={vi ? "Tìm mã, trạng thái hoặc lỗi" : "Symbol, status or issue"}
        aria-label={vi ? "Lọc mã" : "Filter symbols"} className="w-full rounded border border-hairline bg-transparent p-2 text-sm" />
      <div className="max-h-64 overflow-auto"><table className="w-full text-left text-sm">
        <thead><tr>{(vi ? ["Truy vết", "Kết quả", "Xử lý", "Phiên UTC", "Chi tiết"] :
          ["Lineage", "Decision", "Mode", "Bar UTC", "Details"]).map(h => <th key={h} className="p-2">{h}</th>)}</tr></thead>
        <tbody>{matches.map(m => <tr key={m.symbol} className="border-t border-hairline">
          <td className="p-2"><button className="text-primary underline" onClick={() => inspect(m.symbol)}>{m.symbol}</button></td>
          <td className={m.decision === "FAIL" ? "text-negative" : ""}>{m.decision}</td>
          <td>{m.mode}</td><td>{m.watermark?.slice(0, 10)}</td>
          <td>{[...m.issues, ...m.warnings, ...m.missing, ...m.repaired].join(", ")}</td>
        </tr>)}</tbody></table></div>
      {symbol && <div><button onClick={() => inspect("")}>{symbol} ×</button>
        <pre className="mt-2 max-h-64 overflow-auto text-xs">{lineage.isError ?
          (vi ? "Không truy vết được." : "Lineage unavailable.") : JSON.stringify(lineage.data, null, 2) ?? "…"}</pre></div>}
    </>}</>}
  </section>;
}
