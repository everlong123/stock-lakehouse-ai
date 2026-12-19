import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, ApiEnvelope } from "@/api/client";
import { SnapshotPanel } from "./SnapshotPanel";
import { useMarket } from "@/hooks/useMarket";
import { useI18n } from "@/lib/i18n";

type Fields = Record<string, number | null>;
type Version = {
  version: string; snapshot?: string; published_at?: string; gold_at?: string;
  timing?: { received_at?: string; bronze_at?: string; silver_at?: string };
};
type Trace = {
  lineage_reason?: string;
  versions: Version[]; current?: string; selected?: Version; symbol: string; session?: string;
  source?: string; received_at?: string; currency: string; run_id?: string; unavailable?: boolean;
  prices?: Fields; indicators?: Fields; schema?: Record<string,string>; inputs?: Record<string,string[]>;
  row_checksum?: string; gold_partition?: string; matched_legacy?: boolean;
  bronze?: { partition: string; checksum: string; count: number; observations: Fields[] };
  silver?: { manifest: string; rule_version?: string; quality_status: string; source_count: number;
    record_count: number; duplicate_count: number; error_count: number };
  forecasts?: { model_name: string; target_session: string; input_data_end: string }[] | null;
  incidents: { snapshot: string; started: string; decision: string; issues: string[];
    warnings: string[]; missing: string[]; updated_rows?: number }[];
};

function useTrace(symbol: string, session: string, version: string, enabled = true) {
  return useQuery({
    queryKey: ["session-trace", symbol, session, version], enabled, retry: 1, gcTime: 0, refetchOnMount: "always",
    queryFn: async ({signal}) => {
      const start = performance.now();
      const response = await api.get<ApiEnvelope<Trace>>("/quality/session", {
        signal, params: { symbol, session: session || undefined, version: version || undefined }
      });
      return { ...response.data.data, apiMs: Math.round(performance.now() - start),
        arrived: Date.now(), end: performance.now() };
    },
  });
}
const field = "mt-1 block w-full rounded border border-hairline bg-surface-2 p-2 text-sm text-ink";
const detail = "cursor-pointer py-2 font-medium text-primary";

export function SessionTrace() {
  const { symbol } = useMarket();
  return <TraceExplorer key={symbol} initial={symbol} />;
}

function TraceExplorer({ initial }: { initial: string }) {
  const [selection, select] = useState({symbol: initial, version: "", key: 0});
  return <>
    <TracePanel key={selection.key} initial={selection.symbol} initialVersion={selection.version} />
    <SnapshotPanel onOpen={(symbol, version) => {
      select(previous => ({symbol, version, key: previous.key + 1}));
      requestAnimationFrame(() => document.getElementById("session-trace")?.scrollIntoView({block:"start"}));
    }} />
  </>;
}

