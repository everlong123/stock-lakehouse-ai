import { useMemo } from "react";
import { AlertTriangle, Loader2, Play } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { useI18n, t, Locale } from "@/lib/i18n";
import { currencyForSymbol } from "@/utils/format";
import {
  parameterHelp,
  parameterLabel,
  strategyName,
  strategySummary,
} from "@/utils/backtestLabels";
import { StrategyParameterSpec, StrategySpec } from "@/types/backtesting";

/**
 * The parameter form.
 *
 * WHY THE VALIDATION HAPPENS HERE, BEFORE THE REQUEST
 * -----------------------------------------------------
 * The reader reported that changing ANY parameter produced a bare
 * HTTP 422 with no field named. The server now names the field - but a
 * form that can send an invalid request is still a form that makes the
 * reader wait for a round trip to learn they typed something wrong.
 *
 * So the form refuses the invalid value HERE, with the SAME rule the
 * server applies. The rule comes from the catalog the server serves
 * through `/backtests/limits`, so the two cannot drift apart: there is
 * one description of every bound, and the form reads it.
 *
 * WHY ONLY THE RUNNING STRATEGY'S PARAMETERS ARE SHOWN
 * -----------------------------------------------------
 * A form that shows the MA windows while the RSI strategy is running
 * is a form that invites the reader to change a field the run never
 * reads - and to be confused about why nothing changed. The catalog
 * says which parameters belong to which strategy, so the form shows
 * exactly those.
 */
export interface BacktestParameterFormProps {
  strategy: StrategySpec | undefined;
  /** The current value of every parameter, keyed by parameter name. */
  values: Record<string, number>;
  onChange: (key: string, value: number) => void;
  /** The values that are NOT strategy parameters. */
  capital: number;
  fee: number;
  slippage: number;
  onCapitalChange: (value: number) => void;
  onFeeChange: (value: number) => void;
  onSlippageChange: (value: number) => void;
  onRun: () => void;
  running: boolean;
  error: string | null;
  limits?: {
    initial_capital: { min: number; max: number };
    transaction_fee: { min: number; max: number };
    slippage: { min: number; max: number };
  } | null;
  /** The label of the running action, e.g. "Chạy backtest". */
  runLabel: string;
  runningLabel: string;
  /** The symbol the run is about. */
  symbol: string;
}

interface FieldProblem {
  key: string;
  message: string;
}

/**
 * The problems with the CURRENT values, in the order they should be
 * shown.
 *
 * WHY IT IS COMPUTED HERE AND NOT IN THE COMPONENT BODY
 * -----------------------------------------------------
 * The rule is the same for every parameter and it is not obvious: the
 * cross-field rule depends on the strategy, and its wording differs
 * between MA and RSI. Keeping it in one function means the form and
 * the server's catalog describe the same rule in the same place.
 */
// Tổng hợp lỗi tham số để biểu mẫu chỉ rõ trường cần chỉnh.
export function parameterProblems(
  strategy: StrategySpec | undefined,
  values: Record<string, number>,
  locale: Locale = "vi",
): FieldProblem[] {
  if (!strategy) return [];
  // Gom các lỗi tham số để hiển thị cạnh từng trường.
  const problems: FieldProblem[] = [];

  for (const parameter of strategy.parameters) {
    const raw = values[parameter.key];
    // The label in the message follows the reader's language, so a
    // validation error never mixes two languages in one sentence.
    const label = parameterLabel(parameter.key, parameter.label, locale);
    if (raw === undefined || raw === null || Number.isNaN(raw)) {
      problems.push({
        key: parameter.key,
        message: t("backtest.err_param_missing", locale).replace("{label}", label),
      });
      continue;
    }
    if (parameter.integer && Math.abs(raw - Math.round(raw)) > 1e-9) {
      problems.push({
        key: parameter.key,
        message: t("backtest.err_param_integer", locale).replace("{label}", label),
      });
      continue;
    }
    if (raw < parameter.min || raw > parameter.max) {
      problems.push({
        key: parameter.key,
        message: t("backtest.err_param_range", locale)
          .replace("{label}", label)
          .replace("{min}", String(parameter.min))
          .replace("{max}", String(parameter.max)),
      });
    }
  }

  // The cross-field rule.
  const short = values.short_window;
  const long = values.long_window;
  if (strategy.id === "ma_crossover" && short !== undefined && long !== undefined) {
    if (short >= long) {
      problems.push({
        key: "short_window",
        message: t("backtest.err_ma_order", locale)
          .replace("{short}", String(short))
          .replace("{long}", String(long)),
      });
    }
  }
  const lower = values.lower_threshold;
  const upper = values.upper_threshold;
  if (strategy.id === "rsi_strategy" && lower !== undefined && upper !== undefined) {
    if (lower >= upper) {
      problems.push({
        key: "lower_threshold",
        message: t("backtest.err_threshold_order", locale)
          .replace("{lower}", String(lower))
          .replace("{upper}", String(upper)),
      });
    }
  }

  return problems;
}

