import { GlobalBatchStatus } from "@/components/forecasting/GoldContext";
import { useQuery } from "@tanstack/react-query";
import { Details } from "@/components/common/Details";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  Database,
  HardDrive,
  Server,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { fetchSystemStatus } from "@/api/agent";
import { errorMessage } from "@/api/client";
import { ErrorState } from "@/components/common/ErrorState";
import { Loading } from "@/components/common/Loading";
import { PageHeader } from "@/components/common/PageHeader";
import { SessionTrace } from "@/components/quality/SessionTrace";
import { PipelineStatus } from "@/components/quality/PipelineStatus";
import { QualityGatePanel } from "@/components/quality/QualityGatePanel";
import { Badge } from "@/components/ui/badge";
import { useI18n, t } from "@/lib/i18n";
import { relativeTime } from "@/utils/format";

const HEALTHY_STATUSES = new Set([
  "online", "connected", "enabled", "llm_ready", "local_tool_router",
  "sample", "yfinance", "ready",
  // WHY "local_storage_mode" IS NOT IN THIS SET
  // -------------------------------------------
  // It used to be here, which made the MinIO row render a GREEN dot while
  // the lakehouse was being served from the local filesystem copy.
  //
  // That copy is a SNAPSHOT frozen at the last successful ingest. On
  // 22/11/2026 it held 42,665 bronze / 33,472 silver / 32,984 gold files,
  // all last written on 20/11/2026 - two days behind MinIO. A green dot
  // next to two-day-old prices says "everything is fine" about data that
  // is not fine, and nothing on the page said otherwise.
  //
  // The row is now deliberately NOT healthy in this mode, and the page
  // shows an explicit banner above the checklist.
  //
  // The quality gate's verdict. "passed" means every check ran and the data
  // was verified. "warning" and "failed" are deliberately NOT in this set:
  // a warning is not healthy, and a failed check is not healthy, and the
  // dot on the row has to tell the truth.
  "passed",
]);

// Xác định trạng thái hoạt động theo danh sách hợp lệ hoặc chữ ready.
function isHealthy(status?: string): boolean {
  if (!status) return false;
  return HEALTHY_STATUSES.has(status) || status.includes("ready");
}

/**
 * One service row.
 *
 * WHY A ROW AND NOT A TILE: a status page is a checklist. Seven tiles in a
 * grid means the reader scans a wall of boxes and has to hunt for the one
 * that is broken. As rows, the healthy ones take up one line each and the
 * broken one stands out immediately because it is the only row with a red
 * dot.
 */
// React dùng phần JSX trả về để dựng giao diện của ServiceRow. Phần tử ngoài cùng ở nhánh này là <li>.
function ServiceRow({
  label,
  status,
  icon,
  sublabel,
}: {
  label: string;
  status: string;
  icon: React.ReactNode;
  sublabel?: string;
}) {
  const ok = isHealthy(status);
  const failed = ["disconnected", "failed", "unavailable"].includes(status);
  const vi = useI18n().locale === "vi";
  const labels: Record<string, string> = {
    multi_source: "Nhiều nguồn", online: "Hoạt động", connected: "Đã kết nối", disconnected: "Mất kết nối",
    local_storage_mode: "Lưu cục bộ", local_tool_router: "Xử lý cục bộ", gemini_free: "Cục bộ và Gemini",
    unavailable: "Chưa kiểm tra được", passed: "Đạt", warning: "Cảnh báo", failed: "Không đạt", unknown: "Chưa rõ",
  };

  return (
    <li className="flex items-center gap-4 border-b border-hairline py-3 last:border-b-0">
      <span
        className={`flex h-8 w-8 shrink-0 items-center justify-center rounded border ${
          ok ? "border-primary/30 bg-primary/10 text-primary" : "border-hairline bg-surface-2 text-muted"
        }`}
      >
        {icon}
      </span>

      <div className="min-w-0 flex-1">
        <div className="break-words text-small font-semibold text-ink">{label}</div>
        {sublabel ? (
          <div className="text-small text-muted">{sublabel}</div>
        ) : null}
      </div>

      <div className="shrink-0 text-right">
        <div
          className={`text-small ${failed ? "text-negative" : ok ? "text-primary" : "text-muted"}`}
        >
          {(vi && labels[status]) || status.replaceAll("_", " ")}
        </div>
      </div>

      <span
        className={`dot shrink-0 ${ok ? "dot-live" : ""}`}
        aria-label={ok ? "healthy" : "not healthy"}
      />
    </li>
  );
}