function TracePanel({initial, initialVersion}: {initial: string; initialVersion: string}) {
  const vi = useI18n().locale === "vi";
  const [symbol, setSymbol] = useState(initial);
  const [day, setDay] = useState("");
  const [version, choose] = useState(initialVersion);
  const [other, compare] = useState("");
  const query = useTrace(symbol, day, version);
  const a = query.data;
  const baseline = useTrace(symbol, a?.session || "", other, Boolean(other && a?.session));
  const b = baseline.data;
  const [mountedAt] = useState(() => performance.now());
  const [paint, record] = useState<{end:number; at:number; ms:number}>();
  useEffect(() => {
    if (!a || a.end < mountedAt) return;
    const frame = requestAnimationFrame(() => record({end:a.end, at:Date.now(), ms: Math.round(performance.now()-a.end)}));
    return () => cancelAnimationFrame(frame);
  }, [a, mountedAt]);
  const number = (n?: number|null) => n == null ? "—" : n.toLocaleString(vi?"vi-VN":"en-US",{maximumFractionDigits:8});
  const time = (value?: string|number) => value ? new Date(value).toLocaleString(vi?"vi-VN":"en-US",{timeZone:"Asia/Ho_Chi_Minh",hour12:false}) : "—";
  const reasons: Record<string, [string, string]> = {
    session_not_in_version: ["Bản Gold này không có phiên đã chọn. Hãy kiểm tra ngày hoặc chọn bản khác.", "No bar for this session in this Gold version. Check the date or choose another version."],
    duplicate_session: ["Có nhiều dòng Gold cho cùng phiên.", "Multiple Gold bars match the session."],
    gold_manifest_missing: ["Không tìm thấy hồ sơ phiên bản Gold.", "Gold manifest unavailable."],
    legacy_session_not_unique: ["Bản Gold cũ thiếu liên kết từng dòng và không tìm được đúng một dòng Silver.", "Legacy Gold lacks a row link and no unique Silver bar was found."],
    legacy_input_mismatch: ["Chưa xác nhận được phiên bản Silver, thời gian nhận và giá trùng với dữ liệu Gold cũ.", "Could not verify the Silver version, receipt time and prices against legacy Gold."],
    silver_manifest_missing: ["Thiếu hồ sơ Silver của phiên này.", "Silver manifest unavailable."],
    bronze_reference_missing: ["Hồ sơ Silver thiếu tham chiếu Bronze có thể xác minh.", "No verifiable Bronze reference in the Silver manifest."],
    bronze_session_missing: ["Phân vùng Bronze đã liên kết thiếu phiên này.", "The linked Bronze partition has no matching session."],
  };
  const reason = reasons[a?.lineage_reason ?? ""]?.[vi ? 0 : 1];
  const missing = vi ? "Chưa có liên kết lịch sử" : "Historical link unavailable";
  const empty = vi ? "Không xác định được một bản ghi duy nhất. Kiểm tra mã, ngày giao dịch và phiên bản." : "No unique bar. Check symbol, trading day and version.";
  const v = a?.selected;
  const t = v?.timing;
  const silver = a?.silver;
  const prior = {...b?.prices,...b?.indicators};
  const labels: Record<string,string> = vi ? {open:"Mở cửa", high:"Cao nhất", low:"Thấp nhất", close:"Đóng cửa", adj_close:"Đóng cửa điều chỉnh", volume:"Khối lượng", market_return:"Lợi suất thị trường"} : {};
  const age = a?.received_at ? a.arrived-Date.parse(a.received_at) : undefined;
  const duration = t?.received_at && v?.published_at ? Date.parse(v.published_at)-Date.parse(t.received_at) : undefined;
  return <section id="session-trace" className="scroll-mt-20 min-w-0 space-y-4 rounded-lg border border-hairline bg-surface-2 p-4 text-sm sm:p-5">
    <h2 className="section-title">{vi?"Truy xuất nguồn gốc dữ liệu":"Session lineage"}</h2>
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      <form onSubmit={e => {
        e.preventDefault();
        const next = String(new FormData(e.currentTarget).get("ticker")).trim().toUpperCase();
        setSymbol(next); choose(""); compare("");
        if (next === symbol && !version) void query.refetch();
      }}>
        <label>{vi?"Mã giao dịch":"Symbol"}
          <span className="flex gap-2"><input name="ticker" defaultValue={initial} required maxLength={32}
            pattern="[a-zA-Z0-9^][a-zA-Z0-9.^=_\-]*" className={field+" min-w-0 uppercase"} />
          <button className="mt-1 rounded bg-primary px-3 font-medium text-on-primary">{vi ? "Tra cứu" : "Find"}</button></span>
        </label>
      </form>
      <label>{vi?"Ngày tại sàn · để trống xem mới nhất":"Exchange date · blank for latest"}
        <input type="date" min="1900-01-01" value={day} className={field} onChange={e=>setDay(e.target.value)} /></label>
      {[false,true].map(second=><label key={String(second)} className="min-w-0">
        {second?(vi?"So sánh với B":"Compare with B"):(vi?"Phiên bản Gold A":"Gold version A")}
        <select className={field} value={second?other:version} onChange={e=>{
          if (second) compare(e.target.value);
          else { choose(e.target.value); compare(""); }
        }}>
          <option value="">{second?"—":(vi?"Đang phục vụ":"Current")}</option>
          {a?.versions.map(x=><option value={x.version} title={x.version} key={x.version} disabled={second && x.version===v?.version}>
            {x.version.slice(0,23)}{x.version===a.current?" •":""}</option>)}
        </select>
      </label>)}
    </div>
    {query.isLoading && <p role="status">{vi?"Đang đối chiếu các tầng…":"Tracing inputs…"}</p>}
    {query.isError && version && <button className="text-primary underline" onClick={()=>{ choose(""); compare(""); }}>
      {vi?"Quay về bản đang phục vụ":"Return to the serving version"}</button>}
    {query.isError && <button className="text-negative" onClick={()=>void query.refetch()}>{vi?"Không đọc được phiên. Thử lại":"Session unavailable. Retry"}</button>}
    {a && <><p className="font-semibold">{a.symbol} · {a.session || "—"} · {a.currency} · {a.source || "—"}</p>
      {reason && <p role="status" className="text-warning">{reason}</p>}
      {!a.prices ? (!reason && <p>{a.unavailable?missing:empty}</p>) : <>
        <div className="grid gap-3 md:grid-cols-3">
          {[
            ["Bronze", a.bronze ? number(a.bronze.count)+(vi?" bản ghi gốc":" raw records") : missing, time(a.received_at)+" UTC+7"],
            ["Silver", silver ? number(silver.source_count)+" → "+number(silver.record_count)+" · "+silver.quality_status : missing,
              silver ? (vi?"Trùng / lỗi ":"Duplicates / errors ")+number(silver.duplicate_count)+" / "+number(silver.error_count) : ""],
            ["Gold", v?.version?.slice(0,23), a.forecasts == null ? (vi ? "Chưa đọc được sổ dự báo" : "Forecast ledger unavailable")
              : (vi ? "Dự báo liên kết (tối đa 20) " : "Linked forecasts (up to 20) ") + number(a.forecasts.length)]
          ].map(([name,info,sub])=><div key={name} className="rounded border border-hairline p-3">
            <strong className="text-primary">{name}</strong><p className="break-all py-1">{info}</p><span className="text-xs text-muted">{sub}</span>
          </div>)}
        </div>
        {other && !b?.prices && <p role="status">B · {baseline.isLoading?"…":baseline.isError?(vi?"Lỗi truy vấn":"Query failed"):b?.unavailable?missing:empty}</p>}
        <div className="max-h-80 overflow-auto"><table className="w-full whitespace-nowrap text-right tabular-nums">
          <thead className="sticky top-0 bg-surface-2"><tr><th className="p-2 text-left">{vi?"Trường":"Field"}</th><th>A</th>
            {other && <><th className="px-3">B</th><th>A − B</th></>}</tr></thead>
          <tbody>{Object.entries({...a.prices,...a.indicators}).map(([key,value])=>{
            const ref=prior[key];
            const delta=value!=null && ref!=null ? value-ref : null;
            return <tr key={key} className={"border-t border-hairline "+(delta?"font-semibold text-primary":"")}>
              <td className="p-2 text-left">{labels[key] || key.toUpperCase()}</td><td>{number(value)}</td>
              {other && <><td className="px-3">{number(ref)}</td><td>{number(delta)}</td></>}</tr>;
          })}</tbody></table></div>
        <details className="break-all"><summary className={detail}>{vi?"Phân vùng, giá gốc và dự báo dùng bản A":"Partitions, raw bars and forecasts using A"}</summary>
          <p>Run · {a.run_id || "—"}</p><p>Bronze · {a.bronze?.partition || missing}</p>
          {a.bronze?.observations.map((row,i)=><p key={i}>{Object.entries(row).map(([k,n])=>(labels[k]||k)+" "+number(n)).join(" · ")}</p>)}
          <p>SHA-256 · {a.bronze?.checksum || "—"}</p>
          <p>Silver · {silver?.manifest || missing} · {silver?.rule_version || "—"}</p>
          {a.matched_legacy && <p>{vi?"Đối chiếu bản cũ qua mã manifest, thời điểm thu thập và OHLCV.":"Legacy match by manifest, receipt and OHLCV."}</p>}
          <p>Gold · {a.gold_partition}</p><p>SHA-256 · {a.row_checksum}</p><p>Snapshot · {v?.snapshot || missing}</p>
          {a.forecasts?.map((f,i)=><p key={i}>{f.model_name} · {f.input_data_end} UTC → {f.target_session}</p>)}
        </details>
        <details><summary className={detail}>{vi?"Độ trễ và thời gian xử lý":"Timing and latency"} · UTC+7</summary>
          <div className="grid gap-2 sm:grid-cols-2">
            <p>{vi?"Lô nhận dữ liệu":"Batch received"} · {time(t?.received_at)}</p><p>Bronze · {time(t?.bronze_at)}</p>
            <p>Silver · {time(t?.silver_at)}</p><p>Gold · {time(v?.gold_at)}</p>
            <p>{vi?"Công bố":"Published"} · {time(v?.published_at)}</p>
            <p>{vi?"Nhận đến công bố":"Receipt to publication"} · {duration!=null && duration>=0?number(duration)+" ms":"—"}</p>
            <p>{vi?"Từ lúc nhận dòng đến khi tra cứu":"Row receipt to lookup"} · {age!=null && age>=0?number(Math.round(age/60000))+(vi?" phút":" min"):"—"}</p>
            <p>API · {time(a.arrived)} · {a.apiMs} ms</p>
            {paint?.end===a.end && <p>{vi?"Khung hình sau khi nhận":"Frame after receipt"} · {time(paint.at)} · {paint.ms} ms</p>}
          </div>
          <p className="mt-2 text-muted">{vi?"Dữ liệu theo phiên. Thiếu giờ phát hành từ nguồn nên chưa đo được độ trễ toàn chuỗi.":"Daily bars. Source publication time unavailable, so end-to-end latency is unknown."}</p>
        </details>
        <details><summary className={detail}>{vi?"Từ điển dữ liệu và đầu vào":"Data dictionary and inputs"}</summary>
          <div className="max-h-64 overflow-auto">{Object.entries(a.schema||{}).map(([key,type])=>
            <p className="break-words border-t border-hairline py-1" key={key}><strong>{key}</strong> · {labels[key]} {type} {a.inputs?.[key]?.join(" + ")}</p>)}</div>
        </details>
      </>}
      <details><summary className={detail}>{vi?"Lịch sử cảnh báo và điều chỉnh":"Warnings and revisions"} ({a.incidents.length})</summary>
        {a.incidents.map(i=><p key={i.snapshot}>{i.started} UTC · {i.decision} · {number(i.updated_rows)} {vi?"dòng cập nhật":"rows updated"} · {[...i.issues,...i.warnings,...i.missing].join(", ")}</p>)}
        {!a.incidents.length && <p>{vi?"Chưa ghi nhận trong các lô tra được.":"No incidents in available batches."}</p>}
      </details>
    </>}
  </section>;
}