/**
 * The strategy's one-sentence description, in the reader's language.
 *
 * The server writes it in Vietnamese, so the page looks it up by the
 * strategy ID. An unknown ID falls back to the server's sentence, which
 * keeps a future third strategy readable instead of blank.
 */
export function BacktestParameterForm({
  strategy,
  values,
  onChange,
  capital,
  fee,
  slippage,
  onCapitalChange,
  onFeeChange,
  onSlippageChange,
  onRun,
  running,
  error,
  limits,
  runLabel,
  runningLabel,
  symbol,
}: BacktestParameterFormProps) {
  const { locale } = useI18n();
  const problems = useMemo(
    () => parameterProblems(strategy, values, locale),
    [strategy, values, locale],
  );
  // Lập bảng tra cứu lỗi theo tên tham số.
  const problemByKey = useMemo(() => {
    const map = new Map<string, string>();
    for (const problem of problems) {
      if (!map.has(problem.key)) map.set(problem.key, problem.message);
    }
    return map;
  }, [problems]);

  const capitalBounds = limits?.initial_capital ?? { min: 1, max: 1e9 };
  const feeBounds = limits?.transaction_fee ?? { min: 0, max: 0.05 };
  const slippageBounds = limits?.slippage ?? { min: 0, max: 0.05 };
  const currency = currencyForSymbol(symbol);

  return (
    <section className="rounded-lg border border-hairline bg-surface-2 p-4">
      <div className="section-head">
        <h2 className="section-title">{`${runLabel} · ${symbol}`}</h2>
        {strategy ? (
          <span className="font-mono text-label uppercase text-muted">{strategyName(strategy.id, strategy.label, locale)}</span>
        ) : null}
      </div>
      {strategy?.summary ? (
        <p className="mt-2 max-w-3xl text-small text-muted">
          {/*
            THE SUMMARY IS A SERVER-SIDE VIETNAMESE SENTENCE, SO THE PAGE
            REBUILDS IT FROM THE STRATEGY ID when it knows the strategy.
            "ma_crossover" and "rsi_strategy" are the two strategies the
            catalog serves, so the mapping is complete - and if the server
            ever adds a third one, the server's sentence is used instead.
          */}
          {strategySummary(strategy.id, strategy.summary, locale)}
        </p>
      ) : null}

      <div className="mt-4 grid gap-4 md:grid-cols-4">
        <label className="block text-small">
          <span className="label mb-1 block">
            {t("backtest.capital", locale)} · {currency}
          </span>
          <Input
            type="number"
            value={capital}
            min={capitalBounds.min}
            max={capitalBounds.max}
            onChange={(e) => onCapitalChange(Number(e.target.value))}
          />
          <span className="mt-1 block text-label leading-snug text-muted">
            {t("backtest.capital_hint", locale)}
          </span>
        </label>
        <label className="block text-small">
          <span className="label mb-1 block">
            {t("backtest.fee", locale)} · {t("backtest.unit_ratio", locale)}
          </span>
          <Input
            type="number"
            step="0.0001"
            value={fee}
            min={feeBounds.min}
            max={feeBounds.max}
            onChange={(e) => onFeeChange(Number(e.target.value))}
          />
          <span className="mt-1 block text-label leading-snug text-muted">
            {t("backtest.fee_hint", locale)}{" "}
            {Number.isFinite(fee) ? `(${t("backtest.ratio_equals", locale)} ${(fee * 100).toFixed(2)}%)` : ""}
          </span>
        </label>
        <label className="block text-small">
          <span className="label mb-1 block">
            {t("backtest.slippage", locale)} · {t("backtest.unit_ratio", locale)}
          </span>
          <Input
            type="number"
            step="0.0001"
            value={slippage}
            min={slippageBounds.min}
            max={slippageBounds.max}
            onChange={(e) => onSlippageChange(Number(e.target.value))}
          />
          <span className="mt-1 block text-label leading-snug text-muted">
            {t("backtest.slippage_hint", locale)}{" "}
            {Number.isFinite(slippage)
              ? `(${t("backtest.ratio_equals", locale)} ${(slippage * 100).toFixed(2)}%)`
              : ""}
          </span>
        </label>

        {strategy?.parameters.map((parameter) => (
          <ParameterField
            key={parameter.key}
            parameter={parameter}
            value={values[parameter.key] ?? parameter.default}
            problem={problemByKey.get(parameter.key)}
            onChange={(value) => onChange(parameter.key, value)}
          />
        ))}

        <div className="flex items-end md:col-span-2">
          <Button
            variant="primary"
            onClick={onRun}
            disabled={running || problems.length > 0}
            className="w-full"
          >
            {running ? (
              <>
                <Loader2 size={14} className="animate-spin" />
                {runningLabel}
              </>
            ) : (
              <>
                <Play size={14} />
                {runLabel} · {symbol}
              </>
            )}
          </Button>
        </div>
      </div>

      {problems.length ? (
        <ul className="mt-4 space-y-2 border-l-2 border-negative pl-3">
          {problems.map((problem) => (
            <li key={`${problem.key}-${problem.message}`} className="text-small text-negative">
              {problem.message}
            </li>
          ))}
        </ul>
      ) : null}

      {error ? (
        <p className="mt-4 flex items-start gap-2 text-small text-negative">
          <AlertTriangle size={14} className="mt-0.5 shrink-0" />
          {error}
        </p>
      ) : null}
    </section>
  );
}

