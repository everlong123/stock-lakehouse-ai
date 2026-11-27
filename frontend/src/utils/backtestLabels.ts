import { t, Locale } from "@/lib/i18n";

/**
 * Look up a server-provided label in the reader's language.
 *
 * WHY THE SERVER SENDS A KEY ALONGSIDE THE TEXT
 * ----------------------------------------------
 * The backtest catalog (backend/app/backtesting/strategy_catalog.py) and
 * the verdict builder (backend/app/backtesting/engine.py) write their
 * labels in Vietnamese, because that is the language of the project. The
 * page, however, can be read in either Vietnamese or English.
 *
 * The server therefore sends a stable, language-neutral key next to the
 * text ("short_window", "total_return", "ma_crossover"), and the page
 * turns that key into the reader's wording.
 *
 * WHY THE FALLBACK MATTERS
 * ------------------------
 * A missing translation must degrade to a READABLE sentence, not to an
 * empty label or a raw key. So:
 *
 *   - `t()` returns the key itself when there is no translation, and
 *     that is how we detect "the page does not know this one yet";
 *   - in that case the server's own text is used instead;
 *   - a third strategy, or a new metric added to the verdict, therefore
 *     shows up immediately in the server's wording rather than breaking.
 */

/** The strategy's one-sentence description, in the reader's language. */
export function strategySummary(
  strategyId: string,
  serverSummary: string,
  locale: Locale,
): string {
  const key = `backtest.strategy_${strategyId}_summary`;
  const translated = t(key, locale);
  if (translated === key) return serverSummary;
  return translated;
}

/** A strategy parameter's label, in the reader's language. */
export function parameterLabel(
  parameterKey: string,
  serverLabel: string,
  locale: Locale,
): string {
  const key = `backtest.param_${parameterKey}`;
  const translated = t(key, locale);
  if (translated === key) return serverLabel;
  return translated;
}

/** A strategy parameter's one-line help text, in the reader's language. */
export function parameterHelp(
  parameterKey: string,
  serverHelp: string,
  locale: Locale,
): string {
  const key = `backtest.param_${parameterKey}_help`;
  const translated = t(key, locale);
  if (translated === key) return serverHelp;
  return translated;
}

/** A verdict row's name, in the reader's language. */
export function metricLabel(
  metricKey: string | undefined,
  serverLabel: string,
  locale: Locale,
): string {
  if (!metricKey) return serverLabel;
  const key = `backtest.metric_${metricKey}`;
  const translated = t(key, locale);
  if (translated === key) return serverLabel;
  return translated;
}
