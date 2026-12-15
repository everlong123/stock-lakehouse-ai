import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { GitCompare, Loader2, Play } from "lucide-react";
import { compareModels, fetchPublishedForecasts } from "@/api/forecasting";
import { errorMessage } from "@/api/client";
import { ForecastChart } from "@/components/charts/ForecastChart";
import { Explainer } from "@/components/common/Explainer";
import { EmptyState } from "@/components/common/EmptyState";
import { ErrorState } from "@/components/common/ErrorState";
import { Loading } from "@/components/common/Loading";
import { PageHeader } from "@/components/common/PageHeader";
import { MetricCard } from "@/components/dashboard/MetricCard";
import { PublishedForecastComparison } from "@/components/forecasting/PublishedForecastComparison";
import { ForecastPathReplay } from "@/components/forecasting/ForecastPathReplay";
import { ForecastVerification } from "@/components/forecasting/ForecastVerification";
import { ForecastBaselinePanel } from "@/components/forecasting/ForecastBaselinePanel";
import { ForecastUncertaintyPanel } from "@/components/forecasting/ForecastUncertaintyPanel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { useMarket } from "@/hooks/useMarket";
import { useForecast } from "@/hooks/useForecast";
import { useI18n, t } from "@/lib/i18n";
import { ModelMetrics } from "@/types/forecasting";
import { MODELS } from "@/utils/constants";
import { currencyForSymbol, formatNumber, formatPercent, formatPrice } from "@/utils/format";
import { toast } from "sonner";

