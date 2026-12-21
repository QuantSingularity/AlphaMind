# Backtests

This document explains how backtests work in AlphaMind and how to read the output. Backtests run on the market data feed's daily closes: delayed Yahoo Finance prices, or labelled synthetic data when the feed is unavailable (always in tests). The measured, reproducible results on stored real prices are in the README's strategy table; a single backtest window is not evidence of future returns.

## Running a backtest

Via the API (with a token from `/api/auth/login`, or `/api/auth/demo` in development):

```bash
curl -s -X POST http://localhost:8000/api/v1/backtest/ \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{
    "strategyId": "<id from /api/v1/strategies/>",
    "startDate": "2023-01-01",
    "endDate": "2024-01-01",
    "initialCapital": 100000
  }'
```

Via the UI: open Backtest, pick a strategy, set the date range and initial capital, and run.

This runs synchronously: for `momentum`/`mean_reversion` strategies it typically returns in well under a second; for `rl_agent`/`ml_alpha` strategies (see below) it trains a small model first, which usually takes a few seconds. For a fire-and-forget alternative that returns immediately with `status: "pending"` and lets you poll for the result instead, use `POST /api/v1/strategies/backtest` (see [API.md](API.md)).

## What actually runs, by strategy type

A strategy's `type` (`momentum` | `mean_reversion` | `ml_alpha` | `rl_agent`) decides what `app/services/backtest_runner.py` does:

| Type             | What runs                                                                                                                                                                                                                                                                                                            |
| :--------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `rl_agent`       | Trains a DDPG agent on random windows of the first 80% of real daily closes of the strategy's `tickers` (default the first `n_assets` of AAPL, MSFT, GOOGL, AMZN, NVDA, META, JPM, V) and evaluates it once, without exploration noise, on the last 20%. No macro inputs (zeros); PPO is not offered on real prices. |
| `ml_alpha`       | Trains `ai_models.forecasting.AdvancedTimeSeriesForecaster` on 80% of the strategy `symbol`'s real daily returns and trades its predicted-return signal over the held-out 20%, via `backend/market_data/backtesting.py`'s `BacktestEngine`.                                                                          |
| `momentum`       | An N-day momentum rule (buy/sell when the trailing return crosses a threshold), via the same `BacktestEngine`.                                                                                                                                                                                                       |
| `mean_reversion` | A rolling z-score rule (buy/sell when price deviates from its rolling mean), via the same `BacktestEngine`.                                                                                                                                                                                                          |

All four run on the market data feed through `app/services/backtest_prices.py`, shared by `POST /api/v1/backtest/` and `POST /api/v1/strategies/backtest`. Responses name the `symbol` (or tickers) and the `priceSource`. A date range needs at least 30 trading days (more for `rl_agent`, which needs room for its 80/20 split).

## Backtests on real prices

`run_rule_based_on_prices()` in `app/services/backtest_runner.py` runs the `momentum` and `mean_reversion` rules on a price series you supply, with the same engine, costs and metrics as the API. `scripts/generate_readme_charts.py` uses it on real SPY history from Yahoo Finance (2021-01-04 to 2025-12-31); the results are in the README's [Strategy Comparison](../README.md#strategy-comparison), with the data and provenance in [assets/charts/data/](assets/charts/data/). Those are historical simulations with untuned default parameters, not a trading record. Unlike the API's `totalTrades`, that table counts completed round-trip trades.

## Reading the result

The response is a flat object:

