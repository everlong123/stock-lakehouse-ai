import { AlertTriangle, Loader2, Play } from "lucide-react";
import { Details } from "@/components/common/Details";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { useI18n, t, Locale } from "@/lib/i18n";
import { currencyForSymbol, formatPercent, formatNumber } from "@/utils/format";
import { parameterHelp, parameterLabel } from "@/utils/backtestLabels";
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
// Kiểu BacktestParameterFormProps mô tả dữ liệu có các trường như strategy, values, onChange.
// TypeScript dùng mô tả này để kiểm tra cách truyền và đọc dữ liệu.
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
  additionalProblems?: FieldProblem[];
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

// Kiểu FieldProblem mô tả dữ liệu có các trường như key, message. TypeScript dùng mô tả này để kiểm
// tra cách truyền và đọc dữ liệu.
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
// React dùng phần JSX trả về để dựng giao diện của BacktestParameterForm. Phần tử ngoài cùng ở nhánh
// này là <section>.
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
  additionalProblems = [],
  error,
  limits,
  runLabel,
  runningLabel,
  symbol,
}: BacktestParameterFormProps) {
  const { locale } = useI18n();
  const capitalBounds = limits?.initial_capital ?? { min: 1, max: 1e9 };
  const feeBounds = limits?.transaction_fee ?? { min: 0, max: 0.05 };
  const slippageBounds = limits?.slippage ?? { min: 0, max: 0.05 };
  const problems = parameterProblems(strategy, values, locale);
  for (const [key, value, bounds] of [
    ["capital", capital, capitalBounds],
    ["fee", fee, feeBounds],
    ["slippage", slippage, slippageBounds],
  ] as const) {
    if (!Number.isFinite(value) || value < bounds.min || value > bounds.max) {
      problems.push({
        key,
        message: t("backtest.err_param_range", locale)
          .replace("{label}", t(`backtest.${key}`, locale))
          .replace("{min}", formatNumber(bounds.min, key === "capital" ? 0 : 4))
          .replace("{max}", formatNumber(bounds.max, key === "capital" ? 0 : 4)),
      });
    }
  }
  problems.push(...additionalProblems);
  const problemByKey = new Map<string, string>();
  for (const problem of problems) {
    if (!problemByKey.has(problem.key)) problemByKey.set(problem.key, problem.message);
  }
  const currency = currencyForSymbol(symbol);

  return (
    <section className="panel p-4 sm:p-5">
      <div className="grid items-end gap-4 sm:grid-cols-[minmax(0,1fr)_minmax(15rem,35%)]">
        <label className="block text-small">
          <span className="label mb-1 block">
            {t("backtest.capital", locale)} · {currency}
          </span>
          <Input
            type="number"
            value={Number.isFinite(capital) ? capital : ""}
            aria-invalid={problemByKey.has("capital") || undefined}
            className="aria-[invalid=true]:border-negative"
            min={capitalBounds.min}
            max={capitalBounds.max}
            onChange={(e) => onCapitalChange(e.currentTarget.valueAsNumber)}
          />
        </label>
        <div className="flex items-end">
          <Button variant="primary" onClick={onRun} disabled={running || !strategy || problems.length > 0} className="w-full">
            {running ? <><Loader2 size={14} className="animate-spin" />{runningLabel}</> : <><Play size={14} />{runLabel} · {symbol}</>}
          </Button>
        </div>
      </div>
      <div className="mt-4">
        <Details keepMounted title={
          locale === "vi"
            ? `Tùy chỉnh quy tắc và chi phí · Phí ${formatPercent(fee)} · Trượt giá ${formatPercent(slippage)}`
            : `Rule and cost settings · Fee ${formatPercent(fee)} · Slippage ${formatPercent(slippage)}`
        }>
        <div className="grid gap-4 pt-2 md:grid-cols-2">
        <label className="block text-small">
          <span className="label mb-1 block">
            {t("backtest.fee", locale)} · {t("backtest.unit_ratio", locale)}
          </span>
          <Input
            type="number"
            step="0.0001"
            value={Number.isFinite(fee) ? fee : ""}
            aria-invalid={problemByKey.has("fee") || undefined}
            className="aria-[invalid=true]:border-negative"
            min={feeBounds.min}
            max={feeBounds.max}
            onChange={(e) => onFeeChange(e.currentTarget.valueAsNumber)}
          />
          <span className="mt-1 block text-label leading-snug text-muted">
            {t("backtest.fee_hint", locale)}{" "}
            {Number.isFinite(fee) ? `(${t("backtest.ratio_equals", locale)} ${formatPercent(fee)})` : ""}
          </span>
        </label>
        <label className="block text-small">
          <span className="label mb-1 block">
            {t("backtest.slippage", locale)} · {t("backtest.unit_ratio", locale)}
          </span>
          <Input
            type="number"
            step="0.0001"
            value={Number.isFinite(slippage) ? slippage : ""}
            aria-invalid={problemByKey.has("slippage") || undefined}
            className="aria-[invalid=true]:border-negative"
            min={slippageBounds.min}
            max={slippageBounds.max}
            onChange={(e) => onSlippageChange(e.currentTarget.valueAsNumber)}
          />
          <span className="mt-1 block text-label leading-snug text-muted">
            {t("backtest.slippage_hint", locale)}{" "}
            {Number.isFinite(slippage)
              ? `(${t("backtest.ratio_equals", locale)} ${formatPercent(slippage)})`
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

        </div>
        </Details>
      </div>

      {problems.length ? (
        <ul role="alert" className="mt-4 space-y-2 border-l-2 border-negative pl-3">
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
        value={Number.isFinite(value) ? value : ""}
        min={parameter.min}
        max={parameter.max}
        step={parameter.integer ? 1 : parameter.step}
        aria-invalid={problem ? true : undefined}
        className={cn(problem && "border-negative")}
        onChange={(e) => onChange(e.currentTarget.valueAsNumber)}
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
