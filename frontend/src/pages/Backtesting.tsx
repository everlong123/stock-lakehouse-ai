import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Explainer } from "@/components/common/Explainer";
import { PageHeader } from "@/components/common/PageHeader";
import { MultiSymbolWalkForward } from "@/components/backtesting/MultiSymbolWalkForward";
import { SingleSymbolBacktest } from "@/components/backtesting/SingleSymbolBacktest";
import { SingleSymbolWalkForward } from "@/components/backtesting/SingleSymbolWalkForward";
import { fetchBacktestLimits } from "@/api/backtesting";
import { useI18n, t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { strategyName, strategySummary } from "@/utils/backtestLabels";

type TabId = "single" | "windows" | "population";

/**
 * Đánh giá cùng một chiến lược ở ba phạm vi.
 * Tab đầu mô phỏng trên một mã. Tab thứ hai kiểm thử ngoài mẫu qua nhiều cửa sổ.
 * Tab cuối tổng hợp kết quả trên nhiều mã để xem chiến lược có ổn định không.
 */
export function BacktestingPage() {
  const { locale } = useI18n();
  // Mở tab mô phỏng một mã khi vào trang.
  const [tab, setTab] = useState<TabId>("single");
  // Lưu chiến lược ở cấp trang để cả ba tab đều dùng lựa chọn này.
  const [strategy, setStrategy] = useState("ma_crossover");

  // Lấy giới hạn từ máy chủ để biểu mẫu kiểm tra theo đúng quy tắc của API.
  // Kết quả được dùng lại trong 30 phút. Nếu tải lỗi, truy vấn này không tự thử lại.
  const limitsQuery = useQuery({
    queryKey: ["backtest-limits"],
    queryFn: fetchBacktestLimits,
    staleTime: 30 * 60 * 1000,
    retry: 0,
  });
  const limits = limitsQuery.data ?? null;
  // Tìm thông số của chiến lược đang chọn trong danh mục đã tải.
  const strategySpec = limits?.strategies.find((item) => item.id === strategy);

  // Khai báo nhãn và mô tả cho từng phạm vi kiểm thử.
  const tabs: Array<{ id: TabId; label: string; hint: string }> = [
    { id: "single", label: t("backtest.tab_single", locale), hint: t("backtest.tab_single_hint", locale) },
    {
      id: "windows",
      label: t("backtest.tab_windows", locale),
      hint: t("backtest.tab_windows_hint", locale),
    },
    {
      id: "population",
      label: t("backtest.tab_population", locale),
      hint: t("backtest.tab_population_hint", locale),
    },
  ];

  return (
    <div className="space-y-10">
      {/* Hiển thị tiêu đề và mô tả trang theo ngôn ngữ đang dùng. */}
      <PageHeader
        section={t("nav.models", locale)}
        title={t("backtest.title", locale)}
        subtitle={t("backtest.subtitle", locale)}
      />

      {/* Đổi phạm vi kiểm thử khi bấm tab. aria-selected báo tab đang mở cho trình đọc màn hình. */}
      <div
        role="tablist"
        aria-label={t("backtest.scope_label", locale)}
        className="flex items-center gap-1 border-b border-hairline"
      >
        {tabs.map((item) => (
          <button
            key={item.id}
            role="tab"
            aria-selected={tab === item.id}
            onClick={() => setTab(item.id)}
            className={cn(
              "relative -mb-px flex min-h-11 flex-col justify-center border-b-2 px-4 text-left transition-colors",
              tab === item.id
                ? "border-primary text-ink"
                : "border-transparent text-muted hover:text-ink",
            )}
          >
            <span className={cn("text-small", tab === item.id && "font-semibold")}>
              {item.label}
            </span>
            <span className="font-mono text-label uppercase text-muted">{item.hint}</span>
          </button>
        ))}
      </div>

      {/* Chọn chiến lược dùng chung. Mỗi nút báo trạng thái đã chọn qua aria-checked. */}
      <section>
        <div className="section-head">
          <h2 className="section-title">{t("backtest.strategy_title", locale)}</h2>
          <span className="font-mono text-label uppercase text-muted">
            {strategyName(strategy, strategySpec?.label ?? strategy, locale)}
          </span>
        </div>
        <div className="pt-4">
          <div
            role="radiogroup"
            aria-label={t("backtest.strategy_label", locale)}
            className="flex flex-wrap gap-x-8 gap-y-4"
          >
            {(limits?.strategies ?? []).map((spec) => {
              // Dùng cùng một cờ để đổi màu, dấu tròn và trạng thái của nút lựa chọn.
              const active = strategy === spec.id;
              return (
                <button
                  key={spec.id}
                  role="radio"
                  aria-checked={active}
                  onClick={() => setStrategy(spec.id)}
                  className="group flex min-h-11 items-center gap-3 text-left"
                >
                  <span
                    className={cn(
                      "flex h-4 w-4 shrink-0 items-center justify-center rounded-full border transition-colors",
                      active ? "border-primary" : "border-hairline",
                    )}
                  >
                    {active ? <span className="h-2 w-2 rounded-full bg-primary" /> : null}
                  </span>
                  <span>
                    <span
                      className={cn(
                        "block text-small font-semibold",
                        active ? "text-ink" : "text-muted",
                      )}
                    >
                      {strategyName(spec.id, spec.label, locale)}
                    </span>
                    <span className="block max-w-md text-label leading-snug text-muted">
                      {strategySummary(spec.id, spec.summary, locale)}
                    </span>
                  </span>
                </button>
              );
            })}
          </div>
        </div>
      </section>

      {/* Chỉ dựng nội dung của tab đang mở và truyền vào chiến lược đã chọn. */}
      {tab === "single" ? (
        <>
          <Explainer
            title={t("backtest.explainer_title", locale)}
            intro={t("backtest.explainer_intro", locale)}
            items={[
              {
                term: t("backtest.term_ma", locale),
                meaning: t("backtest.term_ma_meaning", locale),
              },
              {
                term: t("backtest.term_rsi", locale),
                meaning: t("backtest.term_rsi_meaning", locale),
              },
              {
                term: t("backtest.term_equity", locale),
                meaning: t("backtest.term_equity_meaning", locale),
              },
              {
                term: t("backtest.term_return", locale),
                meaning: t("backtest.term_return_meaning", locale),
              },
              {
                term: t("backtest.term_drawdown", locale),
                meaning: t("backtest.term_drawdown_meaning", locale),
              },
              {
                term: t("backtest.term_sharpe", locale),
                meaning: t("backtest.term_sharpe_meaning", locale),
              },
              {
                term: t("backtest.term_winrate", locale),
                meaning: t("backtest.term_winrate_meaning", locale),
              },
              {
                term: t("backtest.term_profit", locale),
                meaning: t("backtest.term_profit_meaning", locale),
              },
              {
                term: t("backtest.term_fees", locale),
                meaning: t("backtest.term_fees_meaning", locale),
              },
              {
                term: t("backtest.term_bh", locale),
                meaning: t("backtest.term_bh_meaning", locale),
              },
            ]}
            steps={[
              t("backtest.step_1", locale),
              t("backtest.step_2", locale),
              t("backtest.step_3", locale),
              t("backtest.step_4", locale),
              t("backtest.step_5", locale),
            ]}
          />
          <SingleSymbolBacktest strategy={strategy} limits={limits} />
        </>
      ) : tab === "windows" ? (
        <SingleSymbolWalkForward strategy={strategy} limits={limits} />
      ) : (
        <MultiSymbolWalkForward strategy={strategy} />
      )}
    </div>
  );
}
