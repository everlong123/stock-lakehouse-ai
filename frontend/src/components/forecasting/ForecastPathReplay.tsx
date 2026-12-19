import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { axisNumber, axisStyle, tooltipStyle } from "@/components/charts/chartStyles";
import { errorMessage } from "@/api/client";
import { fetchPathReplay, PathMethod } from "@/api/forecasting";
import { useI18n } from "@/lib/i18n";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";
import { currencyForSymbol, formatPrice } from "@/utils/format";

const vietnamese: Record<PathMethod, string> = {
  arima: "ARIMA", lstm: "LSTM", direct: "Hồi quy trực tiếp", recursive: "Hồi quy đệ quy", persistence: "Giữ nguyên giá",
};

const replayReasons: Record<string, string> = {
  "Thiếu dòng đặc trưng Gold hoàn chỉnh để huấn luyện hoặc dự báo.": "Gold lacks complete feature rows for training or prediction.",
  "Có giá dự báo ngoài phạm vi hợp lệ của mô hình.": "A forecast price fell outside the model’s valid range.",
  "Thiếu mốc huấn luyện hoặc mốc kiểm thử độc lập.": "Training or independent test dates are missing.",
  "Tập kiểm thử của mô hình bắt đầu sau cửa sổ so sánh.": "The model’s test period starts after the comparison window.",
  "Đường dự báo chứa giá không hợp lệ.": "The forecast path contains an invalid price.",
};