// Hiển thị trạng thái các dịch vụ và dữ liệu để người dùng kiểm tra hệ thống.
export function SystemStatusPage() {
  const { locale } = useI18n();
  // Tải trạng thái hệ thống và tự cập nhật sau mỗi 15 giây.
  const query = useQuery({
    queryKey: ["system-status"],
    queryFn: fetchSystemStatus,
    retry: 1,
    refetchInterval: 15000,
  });

  // Hiển thị màn hình chờ hoặc thông báo lỗi trước nội dung chính.
  if (query.isLoading) return <Loading />;
  if (query.isError)
    return <><ErrorState message={errorMessage(query.error, t("dashboard.err_connect", locale))} /><SessionTrace /></>;

  const data = query.data || {};
  const vi = locale === "vi";
  const counts = (data.counts as Record<string, number>) || {};
  // Hiển thị nguyên văn cảnh báo của máy chủ khi MinIO gián đoạn và dữ liệu đang đọc là bản lưu cục bộ.
  const freshnessWarning = data.data_freshness_warning as string | undefined;
  const lastRun = data.last_pipeline_run as Record<string, unknown> | undefined;

  // Tạo danh sách dịch vụ và trạng thái để hiển thị.
  const services = [
    {
      key: "backend_api",
      label: t("system.backend", locale),
      icon: <Server size={15} />,
      sublabel: "REST API",
    },
    {
      key: "mysql",
      label: t("system.mysql", locale),
      icon: <Database size={15} />,
      sublabel: vi ? "Cơ sở dữ liệu" : "Database",
    },
    {
      key: "minio",
      label: vi ? "Kho lưu trữ" : "Storage",
      icon: <HardDrive size={15} />,
      sublabel: data.storage_backend === "minio" ? "MinIO (S3)" : (vi ? "Tệp trên máy chủ" : "Local files"),
    },
    {
      key: "data_source",
      label: t("system.data_source", locale),
      icon: <Activity size={15} />,
      sublabel: vi ? "Nguồn được cấu hình" : "Configured provider",
    },
    {
      key: "ai_agent",
      label: t("system.ai_agent", locale),
      icon: <Sparkles size={15} />,
      sublabel: vi ? "Cách xử lý câu hỏi" : "Question routing",
    },
    {
      // WHY THE DATA QUALITY ROW IS IN THE SERVICE LIST: every other row
      // says a service is up; this one says whether the DATA is right.
      // A backend that is fully online while serving corrupted prices is
      // not healthy, and this is the row that says so.
      key: "data_quality",
      label: t("system.data_quality", locale),
      icon: <ShieldCheck size={15} />,
      sublabel: String(
        (data.data_quality as { checked_at?: string })?.checked_at
          ? relativeTime((data.data_quality as { checked_at: string }).checked_at)
          : "—",
      ),
    },
  ];

  // Tổng hợp số lượng theo từng lớp dữ liệu lakehouse.
  const stats = (data.layer_stats ?? {}) as Record<string, Record<string, number>>;
  // Chuyển số sang dạng hiển thị quen thuộc với ngôn ngữ người dùng đã chọn.
  const fmt = (value: number) => value.toLocaleString(vi ? "vi-VN" : "en-US");
  const layerCounts = [
    { key: "bronze", name: "Bronze", title: vi ? "Tiếp nhận" : "Ingest",
      detail: vi ? "Lưu dữ liệu gốc từ nhà cung cấp cùng thời điểm thu thập." : "Preserve source data and the time of collection." },
    { key: "silver", name: "Silver", title: vi ? "Làm sạch" : "Clean",
      detail: vi ? "Chuẩn hóa dữ liệu theo phiên và loại bỏ bản ghi trùng." : "Standardize trading sessions and remove duplicate records." },
    { key: "gold", name: "Gold", title: vi ? "Phân tích" : "Analyze",
      detail: vi ? "Tính chỉ báo và tạo các biến đầu vào cho mô hình dự báo." : "Compute indicators and prepare inputs for forecasting models." },
  ];

  return (
    <div className="space-y-6">
      {/*
        ── The page header ───────────────────────────────────────────
        The refresh cadence is stated in the subtitle, because a status
        page that auto-refreshes without saying so makes a reader wonder
        whether the numbers they are looking at are stale.
      */}
      <PageHeader
        section={t("nav.system", locale)}
        title={t("system.title", locale)}
        subtitle={
          locale === "vi"
            ? "Anchor thu thập và kiểm tra dữ liệu thị trường. FastAPI cung cấp kết quả cho giao diện React."
            : "Anchor collects and checks market data. FastAPI serves the results to the React interface."
        }
        aside={
          <span className="inline-flex items-center gap-2 text-label text-muted">
            <span className="dot dot-live" />
            {query.isFetching
              ? (locale === "vi" ? "Đang làm mới" : "Refreshing")
              : (vi ? "Trạng thái cập nhật mỗi 15 giây" : "Status refreshes every 15s")}
          </span>
        }
      />


      {/* ── The stale-data banner ─────────────────────────────────────
          This is the one banner on the page, and it only appears when
          the lakehouse is NOT the live one.

          WHY IT MATTERS: every other row on this page says a service is
          up. If MinIO is unreachable the backend silently falls back to
          the local filesystem copy - a snapshot frozen at the last
          successful ingest. On 22/11/2026 that copy was two days behind.
          The service rows would all read "connected" while the prices
          on the rest of the site were days old, and nothing would say
          so.

          A reader must never have to guess whether the numbers they see
          are current. The backend's warning text is shown word for word
          - this project does not invent reasons, so it does not
          paraphrase them either. */}
      {freshnessWarning && (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-sm border border-negative/40 bg-negative/10 px-4 py-3"
        >
          <AlertTriangle size={17} className="mt-0.5 shrink-0 text-negative" />
          <div className="min-w-0">
            <div className="text-body font-semibold text-negative">
              {locale === "vi" ? "Dữ liệu có thể đã cũ" : "The data may be out of date"}
            </div>
            <p className="mt-1 text-body leading-relaxed text-ink">{vi ? "Hệ thống đang đọc bản lưu cục bộ. Giá có thể chưa bao gồm các phiên mới nhất." : freshnessWarning}</p>
          </div>
        </div>
      )}

      {data.orchestrator === "airflow" ? <PipelineStatus value={data.airflow} /> : (
        <p className="text-small text-muted">
          {vi ? "Cơ chế lập lịch" : "Scheduling mode"} · {String(data.orchestrator ?? "—")}
        </p>
      )}

      {/* Services: one checklist column, on the left. */}
      <div className="grid items-start gap-5 xl:grid-cols-2">
        <section className="panel p-4 sm:p-5">
          <div className="section-head">
            <h2 className="section-title">{vi ? "Trạng thái hệ thống" : "Services"}</h2>
            <span className="text-label text-muted">
              {services.length} {vi ? "thành phần" : "components"}
            </span>
          </div>
          <ul className="pt-2">
            {services.map((s) => {
              const info = data[s.key] as { status: string; label?: string } | undefined;
              return (
                <ServiceRow
                  key={s.key}
                  label={s.label}
                  status={info?.status || "unknown"}
                  icon={s.icon}
                  sublabel={s.sublabel}
                />
              );
            })}
          </ul>
        </section>

        <aside className="panel p-4 sm:p-5">
          {/* Data quality gate: the one panel that says whether the DATA
              is right. It moved into this column because it is the
              counterpart of the service checklist: "the services are up"
              and "the data is good" are two different claims. */}
          <QualityGatePanel latestRunId={(data.airflow as { run_id?: string } | undefined)?.run_id} />
        </aside>
      </div>

      <section>
        <h2 className="section-title">{vi ? "Dữ liệu đi qua ba tầng như thế nào?" : "How data moves through the lakehouse"}</h2>
        <ol className="mt-4 grid gap-5 md:grid-cols-3">
          {layerCounts.map(({ key, name, title, detail }, index) => (
            <li key={key} className="relative flex flex-col rounded-lg border border-hairline bg-surface p-4">
              <div className="flex items-center gap-3">
                <span className="rounded bg-primary/10 px-2 py-1 font-mono text-small font-semibold text-primary">0{index + 1}</span>
                <h3 className="font-semibold text-ink">{title} <span className="text-small text-muted">· {name}</span></h3>
              </div>
              <p className="my-3 flex-1 text-small leading-relaxed text-muted">{detail}</p>
              <div className="border-t border-hairline pt-3 text-small tabular-nums">
                {stats[key] ? <>
                    <div className="font-semibold tabular-nums text-ink">{fmt(stats[key].symbols)} {vi ? "mã" : "symbols"}</div>
                  {stats[key].missing > 0 && <p className="text-negative">{vi ? "Thiếu tệp được tham chiếu" : "Missing references"} · {stats[key].missing}</p>}
                </> : <div>{data.counts_state === "ready"
                  ? (vi ? "Chưa có thống kê phân vùng" : "Partition statistics unavailable")
                  : (vi ? "Đang thống kê phân vùng" : "Counting partitions")}</div>}
                <details className="mt-2 text-muted">
                  <summary className="cursor-pointer">{vi ? "Chi tiết lưu trữ" : "Storage details"}</summary>
                  {stats[key] && <p>{fmt(stats[key].partitions)} {vi ? "phân vùng tháng" : "monthly partitions"} · {fmt(Math.round(stats[key].bytes / 1e7) / 100)} GB</p>}
                  <p className="mt-2">{data.counts_state === "pending" || !(counts[key] >= 0) ? "—" : fmt(counts[key])} {vi ? "tệp, gồm cả siêu dữ liệu" : "files including metadata"}</p>
                  {key === "gold" && <p className="mt-2">{vi
                    ? "Gold lưu cả tệp dữ liệu và các phiên bản của chúng. Danh sách tệp đang dùng cho từng mã giúp hệ thống đọc đúng phiên bản."
                    : "Gold retains versions for reproducible forecasts. Each symbol has a list of active files."}
                    {stats[key]?.versions != null && <strong> {fmt(stats[key].versions)} {vi ? "tệp trong kho phiên bản." : "versioned files."}</strong>}
                  </p>}
                </details>
              </div>
              {index < 2 && <span aria-hidden className="absolute -bottom-6 left-1/2 rotate-90 text-primary md:-right-5 md:bottom-auto md:left-auto md:top-1/2 md:rotate-0">→</span>}
            </li>
          ))}
        </ol>
        <p className="mt-3 text-small leading-relaxed text-muted">
          {data.counts_state === "stale" && (vi ? "Đang cập nhật số liệu từ lần đếm trước. " : "Refreshing previous counts. ")}
          {vi ? "Số mã ở mỗi tầng cho biết phạm vi dữ liệu. Ngày có giá mới nhất có thể khác nhau giữa các mã." : "Counts indicate coverage. The latest trading date can vary by symbol."}
        </p>
      </section>
      <section className="rounded-lg border border-hairline bg-surface-2 p-5">
        <h2 className="section-title">{vi ? "Làm sao kiểm tra lại một dự báo?" : "How can a forecast be verified?"}</h2>
        <p className="my-3 max-w-3xl text-body text-ink">
          {vi ? "Trước phiên, Anchor lưu giá dự báo cùng nguồn dữ liệu và phiên bản mô hình. Khi có giá đóng cửa, hệ thống đối chiếu với bản đã lưu. Chạy thử lại không thay đổi bản công bố."
            : "Anchor records the forecast, data source and model version before the session. Once a closing price is available, it checks the saved prediction. Replays leave that record intact."}
        </p>
        <Link to="/forecast" className="font-semibold text-primary hover:underline">{vi ? "Xem dự báo và nguồn dữ liệu →" : "View forecasts and sources →"}</Link>
      </section>
      <SessionTrace />

      <Details title={vi ? "Lần xử lý dự báo nhiều mã" : "Batch forecasting status"}>
        <GlobalBatchStatus />
      </Details>
      {/* Last pipeline run */}
      {lastRun ? (
        <section>
          <div className="section-head">
            <div className="flex items-center gap-3">
              <Activity size={16} className="text-primary" />
              <h2 className="section-title">
                {locale === "vi" ? "Lượt nạp gần nhất có nhật ký cục bộ" : "Latest locally logged ingestion"}
              </h2>
            </div>
            <Badge variant={lastRun.status === "success" ? "primary" : "negative"}>
              {vi && lastRun.status === "success" ? "Thành công" : vi && lastRun.status === "failed" ? "Thất bại" : String(lastRun.status ?? "—")}
            </Badge>
          </div>

        <Details defaultOpen title={vi ? "Xem nhật ký xử lý" : "View processing log"}>
          <div className="mt-4 grid gap-6 border-y border-hairline py-6 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <div className="label">{vi ? "Mã lần chạy" : "Run ID"}</div>
              <div className="mt-1 truncate font-mono text-small font-medium text-ink">
                {String(lastRun.run_id ?? "?")}
              </div>
              <div className="mt-1 font-mono text-label text-muted">
                {relativeTime(lastRun.completed_at as string)}
              </div>
            </div>
            <div>
              <div className="label">{vi ? "Các mã đã xử lý" : "Symbols"}</div>
              <div className="mt-1 truncate font-mono text-small font-medium text-ink">
                {Array.isArray(lastRun.symbols_processed)
                  ? (lastRun.symbols_processed as string[]).join(", ")
                  : "?"}
              </div>
            </div>
            <div>
              <div className="label">{vi ? "Số bản ghi gốc" : "Bronze records"}</div>
              <div className="mt-1 font-mono text-small font-medium tabular-nums text-ink">
                {lastRun.bronze_records == null ? "—" : Number(lastRun.bronze_records).toLocaleString()}
              </div>
            </div>
            <div>
              <div className="label">{vi ? "Điểm chất lượng của lần chạy" : "Quality score"}</div>
              <div className="mt-1 font-mono text-small font-medium tabular-nums text-ink">
                {lastRun.quality_score == null ? "—" : Number(lastRun.quality_score).toFixed(1) + "%"}
              </div>
            </div>
          </div>
        </Details>
        </section>
      ) : null}
    </div>
  );
}