// Dựng điều khiển nhập liệu từ schema của từng tham số chiến lược.
function ParameterField({
  parameter,
  value,
  problem,
  onChange,
}: {
  parameter: StrategyParameterSpec;
  value: number;
  problem?: string;
  onChange: (value: number) => void;
}) {
  const { locale } = useI18n();
  const unitKey =
    parameter.key === "short_window" || parameter.key === "long_window" || parameter.key === "rsi_period"
      ? "backtest.unit_sessions"
      : parameter.key === "lower_threshold" || parameter.key === "upper_threshold"
        ? "backtest.unit_rsi"
        : null;
  return (
    <label className="block text-small">
      <span className="label mb-1 block">
        {parameterLabel(parameter.key, parameter.label, locale)}
        {unitKey ? ` · ${t(unitKey, locale)}` : ""}
      </span>
      <Input
        type="number"
        value={value}
        min={parameter.min}
        max={parameter.max}
        step={parameter.integer ? 1 : parameter.step}
        aria-invalid={problem ? true : undefined}
        className={cn(problem && "border-negative")}
        onChange={(e) => onChange(Number(e.target.value))}
      />
      {problem ? (
        <span className="mt-1 block text-label leading-snug text-negative">{problem}</span>
      ) : parameter.help ? (
        <span className="mt-1 block text-label leading-snug text-muted">
          {parameterHelp(parameter.key, parameter.help, locale)}
        </span>
      ) : null}
    </label>
  );
}
