import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { errorMessage } from "@/api/client";
import { fetchPathReplay, PathMethod } from "@/api/forecasting";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";
import { currencyForSymbol, formatPrice } from "@/utils/format";

const labels: Record<PathMethod, string> = {
  arima: "ARIMA", lstm: "LSTM", direct: "Hồi quy trực tiếp", recursive: "Hồi quy đệ quy", persistence: "Giữ nguyên giá",
};

export function ForecastPathReplay({ symbol }: { symbol: string }) {
  const [open, setOpen] = useState(false);
  const [comparison, setComparison] = useState<"recursive" | "arima" | "lstm">("recursive");
  const [origin, setOrigin] = useState("");
  const [revealed, setRevealed] = useState(false);
  const query = useQuery({
    queryKey: ["forecast-path-replay", symbol], queryFn: () => fetchPathReplay(symbol),
    enabled: open, staleTime: 60_000, retry: false,
  });
  const report = query.data;
  const selected = origin === "latest" ? report?.latest :
    report?.windows.find(w => w.origin === origin) ?? report?.windows.at(-1) ?? report?.latest;
  const method = selected?.paths[comparison] ? comparison : "recursive";
  const chart = selected ? [selected.origin, ...selected.dates].map((date, i) => ({
    date: date.slice(0, 10),
    direct: i ? selected.paths.direct[i - 1] : selected.anchor,
    comparison: i ? selected.paths[method]?.[i - 1] : selected.anchor,
    persistence: selected.anchor,
    actual: i ? selected.actual?.[i - 1] : selected.anchor,
  })) : [];
  const currency = currencyForSymbol(symbol);
  return (
    <section className="space-y-4 rounded border border-hairline bg-surface p-4">
      <h2 className="section-title">Đường dự báo 5 phiên</h2>
      <p className="section-sub">So sánh các mô hình trên dữ liệu lịch sử của {symbol}. T+1 là phiên kế tiếp, T+5 là phiên thứ năm sau mốc dự báo. MAE càng nhỏ, giá dự báo càng sát thực tế.</p>
      {!open && <Button onClick={() => setOpen(true)}>Mở thí nghiệm 5 phiên</Button>}
      {query.isFetching && <p role="status">Đang tính dự báo trên các cửa sổ Gold…</p>}
      {query.isError && <><p role="alert">{errorMessage(query.error, "Không đọc được báo cáo.")}</p>
        <Button onClick={() => void query.refetch()}>Thử lại</Button></>}
      {report && <>
        {selected && <>
          <div className="flex flex-wrap items-center gap-3">
            <label>Phiên xuất phát <Select value={selected === report.latest ? "latest" : selected.origin}
              onChange={e => { setOrigin(e.target.value); setRevealed(false); }}>
              {report.windows.map(w => <option key={w.origin} value={w.origin}>{w.origin.slice(0, 10)}</option>)}
              {report.latest && <option value="latest">Cuối bản Gold · {report.latest.origin.slice(0, 10)}</option>}
            </Select></label>
            <label>Mô hình đối chiếu <Select value={method} onChange={e => setComparison(e.target.value as typeof comparison)}>
              {(["recursive", "arima", "lstm"] as const).filter(key => selected.paths[key]).map(key =>
                <option value={key} key={key}>{labels[key]}</option>)}
            </Select></label>
            {selected.actual && <Button aria-pressed={revealed} onClick={() => setRevealed(!revealed)}>
              {revealed ? "Ẩn giá thực tế" : "Hiện 5 phiên thực tế"}
            </Button>}
          </div>
          <div className="h-72"><ResponsiveContainer>
            <LineChart data={chart} margin={{ left: 4, right: 12, top: 8 }}>
              <CartesianGrid stroke="hsl(var(--hairline))" strokeDasharray="3 3" />
              <XAxis dataKey="date" tickFormatter={v => String(v).slice(5)} />
              <YAxis domain={["auto", "auto"]} width={74} />
              <Tooltip formatter={v => formatPrice(Number(v), currency)} /><Legend />
              <Line dataKey="persistence" name={labels.persistence} stroke="hsl(var(--muted))" strokeDasharray="2 4" dot={false} />
              <Line dataKey="comparison" name={labels[method]} stroke="hsl(var(--up))" strokeDasharray="5 3" />
              <Line dataKey="direct" name={labels.direct} stroke="hsl(var(--primary))" strokeWidth={2} />
              {revealed && selected.actual && <Line dataKey="actual" name="Giá thực tế" stroke="hsl(var(--ink))" strokeWidth={2} />}
            </LineChart>
          </ResponsiveContainer></div>
        </>}
        {report.latest_reason && <p>Phiên cuối Gold · {report.latest_reason}</p>}
        {report.skipped.length > 0 && <p>Bỏ qua {report.skipped.length} cửa sổ. {report.skipped[0].reason}</p>}
        {report.windows.length > 0 ? <>
          <h3 className="font-semibold">Kết quả hồi cứu trên {report.windows.length} cửa sổ 5 phiên</h3>
          <div className="overflow-x-auto"><table className="w-full text-left text-small">
            <thead><tr><th>Phương pháp</th>{[1, 2, 3, 4, 5].map(i => <th key={i}>MAE T+{i}</th>)}<th>Đúng hướng từng phiên</th></tr></thead>
            <tbody>{report.scores.map(s => <tr key={s.method}><th>{labels[s.method]}</th>
              {s.mae_by_step.map((v, i) => <td key={i}>{formatPrice(v, currency)}</td>)}
              <td>{(100 * s.daily_direction_accuracy).toFixed(1)}%</td></tr>)}</tbody>
          </table></div>
        </> : <p>Chưa có cửa sổ đủ dữ liệu để đối chiếu.</p>}
        {Object.entries(report.unavailable_models).map(([name, reason]) =>
          <p className="text-small text-muted" key={name}>{name.toUpperCase()} · {reason}</p>)}
        <p className="break-all text-small text-muted">Dữ liệu hồi cứu · {report.data_version ? `Gold ${report.data_version}` : "Gold cũ chưa gắn phiên bản"}</p>
      </>}
    </section>
  );
}
