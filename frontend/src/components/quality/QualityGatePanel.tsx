// Trình bày các phép kiểm tra chất lượng dữ liệu và trạng thái tổng hợp trên trang hệ thống.
import { Details } from "@/components/common/Details";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ShieldCheck, ShieldAlert, ShieldQuestion } from "lucide-react";
import { fetchQualityGate, runQualityGate, QualityCheck } from "@/api/quality";
import { errorMessage } from "@/api/client";
import { useI18n, t } from "@/lib/i18n";
import { relativeTime } from "@/utils/format";

/**
 * One check of the quality gate, as a row.
 *
 * WHY A ROW AND NOT A TILE: the gate's whole point is that a reader can
 * see WHICH check failed. Six identical tiles in a grid make the reader
 * hunt for the broken one; six rows make it the only line with a red dot.
 */
// React dùng phần JSX trả về để dựng giao diện của CheckRow. Phần tử ngoài cùng ở nhánh này là <li>.
function CheckRow({ name, label, check }: { name: string; label: string; check: QualityCheck }) {
  const vi = useI18n().locale === "vi";
  // Toán tử ?? dùng {} khi check.details có giá trị null hoặc undefined. Các giá trị như 0 vẫn được
  // giữ.
  const d = check.details ?? {};
  // Lấy số liệu theo tên khóa trong chi tiết kiểm tra, dùng 0 nếu trống rồi định dạng theo ngôn ngữ.
  const n = (key: string) => Number(d[key] ?? 0).toLocaleString(vi ? "vi-VN" : "en-US");
  const time = d.last_rejection_at ? new Date(String(d.last_rejection_at)).toLocaleDateString(vi ? "vi-VN" : "en-GB") : "";
  const newest = d.newest_session_in_lakehouse
    ? new Date(String(d.newest_session_in_lakehouse)).toLocaleDateString(vi ? "vi-VN" : "en-GB", { timeZone: "UTC" })
    : "—";
  const descriptions: Record<string, string> = vi ? {
    plausibility: `Bộ lọc đã loại ${n("rejected_rows")} dòng bất thường${time ? " trong báo cáo ngày " + time : ""}. Các dòng này đã được chặn khi tiếp nhận.`,
    layer_agreement: `Đã đối chiếu ${n("compared_sessions")} phiên trong ${n("window_days")} ngày giữa Bronze, Silver và Gold.`,
    integrity: `Kiểm tra giá mở cửa, cao nhất, thấp nhất và đóng cửa của ${check.checked} mã.`,
    freshness: `Phiên mới nhất trong kho là ${newest}. Có ${n("stale_symbols")} mã chậm hơn phiên này trên ${n("stale_after_days")} ngày. ${Number(d.missing_symbols) ? n("missing_symbols") + " mã thiếu dữ liệu." : ""}${Number(d.archived_stale) ? "Đã tách " + n("archived_stale") + " mã cũ ngoài phạm vi hỗ trợ." : ""}`,
    source_agreement: `Có ${n("multi_source_symbols")} mã đủ dữ liệu từ nhiều nguồn để so sánh.`,
    forming_snapshots: `Bronze giữ ${n("frozen_sessions")} bản ghi giữa phiên của ${n("symbols_with_frozen_sessions")} mã. Chúng có thể khác giá đóng cửa. Xem thêm kết quả đối chiếu ba tầng.`,
    provider_agreement: `${d.batch_symbols ? "Chọn " + n("batch_symbols") + " mã. " : ""}${n("exact_sessions")} phiên khớp chính xác, ${n("tolerant_sessions")} phiên trong ngưỡng cho phép, ${n("stale_sessions")} phiên cần lưu ý. Không đối chiếu được ${n("provider_errors")} mã với nhà cung cấp.`,
  } : {
    plausibility: `${n("rejected_rows")} rows blocked at ingestion. ${time}`,
    layer_agreement: `${n("compared_sessions")} sessions compared over ${n("window_days")} days.`,
    integrity: `Checked daily prices for ${check.checked} symbols.`,
    freshness: `Latest session in storage: ${newest}. ${n("stale_symbols")} stale symbols, ${n("missing_symbols")} missing. Threshold: ${n("stale_after_days")} days.`,
    source_agreement: `${n("multi_source_symbols")} symbols had multiple sources.`,
    forming_snapshots: `Bronze retains ${n("frozen_sessions")} mid-session observations across ${n("symbols_with_frozen_sessions")} symbols.`,
    provider_agreement: `${n("exact_sessions")} exact matches, ${n("tolerant_sessions")} within tolerance, ${n("stale_sessions")} stale sessions, ${n("provider_errors")} provider errors.`,
  };
  const labels = { passed: "Đạt", warning: "Cảnh báo", unavailable: "Chưa kiểm tra được", failed: "Có lỗi" };
  const tone = check.status === "failed" ? "text-negative" : check.status === "passed" ? "text-primary" : "text-muted";
  return <li className="border-b border-hairline py-4 text-small last:border-b-0">
    <div className="flex flex-wrap justify-between gap-2 font-semibold">
      <span>{label}</span><span className={tone}>{vi ? labels[check.status] : check.status}</span>
    </div>
    <p className="mt-1 leading-relaxed text-muted">{check.status === "unavailable"
      ? (vi ? "Chưa đủ dữ liệu để kết luận. Hãy thử kiểm tra lại." : "Insufficient data. Retry the check.")
      : descriptions[name] ?? check.reason}</p>
    {name === "provider_agreement" && d.batch_symbols != null && (
      <p className="mt-1 font-medium">{vi
        ? `Đối chiếu được ${check.checked}/${n("batch_symbols")} mã. Có ${check.failed} mã lệch giá.`
        : `Compared ${check.checked}/${n("batch_symbols")} symbols. ${check.failed} symbols differed.`}</p>
    )}
    {name === "provider_agreement" && !!d.mismatch_sessions && (
      <p className="text-negative">{n("mismatch_sessions")} {vi ? "phiên lệch giá" : "mismatched sessions"}</p>
    )}
    {name === "provider_agreement" && Array.isArray(d.unverified_symbols) && d.unverified_symbols.length > 0 &&
      <p className="mt-1 break-words text-warning">{vi ? "Chưa xác minh" : "Unverified"} · {d.unverified_symbols.join(", ")}</p>}
    {name === "provider_agreement" && Array.isArray(d.mismatch_samples) && d.mismatch_samples.length > 0 &&
      <details className="mt-2">
        <summary className="cursor-pointer text-primary">{vi ? "Giá lệch theo phiên" : "Price differences by session"} · Silver / {String(d.provider ?? "")}</summary>
        {d.mismatch_samples.map(row => <p className="tabular-nums" key={row.symbol + row.session}>
          {row.symbol} · {row.session} · {row.silver_close} / {row.provider_close} {row.currency}
        </p>)}
      </details>}
    {check.failed > 0 && (name !== "provider_agreement" || d.batch_symbols == null) &&
      <p className="text-negative">{vi ? "Số trường hợp lỗi" : "Failures"} · {check.failed}</p>}
    {!!check.offenders?.length && <details className="mt-2">
      <summary className="cursor-pointer text-primary">{vi ? "Xem ví dụ" : "Examples"} ({check.offenders.length})</summary>
      <p className="mt-1 break-words text-muted">{check.offenders.map(s => s.replace(/(\d{4}-\d\d-\d\d):(\d+)/g, "$1 × $2")).join(", ")}</p>
    </details>}
  </li>;
}

