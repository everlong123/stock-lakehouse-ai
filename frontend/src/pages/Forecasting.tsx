import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { fetchPublishedForecasts } from "@/api/forecasting";
import { errorMessage } from "@/api/client";
import { ErrorState } from "@/components/common/ErrorState";
import { Loading } from "@/components/common/Loading";
import { PriceBasisNotice } from "@/components/common/PriceBasisNotice";
import { fetchLatest } from "@/api/stocks";
import { PageHeader } from "@/components/common/PageHeader";
import { PublishedForecastComparison } from "@/components/forecasting/PublishedForecastComparison";
import { ForecastPathReplay } from "@/components/forecasting/ForecastPathReplay";
import { ForecastVerification } from "@/components/forecasting/ForecastVerification";
import { useMarket } from "@/hooks/useMarket";
import { useI18n, t } from "@/lib/i18n";
import { currencyForSymbol } from "@/utils/format";
import { GlobalForecasts } from "./GlobalForecasts";

// Trang dự báo theo mã đang chọn. Các thành phần bên dưới hiển thị kết quả đã công bố và công cụ thử
// mô hình.
export function ForecastingPage() {
  const { symbol } = useMarket();
  const { locale } = useI18n();
  const currency = currencyForSymbol(symbol);
  // useState trả về một cặp. showGlobal là giá trị của lần hiển thị hiện tại, setShowGlobal yêu cầu
  // React cập nhật giá trị và vẽ lại giao diện.
  const [showGlobal, setShowGlobal] = useState(false);
  // useQuery quản lý việc tải dữ liệu. queryKey nhận diện kết quả trong bộ nhớ đệm, queryFn là hàm
  // được gọi để lấy dữ liệu.
  const current = useQuery({
    queryKey: ["latest", symbol],
    queryFn: () => fetchLatest(symbol),
    staleTime: 60_000,
    retry: 1,
  });
  const publishedQuery = useQuery({
    queryKey: ["published-forecasts", symbol],
    queryFn: () => fetchPublishedForecasts(symbol),
    staleTime: 60 * 1000,
    retry: 1,
  });

  return (
    <div className="space-y-6">
      <PageHeader
        section={t("nav.models", locale)}
        title={t("nav.forecast", locale)}
        subtitle={locale === "vi" ? "Anchor lưu dự báo trước giờ mở cửa rồi so sánh với giá đóng cửa thực tế." : "Anchor saves forecasts before the market opens and checks them against the actual close."}
        aside={
          <span className="rounded border border-hairline bg-surface-2 px-2 py-1 font-mono text-small font-semibold text-ink">
            {symbol}
          </span>
        }
      />

      <PriceBasisNotice symbol={symbol} quote={current.data} forecasts={publishedQuery.data?.forecasts} unavailable={current.isError} />
      <section className="panel p-4 sm:p-5">
        <div className="section-head">
          <div>
            <h2 className="section-title">{publishedQuery.data?.target_closed
              ? (locale === "vi" ? "Dự báo đã lưu cho phiên vừa qua" : "Archived session forecast")
              : (locale === "vi" ? "Dự báo cho phiên kế tiếp · T+1" : "Next-session forecast · T+1")}</h2>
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
              currency={currency}
              reasonCode={publishedQuery.data?.reason_code}
              targetSession={publishedQuery.data?.target_session ?? null}
              targetClosed={publishedQuery.data?.target_closed}
              forecasts={publishedQuery.data?.forecasts ?? []}
              trainedModels={publishedQuery.data?.trained_models ?? []}
            />
          )}
        </div>
      </section>

      <section id="forecast-verification" className="panel p-4 sm:p-5">
        <div className="section-head">
          <div>
            <h2 className="section-title">{locale === "vi" ? "Dự báo sát giá thực tế đến đâu?" : "How close were the forecasts?"}</h2>
          </div>
        </div>
        <div className="pt-4">
          <ForecastVerification symbol={symbol} currency={currency} />
        </div>
      </section>

      <ForecastPathReplay key={symbol} symbol={symbol} />

      <details className="panel p-4"
        onToggle={event => setShowGlobal(event.currentTarget.open)}>
        <summary className="cursor-pointer font-medium text-ink">
          {locale === "vi" ? "Thử nghiệm dự báo nhiều kỳ hạn · Global LSTM" : "Experimental forecasts by horizon · Global LSTM"}
        </summary>
        {showGlobal && <div className="mt-4"><GlobalForecasts key={symbol} symbol={symbol} /></div>}
      </details>
      <Link to="/verification" className="inline-block font-medium text-primary underline">
        {locale === "vi" ? "Kiểm chứng thử nghiệm trên nhiều thị trường →" : "Verify experimental forecasts across markets →"}
      </Link>
    </div>
  );
}
