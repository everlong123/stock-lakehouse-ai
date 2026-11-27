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
import { strategySummary } from "@/utils/backtestLabels";

type TabId = "single" | "windows" | "population";

/**
 * Strategy evaluation — one page, three scales.
 *
 * WHY THREE TABS AND NOT TWO
 * --------------------------
 * The reader has two questions, and they need different amounts of
 * evidence:
 *
 * 1. "What happened on this stock?"  → the single-symbol backtest.
 * 2. "Does it hold up on data it never saw, and does it beat simply
 *    holding?" → the walk-forward.
 * 3. "Does it hold up ACROSS many stocks?" → the multi-symbol report.
 *
 * The walk-forward used to be invisible on the page: only the agent
 * could run it, and only its AGGREGATE over many symbols was published.
 * So the reader could read the population median and never see a single
 * out-of-sample window - which is the measurement the median is made of.
 *
 * WHY THE SCALES ARE ORDERED SMALLEST TO LARGEST
 * ----------------------------------------------
 * A reader should meet the concrete measurement before the aggregate:
 * one symbol, then one symbol over many windows, then the population.
 * Each step widens the sample and the claim gets weaker, so the order
 * walks the reader from "I can check this by hand" to "this is what
 * happens across the universe".
 *
 * WHY THE STRATEGY IS PAGE-LEVEL STATE
 * ------------------------------------
 * The page owns the strategy so that all three tabs measure the SAME
 * rule. Splitting the choice across the tabs would let a reader compare
 * a MA run against an RSI report without noticing.
 */
export function BacktestingPage() {
  const { locale } = useI18n();
  const [tab, setTab] = useState<TabId>("single");
  // The strategy is page-level state so BOTH tabs measure the same rule.
  const [strategy, setStrategy] = useState("ma_crossover");

  /**
   * The catalog the form reads.
   *
   * WHY IT IS FETCHED AND NOT HARD-CODED
   * ------------------------------------
   * The bounds and the cross-field rule used to be written twice - once
   * in the backend schema, once in the form - and the two drifted apart.
   * That is how the reader ended up with a bare HTTP 422 when changing
   * a parameter. The catalog is served by the backend, so the form can
   * refuse an invalid value BEFORE the request, using the same rule.
   */
  const limitsQuery = useQuery({
    queryKey: ["backtest-limits"],
    queryFn: fetchBacktestLimits,
    staleTime: 30 * 60 * 1000,
    retry: 0,
  });
  const limits = limitsQuery.data ?? null;
  const strategySpec = limits?.strategies.find((item) => item.id === strategy);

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
      {/*
        ── The page header ───────────────────────────────────────────
        The strategy is page-level state, so it is named in the header:
        the reader can see which rule the whole page measures.
      */}
      <PageHeader
        section={t("nav.models", locale)}
        title={t("backtest.title", locale)}
        subtitle={t("backtest.subtitle", locale)}
      />

      {/*
        ── The tab strip ────────────────────────────────────────────
        Three readings of the same evaluation, so they read as a switch
        inside one section rather than three links in the sitemap.

        WHY THE STRIP IS ITS OWN ROW ABOVE THE STRATEGY PICKER: the
        strategy picker is a page-level control that ALL tabs share, so
        it sits BELOW the switch that decides which reading is on screen.
      */}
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

      {/*
        ── The shared strategy picker ───────────────────────────────
        ONE strategy for the whole page. Every tab must describe the
        same rule, otherwise they answer different questions.
      */}
      <section>
        <div className="section-head">
          <h2 className="section-title">{t("backtest.strategy_title", locale)}</h2>
          <span className="font-mono text-label uppercase text-muted">
            {strategySpec?.label ?? strategy}
          </span>
        </div>
        <div className="pt-4">
          <div
            role="radiogroup"
            aria-label={t("backtest.strategy_label", locale)}
            className="flex flex-wrap gap-x-8 gap-y-4"
          >
            {(limits?.strategies ?? []).map((spec) => {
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
                      {spec.label}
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
