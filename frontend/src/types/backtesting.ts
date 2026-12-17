// Mô tả tham số chiến lược, giao dịch, đường vốn, đánh giá và kết quả từng cửa sổ.
/**
 * The backtest contract, as the backend serves it.
 *
 * WHY THE TYPES ARE EXPLICIT
 * --------------------------
 * The page used to read the result as a loose `Record<string, unknown>`
 * and pull the fields it wanted out of it. That is how a renamed field
 * becomes a silent `undefined` and a metric renders as "—". Every
 * number the page shows is typed here, so a backend change breaks the
 * build instead of the page.
 */

/**
 * ONE row of the paired comparison: the strategy, the buy-and-hold
 * baseline measured on the SAME bars, and the difference.
 *
 * The drawdown row carries the same shape as the others even though
 * its sign works the other way round: the drawdown is a negative
 * fraction, so a SMALLER loss is a LARGER number.
 */
// Một chỉ số so sánh chiến lược với phương án mua và nắm giữ.
export interface BacktestVerdictRow {
  label: string;
  /**
   * The stable, language-neutral identifier of the row (for example
   * "total_return"). The page maps it to the reader's language; `label`
   * is the server's Vietnamese fallback for clients that do not know it.
   */
  metric_key?: string;
  strategy: number;
  benchmark: number;
  difference: number;
  /** True when the strategy's number is the better one. */
  better: boolean;
  /** A plain-language reading, written by the server. */
  verdict: string;
}

// Kết luận và các chỉ số so sánh, gồm tỷ lệ thời gian nắm giữ.
export interface BacktestVerdict {
  /** The one sentence the reader came for. */
  headline: string;
  /**
   * The language-neutral name of the same claim, so the page can rebuild
   * the sentence in the reader's language. `headline` is the server's
   * Vietnamese fallback.
   */
  headline_key?: string;
  /** The numbers that go into the headline sentence. */
  headline_params?: Record<string, string>;
  rows: BacktestVerdictRow[];
  /**
   * The share of sessions the strategy actually held the stock.
   *
   * WHY IT MATTERS: a strategy that beats buy-and-hold by being flat
   * 80% of the time is making a claim about TIMING, not about entries.
   * The reader needs both numbers to read the result honestly.
   */
  exposure: number;
  trades: number;
  sessions: number;
  /** strategy total_return - benchmark total_return. */
  excess_return: number | null;
}

// Một giao dịch hoàn chỉnh; PnL đã trừ phí mua và bán.
export interface BacktestTrade {
  entry_signal?: string;
  exit_signal?: string | null;
  entry_reason?: string;
  exit_reason?: string;
  entry_time: string;
  exit_time: string;
  entry_price: number;
  exit_price: number;
  quantity: number;
  /** The NET result of the round trip, after both the entry and the exit fee. */
  pnl: number;
  return_pct: number;
  /** The total fees paid on this trade (entry + exit). The PnL is already net of them. */
  fees?: number | null;
}

// Giá trị tài khoản và giá cổ phiếu tại một thời điểm.
export interface EquityPoint {
  timestamp: string;
  equity: number;
  price: number;
}

/**
 * The buy-and-hold baseline measured on the SAME bars as the strategy,
 * with the same fees and the same next-bar execution. It is the null
 * hypothesis the strategy has to beat, so it is drawn on the same axis.
 */
// Kết quả mua và nắm giữ trên cùng dữ liệu và điều kiện giao dịch.
export interface BacktestBenchmark {
  name: string;
  total_return: number | null;
  sharpe_ratio: number | null;
  maximum_drawdown: number | null;
  final_capital: number | null;
  equity_curve: EquityPoint[];
  drawdown: { timestamp: string; drawdown: number }[];
}