| Field                    | Meaning                                                                                                                                    |
| :----------------------- | :----------------------------------------------------------------------------------------------------------------------------------------- |
| `id`                     | Backtest run ID.                                                                                                                           |
| `strategyId`             | The strategy that was run.                                                                                                                 |
| `startDate`/`endDate`    | The requested date range.                                                                                                                  |
| `initialCapital`         | Starting capital.                                                                                                                          |
| `finalCapital`           | Ending capital.                                                                                                                            |
| `totalReturn`            | Total return over the period.                                                                                                              |
| `annualisedReturn`       | Return scaled to a yearly rate.                                                                                                            |
| `sharpeRatio`            | Excess return per unit of total volatility.                                                                                                |
| `sortinoRatio`           | Excess return per unit of downside volatility.                                                                                             |
| `calmarRatio`            | Annualised return divided by max drawdown.                                                                                                 |
| `maxDrawdown`            | Largest peak-to-trough decline (fraction).                                                                                                 |
| `maxDrawdownDuration`    | Longest run of consecutive days spent below a prior equity peak.                                                                           |
| `winRate`                | Share of winning periods (fraction).                                                                                                       |
| `profitFactor`           | Gross profit divided by gross loss.                                                                                                        |
| `totalTrades`            | Number of days a position changed.                                                                                                         |
| `avgWin`/`avgLoss`       | Average daily return on winning/losing days.                                                                                               |
| `bestMonth`/`worstMonth` | Best/worst calendar-month return.                                                                                                          |
| `equityCurve`            | `[{date, equity, benchmark, drawdown}]` - `benchmark` is an equal-weight buy-and-hold of the same simulated instrument(s), for comparison. |

## Interpreting metrics responsibly

- A backtest is a hypothesis about the past, not a promise about the future.
- Prices are delayed daily closes, adjusted for splits and dividends; there is no intraday simulation.
- `rl_agent`/`ml_alpha` backtests train a genuinely new model on every run (unless you fix the `seed` parameter), so results will vary run to run - the point is to exercise the real training/evaluation pipeline, not to produce a tuned, production-grade model in a few seconds.
- With `MARKET_DATA_SOURCE=synthetic` (as in tests) the same code runs on seeded synthetic prices, labelled as such.

## Where the logic lives

- `app/api/v1/routers/backtest.py` - the live `POST /api/v1/backtest/` endpoint the web/mobile frontends call.
- `app/api/v1/routers/strategies.py` + `app/services/strategy_service.py` - the async "submit and poll" alternative.
- `app/services/backtest_runner.py` - dispatches by strategy type and computes every metric above from a shared equity-curve trajectory.
- `app/services/backtest_prices.py` - fetches the feed's daily closes and runs each strategy type on them; `app/services/synthetic_market_data.py` is the labelled fallback generator.
- `backend/market_data/backtesting.py` - the underlying order/portfolio simulator (`BacktestEngine`) that `momentum`/`mean_reversion`/`ml_alpha` strategies run through.
- `code/ai_models/agents`, `code/ai_models/environments`, `code/ai_models/forecasting` - the actual model code `rl_agent`/`ml_alpha` strategies train and evaluate.

## DDPG sensitivity check, 20 December 2026

Run `python scripts/evaluate_ddpg.py --verify-repeat` from the repository root with the backend dependencies installed. This check uses stored Yahoo Finance adjusted closes for AAPL, MSFT, GOOGL, AMZN and NVDA. The snapshot contains no volume, so that feature is zero. Feed-based app runs can differ.

Training used the first 70% of dates, validation the next 10% and testing the final 20% (31 December 2024 through 31 December 2025). Each CPU run used 25 episodes of 60 steps and $100,000 of simulated starting capital. Repeating seed 7 produced identical statistics and daily curves in this environment.

| Seed | Validation return | Test return | Test Sharpe | Maximum drawdown |
| ---: | ----------------: | ----------: | ----------: | ---------------: |
|    7 |           −10.32% |     −11.61% |       −0.51 |           28.99% |
|   42 |            +1.33% |     +20.06% |        0.83 |           25.61% |
|   99 |            −2.15% |      −0.45% |        0.07 |           15.85% |

The mean test return was **+2.67%** with a sample standard deviation of **16.07 percentage points**. On the same dates, gross buy-and-hold returned +17.72% for SPY and +26.95% for the equal-weight stock basket. The model includes a turnover penalty of 0.1% per unit of absolute weight change. The two references exclude costs. DDPG rebalances weights continuously, so completed round trips are unavailable.

The results are sensitive to initialization. All three seeds use the same test period. They do not establish persistent outperformance across market conditions.