// Đọc các đường dự báo được dựng lại từ dữ liệu lịch sử của mã đang chọn để người xem đối chiếu các
// phiên.
export function ForecastPathReplay({ symbol }: { symbol: string }) {
  const vi = useI18n().locale === "vi";
  const reasonText = (reason: string) => vi ? reason : replayReasons[reason] ?? reason;
  const labels = vi ? vietnamese : { ...vietnamese, direct: "Direct regression", recursive: "Recursive regression", persistence: "Unchanged price" };
  // useState trả về một cặp. open là giá trị của lần hiển thị hiện tại, setOpen yêu cầu React cập nhật
  // giá trị và vẽ lại giao diện.
  const [open, setOpen] = useState(false);
  const [comparison, setComparison] = useState<"recursive" | "arima" | "lstm">("recursive");
  const [origin, setOrigin] = useState("");
  const [revealed, setRevealed] = useState(false);
  // useQuery quản lý việc tải dữ liệu. queryKey nhận diện kết quả trong bộ nhớ đệm, queryFn là hàm
  // được gọi để lấy dữ liệu.
  const query = useQuery({
    queryKey: ["forecast-path-replay", symbol], queryFn: () => fetchPathReplay(symbol),
    enabled: open, staleTime: 60_000, retry: false,
  });
  const report = !open || query.isFetching || query.isError ? undefined : query.data;
  const selected = report?.windows.find(w => w.origin === origin) ?? report?.windows.at(-1);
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
    <section className="panel space-y-4 p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="section-title">{vi ? "Thử lại trên 5 phiên đã qua" : "Five-session replay"} · {symbol}</h2>
        <Button variant="outline" aria-expanded={open} onClick={() => setOpen(!open)}>
          {open ? (vi ? "Thu gọn" : "Collapse") : (vi ? "Xem thử" : "Open replay")}
        </Button>
      </div>
      <p className="text-small text-muted">{vi ? "Thử dự báo từ một ngày trong quá khứ rồi mở giá thật để so sánh. Kết quả thử được tính riêng." : "Replay a past date, then reveal actual prices. These results are scored separately."}</p>
      {open && query.isFetching && <p role="status">{vi ? "Đang tính trên các phiên lịch sử…" : "Computing historical paths…"}</p>}
      {open && query.isError && <><p role="alert">{errorMessage(query.error, vi ? "Không đọc được báo cáo." : "Could not load replay.")}</p>
        <Button onClick={() => void query.refetch()}>{vi ? "Thử lại" : "Retry"}</Button></>}
      {report && <>
        {selected && <>
          <div className="flex flex-wrap items-center gap-3">
            <label>{vi ? "Phiên xuất phát" : "Origin"} <Select value={selected.origin}
              onChange={e => { setOrigin(e.target.value); setRevealed(false); }}>
              {report.windows.map(w => <option key={w.origin} value={w.origin}>{w.origin.slice(0, 10)}</option>)}
            </Select></label>
            <label>{vi ? "Mô hình đối chiếu" : "Comparison"} <Select value={method} onChange={e => setComparison(e.target.value as typeof comparison)}>
              {(["recursive", "arima", "lstm"] as const).filter(key => selected.paths[key]).map(key =>
                <option value={key} key={key}>{labels[key]}</option>)}
            </Select></label>
            {selected.actual && <Button aria-pressed={revealed} onClick={() => setRevealed(!revealed)}>
              {revealed ? (vi ? "Ẩn giá thực tế" : "Hide actuals") : (vi ? "Hiện 5 phiên thực tế" : "Reveal actuals")}
            </Button>}
          </div>
          <div className="h-72"><ResponsiveContainer>
            <LineChart data={chart} margin={{ left: 4, right: 12, top: 8 }}>
              <CartesianGrid stroke="hsl(var(--hairline))" strokeDasharray="3 3" />
              <XAxis dataKey="date" {...axisStyle} minTickGap={12} tickFormatter={v => String(v).slice(5)} />
              <YAxis domain={["auto", "auto"]} {...axisStyle} tickFormatter={axisNumber} width={66} />
              <Tooltip
                contentStyle={tooltipStyle}
                formatter={v => formatPrice(Number(v), currency)}
              />
              <Legend wrapperStyle={{ fontSize: 13 }} />
              <Line isAnimationActive={false} dataKey="persistence" name={labels.persistence} stroke="hsl(var(--muted))" strokeDasharray="2 4" dot={false} />
              <Line isAnimationActive={false} dataKey="comparison" name={labels[method]} stroke="hsl(var(--chart-violet))" strokeDasharray="5 3" />
              <Line isAnimationActive={false} dataKey="direct" name={labels.direct} strokeDasharray="7 3" stroke="hsl(var(--primary))" strokeWidth={2} />
              {revealed && selected.actual && <Line isAnimationActive={false} dataKey="actual" name={vi ? "Giá thực tế" : "Actual"} stroke="hsl(var(--ink))" strokeWidth={2} />}
            </LineChart>
          </ResponsiveContainer></div>
        </>}
        {report.skipped.length > 0 && <p>{vi ? "Số cửa sổ bị loại" : "Skipped windows"} · {report.skipped.length}. {reasonText(report.skipped[0].reason)}</p>}
        {report.windows.length > 0 ? <>
          <h3 className="font-semibold">{vi ? "Sai số trung bình trên cùng các giai đoạn" : "Mean absolute error over the same windows"} · {currency}</h3>
          <p className="text-small text-muted">
            {report.windows[0].dates[0].slice(0, 10)} – {report.windows.at(-1)?.dates.at(-1)?.slice(0, 10)} · {report.windows.length}
            {vi ? " giai đoạn, mỗi giai đoạn 5 phiên riêng biệt. MAE càng thấp càng tốt. Mỗi cột tính riêng cho một kỳ hạn." : " disjoint five-session windows. Lower MAE is better. Each column scores one horizon."}
          </p>
          <div className="overflow-x-auto"><table className="table financial-table">
            <thead><tr><th scope="col">{vi ? "Phương pháp" : "Method"}</th>{[1, 2, 3, 4, 5].map(i => <th scope="col" key={i}>MAE T+{i}</th>)}</tr></thead>
            <tbody>{report.scores.map(s => <tr key={s.method} className={s.method === "persistence" ? "bg-surface-2" : ""}>
              <th scope="row">{labels[s.method]}</th>
              {s.mae_by_step.map((v, i) => <td className="tabular-nums" key={i}>{formatPrice(v, currency)}</td>)}
            </tr>)}</tbody>
          </table></div>
        </> : <p>{vi ? "Chưa có giai đoạn đủ dữ liệu để đối chiếu." : "No eligible windows."}</p>}
        {Object.entries(report.unavailable_models).map(([name, reason]) =>
          <p className="text-small text-muted" key={name}>
            {name.toUpperCase()} · {reason.startsWith("No trained model found")
              ? (vi ? `Chưa có mô hình cho ${symbol}.` : `No saved model for ${symbol}.`)
              : reasonText(reason)}
          </p>)}
        <p className="break-all text-small text-muted">{vi ? "Dữ liệu hồi cứu" : "Replay data"} · {report.data_version ? `Gold ${report.data_version}` : (vi ? "Gold chưa gắn phiên bản" : "Unversioned Gold")}</p>
      </>}
    </section>
  );
}