// Kết quả kiểm thử, đường vốn, giao dịch và so sánh tùy chọn.
export interface BacktestResult {
  gross_return?: number;
  total_fees?: number;
  cost_impact?: number;
  parameters?: Record<string, number>;
  data_version?: string;
  symbol: string;
  strategy: string;
  initial_capital: number;
  final_capital: number;
  total_return: number;
  win_rate: number;
  sharpe_ratio: number;
  maximum_drawdown: number;
  number_of_trades: number;
  profit_factor: number | null;
  equity_curve: EquityPoint[];
  drawdown: { timestamp: string; drawdown: number }[];
  trades: BacktestTrade[];
  markers: { timestamp: string; price: number; side: string }[];
  benchmark?: BacktestBenchmark | null;
  /** strategy total_return - benchmark total_return, on the same bars. */
  excess_return_vs_benchmark?: number | null;
  beat_benchmark?: boolean | null;
  /** The paired comparison, computed on the server. */
  verdict?: BacktestVerdict | null;
  disclaimer: string;
}

/**
 * One window of a single-symbol walk-forward run.
 *
 * EACH WINDOW CARRIES ITS OWN BASELINE
 * ------------------------------------
 * The strategy and buy-and-hold are measured on the SAME bars of the
 * SAME window, so the difference between them is a paired comparison -
 * the market did not move differently for the two of them.
 */
// Kết quả huấn luyện và kiểm thử của một cửa sổ walk-forward.
export interface WalkForwardWindow {
  window_id: number;
  train_period: string;
  test_period: string;
  train_return: number | null;
  test_return: number | null;
  test_sharpe: number | null;
  test_max_drawdown: number | null;
  test_win_rate: number | null;
  test_num_trades: number;
  test_benchmark_return: number | null;
  test_benchmark_sharpe: number | null;
  /** test_return - test_benchmark_return, on the same window. */
  test_excess_return: number | null;
  /** Whether this window beat the baseline. */
  beat_benchmark: boolean | null;
  passed: boolean;
  error: string | null;
}

// Một dòng so sánh chỉ số chiến lược với đường cơ sở.
export interface WalkForwardVerdictRow {
  label: string;
  /** The stable, language-neutral identifier of the row. */
  metric_key?: string;
  strategy: number;
  benchmark: number;
  difference: number;
  better: boolean;
}

// Kết luận tổng hợp qua các cửa sổ, gồm độ ổn định và overfitting.
export interface WalkForwardVerdict {
  /** The one sentence the reader came for. */
  headline: string;
  /** The language-neutral name of the same claim. */
  headline_key?: string;
  /** The numbers that go into the headline sentence. */
  headline_params?: Record<string, string>;
  rows: WalkForwardVerdictRow[];
  windows_compared: number;
  windows_won: number;
  excess_return: number | null;
  /** The share of windows the strategy won, 0-1. */
  excess_consistency: number | null;
  /**
   * The annualised train return divided by the annualised test return.
   *
   * Near 1 means the strategy generalises. A large value means it only
   * worked on the period it was fitted to.
   */
  overfitting_ratio: number | null;
}

// Kết quả walk-forward gồm thống kê tổng hợp và từng cửa sổ.
export interface WalkForwardResult {
  symbol: string;
  strategy: string;
  summary: {
    total_windows: number;
    passed_windows: number;
    failed_windows: number;
    avg_train_return: number | null;
    train_return_std: number | null;
    avg_test_return: number | null;
    test_return_std: number | null;
    avg_test_sharpe: number | null;
    avg_test_max_drawdown: number | null;
    avg_test_win_rate: number | null;
    total_test_trades: number;
    return_consistency: number | null;
    overfitting_ratio: number | null;
    avg_benchmark_return: number | null;
    avg_benchmark_sharpe: number | null;
    avg_benchmark_max_drawdown: number | null;
    /** The mean over windows of (strategy return - benchmark return). */
    avg_excess_return: number | null;
    excess_return_consistency: number | null;
    windows_compared: number;
  };
  verdict?: WalkForwardVerdict | null;
  windows: WalkForwardWindow[];
  disclaimer: string;
}

/**
 * One parameter of one strategy, as the catalog describes it.
 *
 * WHY THE FORM READS THE CATALOG
 * ------------------------------
 * The bounds and the cross-field rule used to be written twice - once
 * in the backend schema and once in the form - and the two drifted
 * apart, which is how the reader ended up with a bare HTTP 422. The
 * catalog is served by `/backtests/limits`, so the form can refuse a
 * value BEFORE the request is sent, using the same rule the server
 * would apply.
 */
