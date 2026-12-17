import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, ApiEnvelope } from "@/api/client";
import { useI18n } from "@/lib/i18n";

type Member = {
  symbol: string; version?: string; decision: string; mode?: string; watermark?: string;
  expected?: number; consistent?: boolean; rule_version?: string;
  rejected?: number; checked_count?: number; invalid?: number; duplicate_count?: number; updated_rows?: number;
  warnings: string[]; issues: string[]; repaired: string[]; missing: string[];
};
type Report = {
  enabled: boolean; head?: string;
  recent: { id: string; started: string; status: string }[];
  batch?: { id: string; committed?: string; status: string; summary: { approved: number; repaired: number; missing: number } };
  tasks: { stage: string; attempt: number; elapsed_seconds: number; budget_seconds?: number; over_budget?: boolean; status: string; metrics?: { [key:string]: number | string | undefined; errors?: number; exception?: string } }[];
  members: Member[];
};

export function SnapshotPanel({onOpen}: {onOpen: (symbol:string, version:string) => void}) {
  const vi = useI18n().locale === "vi";
  const [batch, choose] = useState("");
  const [page, paginate] = useState(0);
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
  const done = data.recent.filter(r=>["SUCCESS","FAILED","PARTIAL_SUCCESS"].includes(r.status));
  const count = done.filter(r=>r.status==="SUCCESS").length;
  const selected = members.find(m=>m.symbol===symbol);
  const ratio = (n?:number,bad?:number) => n && bad!=null ? ((n-bad)*100/n).toFixed(1)+"%" : "—";
  const metricNames: Record<string,string> = {
    received_rows:"Nhận",new_rows:"Mới",updated_rows:"Điều chỉnh",rejected:"Từ chối",filtered_rows:"Lọc",duplicates:"Trùng",
    silver_input:"Đầu vào",silver_rows:"Đầu ra",invalid:"Lỗi",duplicate_count:"Trùng",
    gold_input:"Đầu vào",rows:"Số dòng",unconfirmed:"Chưa xác nhận",retries:"Thử lại",data_errors:"Lỗi dữ liệu"
  };
  const matches = members.filter(m => [m.symbol, m.decision, ...m.issues, ...m.warnings]
    .join(" ").toLowerCase().includes(filter.trim().toLowerCase()))
    .sort((a, b) => Number(a.decision === "PASS") - Number(b.decision === "PASS") || a.decision.localeCompare(b.decision));
  return <section className="min-w-0 space-y-4 rounded-lg border border-hairline bg-surface-2 p-5">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h2 className="font-semibold">{vi ? "Công bố dữ liệu Gold" : "Gold publications"}</h2>
      <select className="max-w-full rounded border border-hairline bg-surface-2 p-2 text-sm"
        aria-label={vi ? "Chọn lô dữ liệu" : "Select batch"} value={batch}
        onChange={e => { choose(e.target.value); inspect(""); search(""); paginate(0); }}>
        <option value="">{vi ? "Lần chạy mới nhất" : "Latest run"}</option>
        {data.recent.map(r => <option key={r.id} value={r.id}>{r.started} UTC · {r.id.slice(0, 8)} · {r.status}</option>)}
      </select>
    </div>
    <p className="text-sm text-muted">{vi ? "Đang phục vụ" : "Serving"} <code>{data.head?.slice(0, 12) ?? "—"}</code>
      {id && <> · {vi ? "Đang xem" : "Viewing"} <code>{id.slice(0, 12)}</code> · {data.batch?.status}</>}</p>
    {!id && <p className="text-sm text-muted">{vi?"Chưa có lô nào trong catalog. Có thể tra cứu các bản Gold cũ ở trên.":"No catalog batches yet. Legacy versions are available above."}</p>}
    {!!done.length && <p className="text-sm">{vi?"Thành công toàn bộ":"Fully successful"} · {count}/{done.length} ({ratio(done.length,done.length-count)}) · {done.filter(r=>r.status==="PARTIAL_SUCCESS").length} {vi?"lô đạt một phần":"partial runs"}</p>}
    {id && <><div className="flex flex-wrap gap-2">
      {data.tasks.map(t => <span key={t.stage + t.attempt}
        className={"rounded border border-hairline px-2 py-1 text-xs " + (t.status === "FAILED" || t.over_budget ? "text-negative" : "")}>
        {t.stage} #{t.attempt} · {t.status} · {t.elapsed_seconds}s
        {t.budget_seconds && ` / ${t.budget_seconds}s`}
        {t.over_budget && (vi ? " · Quá thời gian mục tiêu" : " · Over target")}
        {" "}{t.metrics?.exception}
        {!!t.metrics?.errors && " · " + t.metrics.errors + (vi ? " lỗi" : " errors")}
        <span className="block text-muted">{Object.entries(t.metrics || {}).filter(([key])=>key in metricNames)
          .map(([key,value])=>(vi?metricNames[key]:key)+" "+value).join(" · ")}</span>
      </span>)}
    </div>
    {!!members.length && <>
      <p className="text-sm">{summary?.approved}/{members.length} {vi ? "mã đạt" : "approved"}
        {" · "}{members.filter(m => m.decision === "FAIL").length} {vi ? "cách ly" : "quarantined"}
        {" · "}{summary?.repaired}/{summary?.missing} {vi ? "phiên thiếu đã khôi phục" : "gaps repaired"}</p>
      <input type="search" value={filter} onChange={e => {search(e.target.value); paginate(0);}}
        placeholder={vi ? "Tìm mã, trạng thái hoặc lỗi" : "Symbol, status or issue"}
        aria-label={vi ? "Lọc mã" : "Filter symbols"} className="w-full rounded border border-hairline bg-transparent p-2 text-sm" />
      <div className="max-h-64 overflow-auto"><table className="w-full whitespace-nowrap text-left text-sm tabular-nums">
        <thead><tr>{(vi ? ["Mã", "Kết quả", "Đủ phiên", "Bronze loại", "Hợp lệ Silver", "Trùng", "Điều chỉnh", "Khớp 3 tầng", "Xử lý", "Mốc UTC", "Chi tiết"] :
          ["Symbol", "Decision", "Coverage", "Bronze rejected", "Silver validity", "Duplicates", "Revisions", "Layers match", "Mode", "Bar UTC", "Details"]).map(h => <th key={h} className="p-2">{h}</th>)}</tr></thead>
        <tbody>{matches.slice(page*50,page*50+50).map(m => <tr key={m.symbol} className="border-t border-hairline">
          <td className="p-2"><button className="text-primary underline" onClick={() => inspect(m.symbol)}>{m.symbol}</button></td>
          <td className={m.decision === "FAIL" ? "text-negative" : ""}>{m.decision}</td>
          <td>{ratio(m.expected,m.missing.length)}</td>
          <td className={m.rejected ? "text-negative" : ""}>{m.rejected ?? "—"}</td>
          <td>{ratio(m.checked_count,m.invalid)}</td>
          <td>{m.duplicate_count ?? "—"}</td><td>{m.updated_rows ?? "—"}</td>
          <td>{m.consistent?(vi?"Đạt":"Pass"):"—"}</td>
          <td>{m.mode}</td><td>{m.watermark?.slice(0, 10)}</td>
          <td>{[...m.issues, ...m.warnings, ...m.missing, ...m.repaired].join(", ")}</td>
        </tr>)}</tbody></table></div>
      <div className="flex items-center gap-3 text-sm">
        <button disabled={!page} onClick={()=>paginate(p=>p-1)}>← {vi?"Trước":"Previous"}</button>
        <span>{matches.length ? page+1 : 0}/{Math.ceil(matches.length/50)} · {matches.length} {vi?"mã":"symbols"}</span>
        <button disabled={(page+1)*50>=matches.length} onClick={()=>paginate(p=>p+1)}>{vi?"Sau":"Next"} →</button>
      </div>
      <p className="text-xs text-muted">{vi?"Đủ phiên theo các ngày đã xác minh tại sàn. Hợp lệ trên các dòng Silver đã kiểm tra. Dấu — là chưa đo.":"Coverage uses verified venue dates. Validity uses checked Silver rows. A dash indicates no measurement."}</p>
      {symbol && <div><button onClick={() => inspect("")}>{symbol} ×</button>
        <p className="text-sm">{selected?.rule_version} · {selected?.missing.length
          ? (vi?"Kiểm tra nguồn và nạp bù phiên thiếu.":"Check the provider and repair missing sessions.")
          : selected?.decision==="PASS" ? (vi?"Đạt kiểm tra.":"Checks passed.")
          : (vi?"Kiểm tra dữ liệu cách ly và đối chiếu nguồn trước khi chạy lại.":"Review quarantined rows and source data before retrying.")}</p>
        {!!selected?.rejected && <p className="text-sm text-negative">{vi
          ? `Bronze đã loại ${selected.rejected} dòng. Kiểm tra giá gốc và lý do cách ly trước khi nạp lại.`
          : `Bronze rejected ${selected.rejected} rows. Check raw prices and quarantine reasons before retrying.`}</p>}
        <button className="my-2 text-sm text-primary underline" onClick={() =>
          onOpen(symbol, data.batch?.committed && selected?.decision !== "FAIL" ? selected?.version || "" : "")
        }>{data.batch?.committed && selected?.decision !== "FAIL" && selected?.version
          ? (vi?"Xem phiên bản Gold của lô này":"Inspect this batch’s Gold version")
          : (vi?"Xem bản Gold đang phục vụ":"Inspect the serving Gold version")}</button>
        <pre className="mt-2 max-h-64 overflow-auto text-xs">{lineage.isError ?
          (vi ? "Không truy vết được." : "Lineage unavailable.") : JSON.stringify(lineage.data, null, 2) ?? "…"}</pre></div>}
    </>}</>}
  </section>;
}