export function ForecastingPage() {
  const { symbol } = useMarket();
  const { locale } = useI18n();
  // Lưu mô hình, tham số huấn luyện và trạng thái so sánh.
  const [model, setModel] = useState("linear_regression");
  const [horizon, setHorizon] = useState(5);
  const [labOpen, setLabOpen] = useState(false);
  // Các tham số LSTM lần lượt là số vòng học, kích thước trạng thái ẩn, số tầng và số phiên mỗi chuỗi.
  const [epochs, setEpochs] = useState(8);
  const [hidden, setHidden] = useState(64);
  const [layers, setLayers] = useState(2);
  const [seq, setSeq] = useState(60);
  const [compare, setCompare] = useState<ModelMetrics[] | null>(null);
  const [compareNote, setCompareNote] = useState("");
  const [commonComparison, setCommonComparison] = useState(false);

  // Đọc dự báo đã ghi trước phiên giao dịch từ cùng API với Dashboard.
  // Kết quả chạy bằng các nút bên dưới phục vụ biểu đồ và được tải riêng.
  const publishedQuery = useQuery({
    queryKey: ["published-forecasts", symbol],
    queryFn: () => fetchPublishedForecasts(symbol),
    staleTime: 60 * 1000,
    retry: 1,
  });

  // Lấy thao tác huấn luyện và dự báo cho mã và mô hình đã chọn.
  const { train, predict } = useForecast(symbol, model);

  // React Query giữ kết quả của lần gọi trước. Xóa kết quả khi đổi mã hoặc mô hình để biểu đồ hiện đúng lựa chọn.
  useEffect(() => {
    train.reset();
    predict.reset();
    setCompare(null);
    setCompareNote("");
    setCommonComparison(false);
    // `train` and `predict` are recreated on every render, so they are
    // intentionally left out of the dependency list - the reset only needs
    // to happen when the symbol or the model changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [symbol, model]);

  // Ưu tiên kết quả dự báo mới; nếu chưa có thì dùng kết quả huấn luyện.
  const predictions =
    ((predict.data?.predictions || train.data?.predictions) as Array<{
      timestamp: string; actual: number | null; predicted: number; reference_close?: number | null;
    }> | undefined) ?? [];
  const metrics = (predict.data?.metrics || train.data) as Record<string, number> | undefined;
  const baseline = predict.data?.baseline ?? null;
  // Khoảng dự báo được ước lượng từ các sai số đã quan sát trên dữ liệu ngoài mẫu.
  const uncertainty = predict.data?.uncertainty ?? null;
  // chart_holdout chỉ số tính từ các điểm trên biểu đồ. training_split chỉ số đã ghi khi huấn luyện.
  const metricsSource = predict.data?.metrics_source;
  const modelNameLabel = MODELS.find((m) => m.id === model)?.label ?? model;
  const currency = currencyForSymbol(symbol);

  const headline = useMemo(() => {
    const future = [...predictions].reverse().find((row) => row.actual == null);
    const published = publishedQuery.data?.forecasts?.find((row) => row.model_name === model);
    const expected = future?.predicted ?? published?.predicted_close ?? null;
    const anchor =
      future?.reference_close ??
      [...predictions].reverse().find((row) => row.actual != null)?.actual ??
      published?.reference_close ??
      null;
    const vsToday =
      expected != null && anchor != null && Number(anchor) !== 0
        ? expected / Number(anchor) - 1
        : published?.predicted_return ?? null;
    const direction =
      metrics?.directional_accuracy ??
      publishedQuery.data?.trained_models?.find((item) => item.model_name === model)?.directional_accuracy ??
      null;
    const band = uncertainty?.levels?.p80 ?? uncertainty?.levels?.p95 ?? null;
    return {
      expected,
      vsToday,
      direction,
      low: band?.low ?? null,
      high: band?.high ?? null,
    };
  }, [predictions, publishedQuery.data, metrics, model, uncertainty]);

  // Gửi yêu cầu dự báo và thông báo khi xảy ra lỗi.
  const onPredict = async () => {
    try {
      await predict.mutateAsync(horizon);
    } catch (error) {
      toast.error(errorMessage(error, "Chưa có mô hình đã huấn luyện cho mã này."));
    }
  };

  /**
   * Train and then predict, in one click.
   *
   * WHY THIS EXISTS: a newcomer opening this page sees two buttons and
   * has to guess the order. If they press "Predict" first, the request
   * fails with "no trained model", which looks like a broken feature
   * rather than a missing step. The combined button removes the guess.
   */
  // Chờ huấn luyện hoàn tất trước khi chạy dự báo.
  const onTrainAndPredict = async () => {
    try {
      await train.mutateAsync({
        horizon, epochs, hidden_size: hidden, num_layers: layers, sequence_length: seq,
      });
      await predict.mutateAsync(horizon);
      toast.success(`Đã huấn luyện và tạo dự báo bằng ${model} cho ${symbol}`);
    } catch (error) {
      toast.error(errorMessage(error, "Không thể huấn luyện hoặc tạo dự báo."));
    }
  };

  // Lấy kết quả so sánh và thêm đường cơ sở nếu có.
  const onCompare = async () => {
    try {
      const result = await compareModels(symbol);
      setCompare(result.baseline ? [...result.models, result.baseline] : result.models);
      setCompareNote(result.note);
      // Ghi nhận khi các mô hình được so sánh trên cùng các phiên dự báo.
      setCommonComparison(result.comparison_scope === "common_target_sessions");
      toast.success(`Đã so sánh ${result.models.length} mô hình cho ${symbol}`);
    } catch (error) {
      toast.error(errorMessage(error, "Không thể kết nối đến máy chủ."));
    }
  };

  return (
    <div className="space-y-10">
      {/*
        ── The page header ───────────────────────────────────────────
        The symbol leads, because the page is about one symbol's models.
      */}
      <PageHeader
        section={t("nav.models", locale)}
        title={t("forecast.title", locale)}
        subtitle={t("forecast.subtitle", locale)}
        aside={
          <span className="rounded border border-hairline bg-surface-2 px-2 py-1 font-mono text-small font-semibold text-ink">
            {symbol}
          </span>
        }
      />
      <Explainer
        title={t("forecast.explainer_title", locale)}
        intro={t("forecast.explainer_intro", locale)}
        items={[
          {
            term: t("forecast.term_verification", locale),
            meaning: t("forecast.term_verification_meaning", locale),
          },
          {
            term: t("forecast.term_holdout", locale),
            meaning: t("forecast.term_holdout_meaning", locale),
          },
          {
            term: t("forecast.term_mae", locale),
            meaning: t("forecast.term_mae_meaning", locale),
          },
          {
            term: t("forecast.term_mape", locale),
            meaning: t("forecast.term_mape_meaning", locale),
          },
          {
            term: t("forecast.term_direction", locale),
            meaning: t("forecast.term_direction_meaning", locale),
          },
          {
            term: t("forecast.term_lines", locale),
            meaning: t("forecast.term_lines_meaning", locale),
          },
          {
            term: t("forecast.term_region", locale),
            meaning: t("forecast.term_region_meaning", locale),
          },
          {
            term: t("forecast.term_train_predict", locale),
            meaning: t("forecast.term_train_predict_meaning", locale),
          },
        ]}
        steps={[
          t("forecast.step_1", locale),
          t("forecast.step_2", locale),
          t("forecast.step_3", locale),
          t("forecast.step_4", locale),
        ]}
      />

      {headline.expected != null ? (
        <section className="rounded border border-hairline bg-surface-2 p-4">
          <p className="text-small text-ink">{t("forecast.headline_blurb", locale)}</p>
          <div className="metric-grid mt-4 grid-cols-1 sm:grid-cols-2">
            <MetricCard
              label={t("forecast.headline_expected", locale)}
              value={formatPrice(headline.expected, currency)}
              hint={modelNameLabel}
            />
            <MetricCard
              label={t("forecast.headline_vs_today", locale)}
              value={formatPercent(headline.vsToday)}
              hint={t("forecast.headline_no_buy", locale)}
            />
          </div>
        </section>
      ) : null}

      {/*
        ── Published forecasts (the FUTURE axis) ────────────────────
        The forecasts the system wrote down before the session opened.
        It is here, on the Models page, because it answers "what does
        each model expect next" - and it is not on the Dashboard, because
        the Dashboard is the summary: it shows one number, not a table.

        The Dashboard's card and this table read the SAME rows from the
        `predictions` table. One source, two levels of detail.
      */}
      <section>
        <div className="section-head">
          <div>
            <h2 className="section-title">{t("forecast.published_title", locale)}</h2>
            <p className="section-sub">{t("forecast.published_sub", locale)}</p>
          </div>
        </div>
        <div className="pt-4">
          {publishedQuery.isLoading ? (
            <Loading variant="skeleton" className="h-32" />
          ) : publishedQuery.isError ? (
            <ErrorState
              message={errorMessage(publishedQuery.error, t("forecast.published_empty", locale))}
              onRetry={() => void publishedQuery.refetch()}
            />
          ) : (
            <PublishedForecastComparison
              symbol={symbol}
              targetSession={publishedQuery.data?.target_session ?? null}
              forecasts={publishedQuery.data?.forecasts ?? []}
              trainedModels={publishedQuery.data?.trained_models ?? []}
            />
          )}
        </div>
      </section>

      <section id="forecast-verification">
        <div className="section-head">
          <div>
            <h2 className="section-title">{t("forecast.verification_title", locale)}</h2>
            <p className="section-sub">{t("forecast.verification_sub", locale)}</p>
          </div>
        </div>
        <div className="pt-4">
          <ForecastVerification symbol={symbol} currency={currency} />
        </div>
      </section>

      {predict.data?.forecast_available === false && predict.data.forecast_reason ? (
        <p role="status" className="border-l-2 border-negative pl-3 text-small text-negative">
          {predict.data.forecast_reason}
        </p>
      ) : uncertainty?.available && uncertainty.levels?.p80 ? (
        <p className="text-small text-muted">
          Khoảng giá ước tính ở mức 80% là{" "}
          {formatPrice(uncertainty.levels.p80.low, currency)} – {formatPrice(uncertainty.levels.p80.high, currency)}.
          Giá thực tế có thể nằm ngoài khoảng này.
        </p>
      ) : null}

      <button
        type="button"
        onClick={() => setLabOpen((open) => !open)}
        aria-expanded={labOpen}
        className="w-full rounded-lg border border-primary/40 bg-primary/5 px-4 py-3 text-left font-semibold text-primary hover:bg-primary/10"
      >
        {locale === "vi" ? (labOpen ? "Thu gọn phần thử mô hình" : "Thử mô hình trên dữ liệu lịch sử và tạo dự báo") : (labOpen ? "Hide model experiments" : "Test models and generate a forecast")}
      </button>

      {labOpen ? (
      <>
      <ForecastPathReplay key={symbol} symbol={symbol} />
      <section className="rounded border border-hairline bg-surface-2 p-4">
        <h2 className="mb-4 font-display text-body font-semibold">
          {`${t("forecast.form_title", locale)} ${symbol}`}
        </h2>
        <div className="grid gap-4 md:grid-cols-4">
          <label className="block text-small">
            <span className="label mb-1 block">{t("forecast.model_label", locale)}</span>
            <Select value={model} onChange={(e) => setModel(e.target.value)} className="w-full">
              {MODELS.map((item) => (
                <option key={item.id} value={item.id}>{item.label}</option>
              ))}
            </Select>
          </label>
          <label className="block text-small">
            <span className="label mb-1 block">{t("forecast.horizon_label", locale)}</span>
            <Input type="number" value={horizon} onChange={(e) => setHorizon(Number(e.target.value))} />
          </label>
          {model === "lstm" ? (
            <>
              <label className="block text-small">
                <span className="label mb-1 block">{t("forecast.seq_label", locale)}</span>
                <Input type="number" value={seq} onChange={(e) => setSeq(Number(e.target.value))} />
              </label>
              <label className="block text-small">
                <span className="label mb-1 block">{t("forecast.hidden_label", locale)}</span>
                <Input type="number" value={hidden} onChange={(e) => setHidden(Number(e.target.value))} />
              </label>
              <label className="block text-small">
                <span className="label mb-1 block">{t("forecast.layers_label", locale)}</span>
                <Input type="number" value={layers} onChange={(e) => setLayers(Number(e.target.value))} />
              </label>
              <label className="block text-small">
                <span className="label mb-1 block">{t("forecast.epochs_label", locale)}</span>
                <Input type="number" value={epochs} onChange={(e) => setEpochs(Number(e.target.value))} />
              </label>
            </>
          ) : null}
          <div className="flex flex-wrap items-end gap-2 md:col-span-2">
            <Button
              variant="primary"
              onClick={() => void onTrainAndPredict()}
              disabled={train.isPending || predict.isPending}
            >
              {train.isPending || predict.isPending ? (
                <>
                  <Loader2 size={14} className="animate-spin" />
                  {t("forecast.running", locale)}
                </>
              ) : (
                <>
                  <Play size={14} />
                  {t("forecast.train_predict", locale)}
                </>
              )}
            </Button>
            <Button variant="outline" onClick={() => void onPredict()} disabled={train.isPending || predict.isPending}>
              {predict.isPending ? (
                <>
                  <Loader2 size={14} className="animate-spin" />
                  {t("forecast.predicting", locale)}
                </>
              ) : (
                <>
                  <Play size={14} />
                  {t("forecast.reuse_model", locale)}
                </>
              )}
            </Button>
          </div>
        </div>

        {(train.isPending || predict.isPending) ? (
          <div className="mt-4 flex items-center gap-3 rounded border border-hairline bg-surface-2 px-3 py-2 text-small text-ink">
            <Loader2 size={14} className="animate-spin" />
            {t("forecast.running_note", locale)}
          </div>
        ) : null}
        {train.isError ? <ErrorState message={errorMessage(train.error, t("forecast.train_error", locale))} /> : null}
        {predict.isError ? (
          <ErrorState message={errorMessage(predict.error, t("forecast.predict_error", locale))} />
        ) : null}
      </section>

      {/* Metrics: four numbers in a hairline-divided row, no boxes. */}
      {metrics ? <section>
        <h3 className="mb-2 font-semibold">{locale === "vi" ? "Kết quả trên tập kiểm tra" : "Test set metrics"}</h3>
        <div className="metric-grid grid-cols-2">
          <MetricCard label={t("forecast.metric_mae", locale)} value={formatNumber(metrics?.mae)} hint={t("forecast.hint_mae", locale)} />
          <MetricCard
            label={t("forecast.metric_direction", locale)}
            value={formatPercent(metrics?.directional_accuracy)}
            hint={t("forecast.headline_direction_near_half", locale)}
          />
        </div>
        {metricsSource === "chart_holdout" ? (
          <p className="mt-3 text-small text-muted">
            {t("forecast.metrics_note", locale)}
          </p>
        ) : null}
        {/* The baseline comparison sits right under the metrics, because it
            is what turns those four numbers into a judgement. */}
        <div className="mt-4">
          <ForecastBaselinePanel metrics={metrics} baseline={baseline} />
        </div>
      </section> : null}

      <section>
        <div className="section-head">
          <div>
            <h2 className="section-title">{t("forecast.chart_title", locale)}</h2>
            <p className="section-sub">
              Đường dự báo thể hiện giá đóng cửa ước tính. Giá thực tế vẫn có thể biến động mạnh ngay cả khi đường dự báo gần như nằm ngang.
            </p>
          </div>
        </div>
        <div className="pt-4">
          {predict.data?.forecast_available === false && predict.data.forecast_reason ? (
            <p role="status" className="mb-3 border-l-2 border-negative pl-3 text-small text-negative">
              {t("forecast.no_new_forecast", locale)} {predict.data.forecast_reason}
            </p>
          ) : null}
          {predictions.length ? (
            <ForecastChart data={predictions} uncertainty={uncertainty} />
          ) : (
            <EmptyState
              message={t("forecast.empty_chart", locale)}
              hint={t("forecast.empty_chart_hint", locale)}
            />
          )}
        </div>
        {uncertainty ? (
          <div className="mt-4">
            <ForecastUncertaintyPanel uncertainty={uncertainty} />
          </div>
        ) : null}
      </section>

      <section>
        <div className="section-head">
          <h2 className="section-title">{t("forecast.compare_title", locale)}</h2>
          <Button variant="outline" size="sm" onClick={() => void onCompare()}>
            <GitCompare size={13} />
            {t("forecast.compare_all", locale)}
          </Button>
        </div>
        <div className="mt-4 overflow-x-auto rounded border border-hairline bg-surface shadow-sm">
          <table className="table">
            <thead>
              <tr>
                {["Mô hình", "Sai số MAE", "Tỷ lệ đúng hướng"].map((col) => (
                  <th key={col}>{col}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {(compare || []).map((row, i) => (
                <tr key={row.model_name}>
                  <td>
                    <div className="flex items-center gap-2">
                      <span className="font-mono font-semibold text-ink">{row.model_name}</span>
                    {commonComparison && i === 0 && compare && compare.length > 1 && row.mae != null && row.mae === Math.min(...compare.filter((r) => r.mae != null).map((r) => r.mae!)) ? <Badge variant="primary">{t("forecast.best_mae", locale)}</Badge> : null}
                    </div>
                  </td>
                  <td className="font-mono tabular-nums">{formatNumber(row.mae)}</td>
                  <td className="font-mono tabular-nums">{formatPercent(row.directional_accuracy)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {!compare ? (
            <div className="px-4 py-6 text-center text-small text-muted">
              {t("forecast.compare_empty", locale)}
            </div>
          ) : null}
          {compareNote ? <p className="px-4 py-3 text-small text-muted">{compareNote}</p> : null}
        </div>
      </section>


      </>
      ) : null}
    </div>
  );
}