// Mô tả giới hạn, bước và giá trị mặc định của một tham số chiến lược.
export interface StrategyParameterSpec {
  key: string;
  label: string;
  min: number;
  max: number;
  default: number;
  integer: boolean;
  step: number;
  help: string;
}

// Danh mục tham số và quy tắc kết hợp của một chiến lược.
export interface StrategySpec {
  id: string;
  label: string;
  summary: string;
  /** The cross-field rule, stated for the reader. */
  rule: string | null;
  parameters: StrategyParameterSpec[];
}

// Các chiến lược và giới hạn đầu vào do máy chủ cung cấp.
export interface BacktestLimits {
  strategies: StrategySpec[];
  initial_capital: { min: number; max: number };
  transaction_fee: { min: number; max: number };
  slippage: { min: number; max: number };
}

/**
 * One symbol's row in the multi-symbol walk-forward report.
 */
// Các chỉ số walk-forward và so sánh mua nắm giữ của một mã.
export interface MultiSymbolRow {
  symbol: string;
  exchange: string;
  total_windows: number | null;
  passed_windows: number | null;
  avg_train_return: number | null;
  avg_test_return: number | null;
  avg_test_sharpe: number | null;
  avg_test_max_drawdown: number | null;
  total_test_trades: number | null;
  return_consistency: number | null;
  overfitting_ratio: number | null;
  buy_hold_return: number | null;
  buy_hold_sharpe: number | null;
  buy_hold_max_drawdown: number | null;
  buy_hold_windows: number | null;
  paired_excess_return: number | null;
  paired_excess_median: number | null;
  beat_buy_hold: boolean | null;
}

// Báo cáo nhiều mã; các phần tùy chọn có thể vắng mặt khi chưa có dữ liệu.
export interface MultiSymbolReport {
  /** False when the report has not been produced yet. */
  available?: boolean;
  /** Why the report is missing, when it is. */
  reason?: string;
  /**
   * When the report was produced.
   *
   * WHY IT MATTERS: the report is produced by the nightly `walk-forward`
   * cron job, so its age tells the reader whether the numbers in front
   * of them are from last night or from weeks ago. The page shows it.
   */
  generated_at?: string;
  /** Where the report was read from: "lakehouse" or "local_file". */
  source?: string;
  /** The strategies the endpoint can serve. */
  available_strategies?: string[];
  config?: {
    strategy: string;
    train_period_days: number;
    test_period_days: number;
    step_days: number;
    initial_capital: number;
    transaction_fee: number;
    slippage: number;
    symbols_tested: number;
    universe_size: number;
    sampling: string;
    per_exchange?: number | null;
    limit?: number | null;
    sampling_rule?: string;
    grouping_note?: string;
  };
  strategy_distribution?: {
    symbols_with_usable_windows: number;
    median_avg_test_return: number | null;
    mean_avg_test_return: number | null;
    median_avg_test_sharpe: number | null;
    mean_avg_test_sharpe: number | null;
    median_avg_test_max_drawdown: number | null;
    pct_symbols_profitable: number | null;
    median_return_consistency: number | null;
  };
  buy_and_hold_distribution?: {
    symbols_with_usable_windows: number;
    median_avg_return: number | null;
    mean_avg_return: number | null;
    median_sharpe: number | null;
    mean_sharpe: number | null;
    median_max_drawdown: number | null;
    pct_symbols_profitable: number | null;
  };
  head_to_head?: {
    paired_windows: number;
    pct_windows_beating_buy_hold: number | null;
    mean_paired_excess_return: number | null;
    median_paired_excess_return: number | null;
    symbols_compared: number;
    pct_symbols_beating_buy_hold: number | null;
    median_symbol_excess_return: number | null;
  };
  by_exchange?: Record<
    string,
    {
      symbols: number;
      strategy_median_return: number | null;
      strategy_median_sharpe: number | null;
      strategy_pct_profitable: number | null;
      buy_hold_median_return: number | null;
      buy_hold_median_sharpe: number | null;
      buy_hold_pct_profitable: number | null;
      median_paired_excess_return: number | null;
      pct_symbols_beating_buy_hold: number | null;
    }
  >;
  per_symbol?: MultiSymbolRow[];
  errors?: { symbol: string; error: string }[];
  elapsed_seconds?: number;
  note?: string;
  note_key?: string;
}