/**
 * The data quality gate panel.
 *
 * WHY THIS PANEL EXISTS ON THE STATUS PAGE
 * ----------------------------------------
 * Every other row on that page says a SERVICE is up. This one says
 * whether the DATA is right. They are different questions, and a system
 * whose services are all green while it serves corrupted prices is not
 * healthy - it is just quiet.
 *
 * WHY THE VERDICT IS SHOWN IN PLAIN WORDS
 * ---------------------------------------
 * "passed" is a word from the backend. The reader needs to know what it
 * means: the layers agree, the rows obey the market's rules, the symbols
 * are current, and a slice of the universe still matches the live
 * provider. So the panel spells the verdict out and names the checks.
 *
 * WHY AN UNAVAILABLE CHECK IS SHOWN AS "CHƯA CHẠY" AND NOT AS A PASS
 * ---------------------------------------------------------------
 * This is the single most important behaviour in the panel. A check that
 * could not run proves nothing, and rendering it as green would turn an
 * outage into false reassurance.
 */
export function QualityGatePanel({ latestRunId }: { latestRunId?: string }) {
  const { locale } = useI18n();
  const vi = locale === "vi";
  const queryClient = useQueryClient();

  // Tải kết quả kiểm tra chất lượng gần nhất.
  const query = useQuery({
    queryKey: ["quality-gate"],
    queryFn: fetchQualityGate,
    refetchInterval: 60000,
  });

  // Khởi chạy kiểm tra chất lượng theo thao tác trên giao diện.
  const runMutation = useMutation({
    mutationFn: () => runQualityGate(),
    onSuccess: () => Promise.all([
      queryClient.invalidateQueries({ queryKey: ["quality-gate"] }),
      queryClient.invalidateQueries({ queryKey: ["system-status"] }),
    ]),
  });

  const data = query.data;
  const verdict = data?.verdict ?? "unknown";
  const attention = verdict === "failed" || verdict === "unavailable";
  const checks = data?.checks ?? {};

  const CHECK_LABELS: Record<string, string> =
    locale === "vi"
      ? {
          plausibility: "Lọc giá bất thường",
          layer_agreement: "Đối chiếu ba tầng",
          integrity: "Tính hợp lệ của giá theo phiên",
          freshness: "Độ mới của dữ liệu",
          source_agreement: "Đối chiếu giữa các nguồn",
          forming_snapshots: "Bản ghi thu thập giữa phiên",
          provider_agreement: "Đối chiếu với nhà cung cấp",
        }
      : {
          plausibility: "Plausibility screen",
          layer_agreement: "Layers agree",
          integrity: "Bars obey market rules",
          freshness: "Symbols are current",
          source_agreement: "Sources agree",
          forming_snapshots: "Mid-session snapshots",
          provider_agreement: "Matches live provider",
        };

  const flagged = Object.entries(checks).filter(([, check]) => check.status !== "passed")
    .map(([name]) => CHECK_LABELS[name] ?? name);
  const verdictLabel = {
    passed: vi ? "Đạt trong phạm vi kiểm tra" : "Passed within scope",
    warning: vi ? "Có cảnh báo" : "Warnings",
    failed: vi ? "Có lỗi" : "Problems found",
    unavailable: vi ? "Chưa kiểm tra được" : "Unavailable",
    unknown: vi ? "Chưa có kết quả" : "No result",
  }[verdict];

  const VerdictIcon =
    verdict === "passed" ? ShieldCheck : verdict === "unknown" ? ShieldQuestion : ShieldAlert;

  return (
    <section>
      <div className="section-head">
        <div className="flex items-center gap-3">
          <VerdictIcon size={16} className={attention ? "text-negative" : "text-muted"} />
          <h2 className="section-title">
            {locale === "vi" ? "Kiểm chứng dữ liệu" : "Data quality gate"}
          </h2>
        </div>
        <button
          type="button"
          className="rounded border border-hairline px-3 py-2 text-small text-ink transition-colors hover:bg-surface-2 disabled:opacity-50"
          onClick={() => runMutation.mutate()}
          disabled={runMutation.isPending}
        >
          {runMutation.isPending
            ? locale === "vi"
              ? "Đang kiểm tra…"
              : "Checking…"
            : locale === "vi"
              ? "Chạy lại"
              : "Run now"}
        </button>
      </div>

      {runMutation.isError && <p className="pt-4 text-small text-negative">{vi ? "Không thể hoàn tất kiểm tra. Bên dưới là kết quả đã lưu." : "Check failed. Showing the saved report."}</p>}
      {query.isError ? (
        <p className="pt-4 text-small text-negative">
          {errorMessage(query.error, t("dashboard.err_connect", locale))}
        </p>
      ) : null}

      {data?.note ? (
        <p className="pt-4 text-small text-muted">{vi ? "Chưa đọc được báo cáo chất lượng đã lưu." : data.note}</p>
      ) : null}

      {data && !data.note ? (
        <>
          <div className="flex flex-wrap items-baseline gap-x-8 gap-y-4 border-y border-hairline py-6">
            <div>
              <div className="label">
                {locale === "vi" ? "Kết luận" : "Verdict"}
              </div>
              <div
                className={`mt-1 font-mono text-heading font-semibold ${
                  attention ? "text-negative" : "text-ink"
                }`}
              >
                {verdictLabel}
              </div>
            </div>
            <div>
              <div className="label">
                {locale === "vi" ? "Kiểm tra lúc" : "Checked at"}
              </div>
              <div className="mt-1 font-mono text-small text-ink">
                {data.checked_at ? <time dateTime={data.checked_at}>
                  {new Date(data.checked_at).toLocaleString(vi ? "vi-VN" : "en-GB", {
                    dateStyle: "short", timeStyle: "short", timeZone: "Asia/Ho_Chi_Minh",
                  })} UTC+7 · {relativeTime(data.checked_at)}
                </time> : "—"}
              </div>
            </div>
            <div>
              <div className="label">
                {locale === "vi" ? "Xu hướng" : "Trend"}
              </div>
              <div className="mt-1 font-mono text-small text-ink">
                {data.history.length < 2 ? (vi ? "Chưa đủ lần đo" : "Insufficient history")
                  : data.verdict_trend === "improving"
                  ? locale === "vi"
                    ? "đang cải thiện"
                    : "improving"
                  : data.verdict_trend === "degrading"
                    ? locale === "vi"
                      ? "đang xấu đi"
                      : "degrading"
                    : locale === "vi"
                      ? "ổn định"
                      : "flat"}
              </div>
            </div>
          </div>


          {latestRunId && data.airflow_run_id !== latestRunId && (
            <p className="pt-2 text-small font-medium" role="status">
              {data.airflow_run_id
                ? (vi ? "Báo cáo này thuộc lượt Airflow khác với lượt gần nhất." : "This report belongs to another Airflow run.")
                : (vi ? "Báo cáo chưa có mã lượt Airflow để đối chiếu." : "This report has no Airflow run ID to compare.")}
            </p>
          )}
          {flagged.length > 0 && <p role="status" className="my-3 text-small text-ink">
            <strong>{vi ? "Cần xem lại" : "Needs attention"}</strong> · {flagged.join(" · ")}
          </p>}
          <Details title={vi ? "Phạm vi và kết quả từng phép kiểm tra" : "Scope and individual checks"}>
            {data.airflow_run_id && <p className="break-all pt-4 text-small text-muted">
            {vi ? "Lượt kiểm tra Airflow" : "Airflow audit run"} · <code>{data.airflow_run_id}</code>
          </p>}
            {data.provider_batch_size != null && data.universe_size != null && (
            <p className="pt-4 text-small leading-relaxed text-muted">{vi
              ? 'Lượt này chọn ' + data.provider_batch_size + ' mã để đối chiếu với nhà cung cấp. Danh mục hiện có ' + data.universe_size + ' mã. Mẫu luân phiên có thể kèm mã cần kiểm tra lại.'
              : 'Selected ' + data.provider_batch_size + ' symbols for provider comparison. Current universe of ' + data.universe_size + ' symbols. The rotating sample can include retries.'}</p>
          )}
          <ul className="pt-2">
            {Object.entries(checks).map(([name, check]) => (
              <CheckRow
                key={name}
                name={name}
                label={CHECK_LABELS[name] ?? name}
                check={check}
              />
            ))}
          </ul>
          </Details>
        </>
      ) : null}
    </section>
  );
}
