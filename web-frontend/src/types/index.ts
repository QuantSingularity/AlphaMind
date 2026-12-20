// Core types for AlphaMind application

export interface RunSummary {
  id: string;
  startDate: string;
  endDate: string;
  completedAt?: string | null;
  initialCapital: number;
  totalReturn: number;
  sharpeRatio: number | null;
  maxDrawdown: number;
  totalTrades: number | null;
  seed?: number | null;
  episodes?: number | null;
  maxSteps?: number | null;
  validationReturn?: number | null;
  testStart?: string | null;
  testEnd?: string | null;
  symbol?: string | null;
  priceSource?: string | null;
  status?: string;
}

export interface Strategy {
  private?: boolean;
  latestRun?: RunSummary | null;
  id: string;
  name: string;
  description: string;
  /** Strategy types the backend runs (see FEED_STRATEGIES). */
  type: "momentum" | "trend" | "mean_reversion" | "ml_alpha" | "rl_agent";
  status: "active" | "paused" | "inactive" | "backtesting";
  performance: StrategyPerformance;
  parameters: StrategyParameters;
  createdAt: string;
  updatedAt: string;
}

/** Figures from the strategy's latest completed backtest; null until one runs. */
export interface StrategyPerformance {
  sharpeRatio: number | null;
  maxDrawdown: number | null;
  profitFactor: number | null;
  winRate: number | null;
  totalReturn: number | null;
  volatility: number | null;
  alpha: number | null;
  beta: number | null;
}

export interface StrategyParameters {
  [key: string]: string | number | boolean;
}

/** Which provider produced a quote or bar. */
export type MarketDataSource = "yahoo_finance" | "polygon" | "synthetic";
/** How fresh the data is. Yahoo Finance data is delayed, never real-time. */
export type MarketDataType = "delayed" | "end_of_day" | "synthetic";

export interface MarketData {
  ticker: string;
  /** When the backend produced the quote (UTC). */
  timestamp: string;
  /** Trading session the prices belong to (YYYY-MM-DD). */
  asOf?: string | null;
  /** Free providers have no order book, so bid/ask are usually null. */
  bid: number | null;
  ask: number | null;
  last: number;
  volume: number;
  high: number;
  low: number;
  open: number;
  close: number;
  previousClose?: number | null;
  change?: number | null;
  changePercent?: number | null;
  source?: MarketDataSource;
  dataType?: MarketDataType;
}

export interface OHLCV {
  timestamp: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  source?: MarketDataSource;
  dataType?: MarketDataType;
}

export interface MarketDataStatus {
  mode: "auto" | "yahoo" | "synthetic";
  primarySource: MarketDataSource;
  primaryDataType: MarketDataType;
  yahooInstalled: boolean;
  yahooAvailable: boolean;
  polygonConfigured: boolean;
  fallback?: string | null;
  cooldownUntil?: string | null;
  lastSuccess?: string | null;
  lastError?: string | null;
}

export interface Position {
  id: string;
  ticker: string;
  quantity: number;
  entryPrice: number;
  currentPrice: number;
  unrealizedPnL: number;
  realizedPnL: number;
  timestamp: string;
}

export interface Order {
  id: string;
  ticker: string;
  side: "BUY" | "SELL";
  quantity: number;
  orderType: "MARKET" | "LIMIT" | "STOP";
  price?: number;
  filledPrice?: number;
  status: "pending" | "filled" | "cancelled" | "rejected";
  timestamp: string;
  filledAt?: string;
}

export interface Portfolio {
  id: string;
  name: string;
  totalValue: number;
  cash: number;
  positions: Position[];
  /** null when a holding has no previous close: shown as N/A. */
  dailyPnL: number | null;
  totalPnL: number;
  allocation: AssetAllocation[];
  initialCapital?: number;
  /** e.g. "yahoo_finance (delayed)", "synthetic (synthetic)" or "stored". */
  priceSource?: string;
  pricesAsOf?: string | null;
}

export interface AssetAllocation {
  ticker: string;
  value: number;
  percentage: number;
}

/** Measured from a year of daily closes; null when not measurable. */
export interface RiskMetrics {
  var: number | null; // historical 1-day 95% VaR, % of portfolio value
  cvar: number | null; // average loss beyond VaR, % of portfolio value
  sharpeRatio: number | null;
  sortinoRatio: number | null;
  maxDrawdown: number | null; // positive fraction
  beta: number | null; // vs SPY
  correlation: number | null;
  volatility: number | null;
}

export interface BacktestResult extends RunSummary {
  id: string;
  strategyId: string;
  startDate: string;
  endDate: string;
  initialCapital: number;
  finalCapital: number;
  totalReturn: number;
  annualisedReturn: number;
  sharpeRatio: number;
  sortinoRatio: number;
  calmarRatio: number;
  maxDrawdown: number;
  maxDrawdownDuration?: number;
  winRate: number;
  profitFactor: number;
  totalTrades: number;
  avgWin: number;
  avgLoss: number;
  bestMonth: number;
  worstMonth: number;
  // Optional series the UI renders when the backend supplies them.
  equityCurve?: BacktestEquityPoint[];
}

export interface BacktestEquityPoint {
  date: string;
  equity: number;
  benchmark: number;
  drawdown: number;
}

export interface Trade {
  id: string;
  ticker: string;
  side: "BUY" | "SELL";
  quantity: number;
  price: number;
  timestamp: string;
  pnl: number;
}

export interface EquityPoint {
  timestamp: string;
  value: number;
}

export interface AlternativeDataSource {
  id: string;
  name: string;
  type: "satellite" | "sentiment" | "sec" | "social";
  /** "not_connected" until a provider account and key are configured. */
  status: "active" | "inactive" | "not_connected";
  lastUpdate: string | null;
  dataPoints: number | null;
  description?: string;
  latency?: string | null;
  /** Repository file with the research module. */
  module?: string;
  /** What connecting a live provider needs. */
  requires?: string;
}

export interface ApiResponse<T> {
  data: T;
  status: number;
  message?: string;
}

export interface ApiError {
  message: string;
  code: string;
  details?: unknown;
  /** FastAPI error body field. */
  detail?: unknown;
}

export interface User {
  id: string;
  email: string;
  name: string;
  role: "admin" | "trader" | "analyst";
  preferences?: UserPreferences;
}

export interface AuthResponse {
  token: string;
  user: User;
}

export interface LoginCredentials {
  email: string;
  password: string;
}

export interface RegisterPayload {
  name: string;
  email: string;
  password: string;
}

export interface UserPreferences {
  theme: "light" | "dark";
  notifications: boolean;
  defaultStrategy?: string;
}

export interface ChartData {
  labels: string[];
  datasets: ChartDataset[];
}

export interface ChartDataset {
  label: string;
  data: number[];
  borderColor?: string;
  backgroundColor?: string;
}

export interface ResearchPaper {
  id: string;
  title: string;
  authors: string[];
  abstract: string;
  category: string;
  year: number;
  url?: string;
  /** Repository file that implements or uses the paper. */
  usedIn?: string;
}
