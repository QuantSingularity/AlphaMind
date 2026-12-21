# AlphaMind

[![CI/CD Status](https://img.shields.io/github/actions/workflow/status/quantsingularity/AlphaMind/cicd.yml?branch=main&label=CI%2FCD&logo=github)](https://github.com/quantsingularity/AlphaMind/actions/workflows/cicd.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Node 20+](https://img.shields.io/badge/Node-20%2B-339933?logo=nodedotjs&logoColor=white)

AlphaMind is a full-stack quantitative trading platform: a FastAPI backend serving portfolio, strategy, risk, backtest, market-data, trading, research, and alternative-data APIs, a React web dashboard, and a React Native (Expo) mobile app that share one "Quant Terminal" design language. Alongside the application sits a research library of machine-learning and quantitative modules: forecasting transformers, reinforcement-learning agents, generative models, Bayesian risk, and execution analytics.

<div align="center">
  <img src="docs/images/homepage.webp" alt="AlphaMind home page" width="100%">
</div>

## Table of Contents

- [Overview](#overview)
- [Project Status](#project-status)
- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [Feature Status](#feature-status)
- [Technology Stack](#technology-stack)
- [Market Data Providers](#market-data-providers)
- [Strategy Comparison](#strategy-comparison)
- [Charts](#charts)
- [Installation and Setup](#installation-and-setup)
- [Running the Stack](#running-the-stack)
- [API Surface](#api-surface)
- [Testing](#testing)
- [CI/CD Pipeline](#cicd-pipeline)
- [Documentation](#documentation)
- [Roadmap](#roadmap)
- [Development Log](#development-log)
- [Contributing](#contributing)
- [License](#license)

## Overview

| Topic            | Summary                                                                                                                                                           |
| :--------------- | :---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Application tier | FastAPI backend plus a web and a mobile client. Fully wired and covered by tests.                                                                                 |
| Research tier    | Library of ML and quant modules in `code/ai_models` and `code/backend`. Usable on their own, and drawn on by the backend for `rl_agent` and `ml_alpha` backtests. |
| Data             | Deterministic seeded and synthetic data by default, so the platform runs with no external accounts. Yahoo Finance is used automatically when reachable.           |
| Trading          | Simulated in-process. There is no live broker connection.                                                                                                         |

## Project Status

AlphaMind is a working prototype, not a production trading system. Trading is simulated and no broker is connected.

- **Works end to end:** sign-in with accounts stored in the database (every data endpoint needs a token), one paper portfolio per user with stored cash and positions valued at the latest feed price, paper trading where fills move cash and positions, the API, the web dashboard and the mobile app. Quotes and price history come from Yahoo Finance (free, delayed), with every response naming its source. Rule-based backtests run through a real order and portfolio simulator.
- **Not yet real:** alternative-data feeds (satellite, filings, sentiment) have no live provider connected.
- **Measured on real data:** the [strategy comparison](#strategy-comparison) and [charts](#charts) below come from Yahoo Finance history and the app's own backtest code, and can be regenerated with one command.

The [feature maturity matrix](#feature-maturity-matrix) gives the detail and the [roadmap](#roadmap) the order of fixes.

## Architecture

```mermaid
flowchart TD
    web["web-frontend (React, TypeScript)"] -->|"HTTP/JSON"| api
    mobile["mobile-frontend (React Native, Expo)"] -->|"HTTP/JSON"| api
    api["FastAPI routers: /api/v1/* and /api/auth"] --> services["Services: portfolio, strategy, risk, market data, trading, backtest_runner"]
    services --> db[("SQLAlchemy and Alembic: SQLite, MySQL, PostgreSQL")]
    services --> feed["Market data: Yahoo Finance, Polygon, synthetic fallback"]
    services -->|"rl_agent and ml_alpha backtests"| ai["ai_models: agents, environments, forecasting"]
```

AlphaMind is organized in tiers rather than a sprawl of microservices. The frontends own presentation and the backend owns the data contracts. A contract test suite pins every response field the clients read, so the tiers cannot drift apart silently. See [docs/architecture.md](docs/architecture.md) for detail.

## Project Structure

| Path              | Purpose                                                                                                           |
| :---------------- | :---------------------------------------------------------------------------------------------------------------- |
| `code/backend`    | FastAPI service: routers and services, database layer, auth, market data, research modules, migrations, and tests |
| `code/ai_models`  | Research ML library: agents, environments, forecasting, generative models, research studies, examples, and tests  |
| `web-frontend`    | React, TypeScript, and Vite dashboard                                                                             |
| `mobile-frontend` | React Native (Expo) app                                                                                           |
| `infrastructure`  | Docker, Kubernetes, Terraform, and Ansible configuration                                                          |
| `scripts`         | Build, test, deploy, and development helper scripts                                                               |
| `docs`            | Project documentation                                                                                             |
| `.github`         | CI/CD workflow and its documentation                                                                              |

## Feature Status

### Feature maturity matrix

Status: **Working** (does what it says), **Partial** (works with gaps), **Demo data** (runs, but its numbers are seeded or hard-coded), **Broken** (results are wrong).

| Feature                             | Current implementation                                                                                                                                                                                                                                                                                                                                 | Evidence / source file                                                                                                                                 | Status    | Remaining work                                                                                    |
| :---------------------------------- | :----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | :----------------------------------------------------------------------------------------------------------------------------------------------------- | :-------- | :------------------------------------------------------------------------------------------------ |
| Market data                         | Delayed Yahoo Finance quotes and history, optional Polygon previous-day quotes, labelled synthetic fallback, caching and provider cool-downs                                                                                                                                                                                                           | `code/backend/app/services/market_data_service.py`, `code/backend/tests/test_market_data_service.py`                                                   | Working   | Portfolio, risk and API backtests do not use it yet                                               |
| Authentication                      | bcrypt and JWT; every data endpoint requires a Bearer token, only `/health` and `/api/auth` are open; a development-only demo session                                                                                                                                                                                                                  | `code/backend/infrastructure/auth/authentication.py`, `code/backend/app/api/dependencies/__init__.py`, `code/backend/tests/test_auth.py`               | Working   | Token revocation on logout; rate limiting on login                                                |
| User accounts                       | Stored in the `users` table (Alembic migration 003), passwords hashed with bcrypt                                                                                                                                                                                                                                                                      | `code/backend/db/models/user.py`, `code/backend/db/repositories/user_repository.py`                                                                    | Working   | Roles and password reset                                                                          |
| Portfolio                           | One paper portfolio per user (`portfolios` table, migration 004) with stored cash; new accounts start with $100,000 of paper cash; the demo user gets the seeded demo portfolio. Positions are revalued at the latest feed price (labelled with source and date); daily P&L uses the previous close and is N/A when one is missing                     | `code/backend/app/services/portfolio_service.py`, `code/backend/db/repositories/portfolio_repository.py`, `code/backend/tests/test_user_portfolios.py` | Working   | Equity curve shows current holdings, not past trades                                              |
| Trading                             | Paper trading only, no broker. MARKET orders fill at the latest feed price plus 0.05% slippage; LIMIT and STOP orders fill when the price crosses them (checked whenever the portfolio or orders are read). Fills move cash and positions at average cost; no short selling; orders that cannot be paid for are refused (400) or, if pending, rejected | `code/backend/app/services/trading_service.py`, `code/backend/tests/test_trading_service.py`                                                           | Working   | Pending orders only fill when someone reads the portfolio; no background matcher; no fees         |
| Backtests: momentum, mean reversion | Real rules through the `BacktestEngine` order simulator, on the market data feed's daily closes (delayed Yahoo Finance; labelled synthetic if the feed falls back)                                                                                                                                                                                     | `code/backend/app/services/backtest_runner.py`, `backtest_prices.py`                                                                                   | Working   | Daily bars only                                                                                   |
| Backtest: `rl_agent`                | DDPG portfolio agent on real daily closes of its `tickers` (default AAPL, MSFT, GOOGL, AMZN, NVDA): trains on the first 70%, validates on the next 10% and tests on the final 20%                                                                                                                                                                      | `run_rl_agent_on_prices` in `backtest_runner.py`                                                                                                       | Working   | DDPG only on real prices; no macro inputs (zeros); results depend on seed and feed                |
| Backtest: `ml_alpha`                | Trains a Transformer forecaster on 80% of real daily returns and trades its next-day forecast over the held-out 20%; one forecast per trading day                                                                                                                                                                                                      | `run_ml_alpha_on_prices` in `backtest_runner.py`                                                                                                       | Working   | Results vary between runs; may trade rarely                                                       |
| Strategy cards                      | No seeded figures: a strategy's Sharpe, return, drawdown and win rate are empty (N/A) until one of its backtests completes, then show that backtest's result; no invented equity curve                                                                                                                                                                 | `code/backend/app/services/strategy_service.py`, migration `006_unseed_strategy_figures.py`                                                            | Working   | API backtests still use synthetic prices                                                          |
| Risk metrics                        | Measured from a year of daily closes of the current holdings: historical 1-day 95% VaR and CVaR, Sharpe, Sortino, max drawdown, volatility, beta vs SPY and correlation, with the shared formulas in `app/services/metrics.py`; N/A when not measurable                                                                                                | `code/backend/app/services/risk_service.py`, `code/backend/app/services/metrics.py`, `code/backend/tests/test_metrics.py`                              | Working   | Stress scenarios apply index falls one for one; liquidity and counterparty radar scores are fixed |
| Research papers, alternative data   | Static lists                                                                                                                                                                                                                                                                                                                                           | `code/backend/app/api/v1/routers/research.py`, `code/backend/app/api/v1/routers/alternative_data.py`                                                   | Demo data | Real sources, or label them as examples                                                           |
| Web dashboard                       | 15 pages on a typed API client; shows the market-data source, N/A for unmeasured figures, and real-price research charts (equity, drawdown, yearly returns, stock table, correlations, trades)                                                                                                                                                         | `web-frontend/src`, `src/components/ResearchResults.tsx`                                                                                               | Working   | Research charts come from a stored dataset, refreshed with the chart script                       |
| Mobile app                          | Expo app covering the same areas except strategies                                                                                                                                                                                                                                                                                                     | `mobile-frontend`                                                                                                                                      | Working   | Strategies screen                                                                                 |
| Research library                    | Risk, execution and analytics modules, mostly not called by the API; several market-data connectors are stubs                                                                                                                                                                                                                                          | `code/backend/risk`, `code/backend/execution`, `code/backend/analytics`, `code/backend/market_data/connectors`                                         | Partial   | Wire in what is used, remove or label the rest                                                    |
| README charts and strategy table    | Built from stored Yahoo Finance data with the app's backtest code; reproducible and checked by tests                                                                                                                                                                                                                                                   | `scripts/generate_readme_charts.py`, `code/backend/tests/test_readme_charts.py`                                                                        | Working   | Add `rl_agent` and `ml_alpha` once they can run on real prices                                    |

### Application tier

| Component                | Details                                                                                                                                                                                                                                                                           |
| :----------------------- | :-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **API**                  | FastAPI endpoints under `/api/v1` for portfolio, strategies, risk, backtest, market data, trading, research, and alternative data, plus authentication under `/api/auth` and health checks.                                                                                       |
| **Auth**                 | bcrypt password hashing and HS256 JSON Web Tokens with expiry. The signing key comes from `SECRET_KEY`, and in production or staging the app refuses to start if it is unset, the placeholder, or under 32 characters.                                                            |
| **Market data**          | A connector waterfall (Yahoo Finance, free and delayed, then an optional Polygon connector) backed by a deterministic synthetic fallback, so quotes and history are always available. Every quote and bar names its `source` and `dataType`, and the web and mobile apps show it. |
| **Data layer**           | SQLAlchemy over SQLite in development (`alphamind.db`), with async MySQL and PostgreSQL drivers for other environments and Alembic managing migrations.                                                                                                                           |
| **Web dashboard**        | React app covering Home, Dashboard, Strategies, Portfolio, Backtest, Risk, Market Data, Trading, Research, Alternative Data, Documentation, About, Settings, and sign in and sign up screens.                                                                                     |
| **Mobile app**           | React Native (Expo) app covering the same functional areas through bottom-tab and stacked navigation, Redux Toolkit state, and a light and dark theme. Alternative data appears inside the Research screen.                                                                       |
| **Graceful degradation** | If the backend is unreachable, both clients fall back to a local demo session for account creation and sign in, and data screens show empty or placeholder states instead of failing.                                                                                             |

### Research tier

`POST /api/v1/backtest/` trains and evaluates real models for `rl_agent` and `ml_alpha` strategies through `code/backend/app/services/backtest_runner.py`. See [docs/BACKTEST_RESULTS.md](docs/BACKTEST_RESULTS.md). The other modules can be imported and run on their own.

| Component                  | Details                                                                                      | Live API                    |
| :------------------------- | :------------------------------------------------------------------------------------------- | :-------------------------- |
| **Forecasting**            | Transformer, attention, and multi-horizon model implementations (PyTorch and TensorFlow).    | Wired: `ml_alpha` backtests |
| **Reinforcement learning** | DDPG and PPO agents with replay buffers, plus custom trading and portfolio Gym environments. | Wired: `rl_agent` backtests |
| **Generative models**      | GAN components for synthetic series, and a regime model.                                     | Library                     |
| **Risk**                   | Bayesian Value at Risk (PyMC), stress testing, counterparty, and aggregation modules.        | Library                     |
| **Execution**              | Liquidity forecasting, market impact, order management, and routing modules.                 | Library                     |

## Technology Stack

| Area            | Technology                                                                                           |
| :-------------- | :--------------------------------------------------------------------------------------------------- |
| Backend API     | Python 3.10+, FastAPI, Uvicorn, Pydantic v2                                                          |
| Auth            | bcrypt, PyJWT and python-jose, passlib                                                               |
| Data layer      | SQLAlchemy 2, Alembic, SQLite (dev), MySQL and PostgreSQL (async drivers), Redis                     |
| ML and quant    | PyTorch, TensorFlow, scikit-learn, Gymnasium, Stable-Baselines3, PyMC, QuantLib, NumPy, pandas, Dask |
| Market data     | yfinance (Yahoo Finance), optional Polygon connector                                                 |
| Web frontend    | React 19, TypeScript, Vite 7, Tailwind CSS, React Router, TanStack Query, axios, Recharts            |
| Mobile frontend | React Native, Expo, React Navigation, Redux Toolkit, React Native Paper, axios                       |
| Infrastructure  | Docker, Docker Compose, Kubernetes, Terraform, Ansible                                               |
| CI/CD           | GitHub Actions                                                                                       |
| Testing         | pytest (backend and AI models), Vitest (web), Jest (mobile)                                          |

### Where each technology is used

| Technology                                            | Purpose                                             | Where it is used                                                                              |
| :---------------------------------------------------- | :-------------------------------------------------- | :-------------------------------------------------------------------------------------------- |
| FastAPI, Uvicorn                                      | HTTP API and server                                 | `code/backend/app/main.py`, `code/backend/app/api/v1/routers`                                 |
| Pydantic v2                                           | Request and response models                         | `code/backend/app/api/v1/routers`                                                             |
| SQLAlchemy 2 (async), aiosqlite                       | Database access                                     | `code/backend/db`                                                                             |
| Alembic                                               | Database migrations                                 | `code/backend/alembic`                                                                        |
| bcrypt, PyJWT                                         | Password hashing and tokens                         | `code/backend/infrastructure/auth/authentication.py`                                          |
| yfinance                                              | Delayed quotes and price history, README chart data | `code/backend/app/services/market_data_service.py`, `scripts/generate_readme_charts.py`       |
| httpx                                                 | Polygon previous-day quotes                         | `code/backend/app/services/market_data_service.py`                                            |
| pandas, NumPy                                         | Price data, backtests and metrics                   | `code/backend/app/services/backtest_runner.py`, `code/backend/market_data/backtesting.py`     |
| PyTorch                                               | DDPG agent                                          | `code/ai_models/agents`                                                                       |
| Gymnasium, Stable-Baselines3                          | Trading environments, PPO agent                     | `code/ai_models/environments`, `code/ai_models/agents`                                        |
| TensorFlow, Keras                                     | Transformer forecaster                              | `code/ai_models/forecasting`                                                                  |
| PyMC, QuantLib                                        | Bayesian risk and pricing research modules          | `code/backend/risk` and other research modules                                                |
| matplotlib                                            | README charts                                       | `scripts/generate_readme_charts.py`                                                           |
| React 19, TypeScript, Vite                            | Web dashboard                                       | `web-frontend/src`                                                                            |
| TanStack Query, axios                                 | Data fetching and caching                           | `web-frontend/src/hooks`, `web-frontend/src/services/api.ts`                                  |
| Tailwind CSS                                          | Styling                                             | `web-frontend/src/index.css`                                                                  |
| Recharts                                              | Web charts                                          | `web-frontend/src/pages`                                                                      |
| React Native, Expo, Redux Toolkit, React Native Paper | Mobile app                                          | `mobile-frontend`                                                                             |
| pytest, Vitest, Jest                                  | Backend and AI, web, and mobile tests               | `code/backend/tests`, `code/ai_models/tests`, `web-frontend/src`, `mobile-frontend/__tests__` |
| Docker, Docker Compose                                | Backend container                                   | `code/backend/Dockerfile`, `code/backend/docker-compose.yml`                                  |
| GitHub Actions                                        | CI/CD                                               | `.github/workflows/cicd.yml`                                                                  |

## Market Data Providers

| Provider                                                                                          | Data available                                                                                 | Integration status                                                                                                | Cost                                                 | Limitations                                                                                                   |
| :------------------------------------------------------------------------------------------------ | :--------------------------------------------------------------------------------------------- | :---------------------------------------------------------------------------------------------------------------- | :--------------------------------------------------- | :------------------------------------------------------------------------------------------------------------ |
| Yahoo Finance (via `yfinance`)                                                                    | Daily and intraday (1 h, 5 min) price history and delayed quotes, split- and dividend-adjusted | Primary source of the market-data API and of the README charts                                                    | Free, no API key                                     | Unofficial and delayed, never real-time; informal rate limits; adjusted history can be revised; no bid or ask |
| Polygon                                                                                           | Previous-day aggregate (open, high, low, close, volume) per ticker                             | Used for quotes only, when `POLYGON_API_KEY` is set and Yahoo Finance is unavailable                              | Needs an API key; check the provider's current plans | End of day only in this integration; no history                                                               |
| Synthetic generator                                                                               | Deterministic generated prices for the tracked tickers                                         | Fallback when providers fail (`MARKET_DATA_SOURCE=auto`) or on request (`synthetic`); always labelled `synthetic` | Free                                                 | Not market data; never use it as evidence of performance                                                      |
| Other connectors (Alpha Vantage, Bloomberg, FRED, IEX Cloud, Intrinio, Quandl, Refinitiv, Tiingo) | Connector classes in `code/backend/market_data/connectors`                                     | Not wired into the API. Alpha Vantage, Bloomberg, FRED and IEX Cloud are stubs that return fixed values           | Most need paid accounts                              | Not verified                                                                                                  |

Configuration and behaviour on failure are described in [docs/CONFIGURATION.md](docs/CONFIGURATION.md) and [docs/API.md](docs/API.md).

## Strategy Comparison

Backtests of the app's rule-based strategies on real daily SPY prices from Yahoo Finance, run with the app's own code (`run_rule_based_on_prices` in `code/backend/app/services/backtest_runner.py`): the same rules, `BacktestEngine` simulator and metric formulas as the backtest API. Each strategy starts with $100,000, pays 0.1% commission and 1 bp slippage per trade, and is either fully invested in SPY or in cash. Signals use each day's close and orders fill at that close.

These are historical simulations with untuned default parameters, not a record of real trading and not a prediction. Sharpe is the annualised mean daily return divided by the annualised volatility, with a risk-free rate of 0. A completed trade is one buy followed by one sell. The table is written by `scripts/generate_readme_charts.py`; do not edit it by hand.

<!-- generated:strategy-table:start -->

| Strategy                     | Backtest period                                                                                                   | Total return | Sharpe ratio | Maximum drawdown |    Completed trades |
| :--------------------------- | :---------------------------------------------------------------------------------------------------------------- | -----------: | -----------: | ---------------: | ------------------: |
| Buy and hold SPY (benchmark) | 2021-01-04 to 2025-12-31, SPY daily                                                                               |       +98.1% |         0.89 |           -24.5% | 0 (held throughout) |
| Momentum                     | 2021-01-04 to 2025-12-31, SPY daily                                                                               |       +38.1% |         0.65 |           -22.7% |        15 (+1 open) |
| Mean reversion               | 2021-01-04 to 2025-12-31, SPY daily                                                                               |       +18.3% |         0.33 |           -18.1% |                  26 |
| RL agent (`rl_agent`)        | Not yet measured: uses a separate held-out evaluation window and multi-stock benchmark                            |          N/A |          N/A |              N/A |                 N/A |
| ML alpha (`ml_alpha`)        | Not yet measured: runs on real prices in the app, but training is random, so it is not in this reproducible table |          N/A |          N/A |              N/A |                 N/A |

<!-- generated:strategy-table:end -->

The fixed SPY table excludes the model strategies. See the [separate DDPG sensitivity check](docs/BACKTEST_RESULTS.md#ddpg-sensitivity-check-20-december-2026) for the held-out results. The app's strategy cards used to show hard-coded figures (for example a Sharpe of 2.31 for "Momentum Alpha") that no backtest produced; Task 8 removed them.

## Charts

Every chart below is drawn from real observations, not illustrative values. Unless stated otherwise the data is daily split- and dividend-adjusted closes from **Yahoo Finance** via `yfinance` for SPY and the ten tickers the app tracks, from **2021-01-04 to 2025-12-31** (1,255 trading days), retrieved on 2026-12-18. It is end-of-day data from a free, unofficial source, not real-time.

| What                                                | Where                                                                                      |
| :-------------------------------------------------- | :----------------------------------------------------------------------------------------- |
| Price dataset (adjusted closes)                     | [docs/assets/charts/data/prices_close.csv](docs/assets/charts/data/prices_close.csv)       |
| Provider, retrieval time, tickers, period, checksum | [docs/assets/charts/data/provenance.json](docs/assets/charts/data/provenance.json)         |
| Strategy metrics and demo allocation                | [docs/assets/charts/data/metrics.json](docs/assets/charts/data/metrics.json)               |
| Daily strategy equity                               | [docs/assets/charts/data/strategy_equity.csv](docs/assets/charts/data/strategy_equity.csv) |
| Generator                                           | [scripts/generate_readme_charts.py](scripts/generate_readme_charts.py)                     |

To regenerate, from the repository root with the backend requirements installed:

```bash
python scripts/generate_readme_charts.py            # rebuild charts, metrics and the table from the stored dataset
python scripts/generate_readme_charts.py --refresh  # download the dataset again from Yahoo Finance first
python scripts/generate_readme_charts.py --check    # verify the dataset checksum, metrics and README table; writes nothing
```

The script validates the data before using it (no missing values, duplicate or out-of-order dates, gaps longer than six days, or non-positive prices) and stops with an error instead of filling anything in. Rebuilding from the stored dataset produces identical files. A `--refresh` can shift values slightly, because Yahoo revises adjusted history after dividends and splits.

### Backtest report: momentum on SPY

<img src="docs/assets/charts/backtest-dashboard-momentum.svg" alt="Backtest report for the momentum strategy on SPY: headline numbers, log-scale equity curve against buy and hold, drawdown, daily return distribution, a summary table, and buy and sell fills over the last 12 months." width="100%">

The app's momentum strategy on real SPY prices: headline numbers, equity against buy and hold, drawdown, daily return distribution, a summary table, and the last 12 months of positions with every buy and sell fill. The same report for mean reversion is below.

### Market overview

<img src="docs/assets/charts/market-overview.svg" alt="Grid of the 11 tickers with latest close, five-year and one-year change and a weekly price line for each." width="100%">

Latest close, five-year and one-year change, and weekly closes for SPY and the ten tracked tickers.

### Risk and return by ticker

<img src="docs/assets/charts/risk-return.svg" alt="Scatter of annualised return against annualised volatility for each ticker, with a dashed line marking SPY's return per unit of risk. NVDA has the highest return; TSLA and AMZN sit well below the line." width="100%">

Annualised return (CAGR) against annualised volatility, 2021 to 2025. Points above the dashed line earned more per unit of risk than SPY.

### Historical prices

<img src="docs/assets/charts/historical-prices.svg" alt="Growth of $100 in SPY, AAPL, NVDA and JPM from 2021 to 2025 on a log scale. NVDA ends near $1,426, JPM $291, AAPL $216 and SPY $198." width="100%">

Adjusted daily closes indexed to 100 on 2021-01-04, log scale.

### Strategy equity curves

<img src="docs/assets/charts/strategy-equity.svg" alt="Portfolio value of buy-and-hold SPY, momentum and mean reversion from $100,000 in 2021 to about $198k, $138k and $118k at the end of 2025." width="100%">

Portfolio value in USD of each strategy in the table above.

### Strategy versus benchmark

<img src="docs/assets/charts/strategy-vs-benchmark.svg" alt="Momentum and mean reversion relative to buy-and-hold SPY; both fall behind, ending about 30% and 40% below the benchmark." width="100%">

Each strategy's value divided by the benchmark's, minus one. Below 0% means behind buy and hold.

### Portfolio allocation

<img src="docs/assets/charts/portfolio-allocation.svg" alt="Seeded demo portfolio allocation by ticker, computed three ways: the stored weight field, seed prices, and Yahoo closes on 2025-12-31. Seed prices and real closes agree (GOOGL 52% and 57%); the stored weight field (GOOGL 19%) does not." width="100%">

The **seeded demo portfolio** from `code/backend/app/main.py`, not a real account. The seed's prices are split-adjusted (GOOGL 20:1 and TSLA 3:1, both 2022), so allocation by seed prices and by real closes now agree; the stored `weight` field is an old seeded label that disagrees, and the app computes weights from prices instead (Task 4).

### Portfolio drawdown

<img src="docs/assets/charts/drawdown.svg" alt="Drawdown from the previous peak for buy-and-hold SPY, momentum and mean reversion; the deepest is about 25% for buy and hold in 2022." width="100%">

Decline from each strategy's highest value so far, with each strategy's worst drawdown labelled.

### Rolling volatility

<img src="docs/assets/charts/rolling-volatility.svg" alt="63-day annualised volatility of SPY, AAPL and NVDA from 2021 to 2025; NVDA is consistently the most volatile." width="100%">

Annualised standard deviation of daily returns over the previous 63 trading days (about three months).

### Asset correlation heatmap

<img src="docs/assets/charts/correlation-heatmap.svg" alt="Heatmap of Pearson correlations of daily returns for SPY and the ten tracked tickers from 2021 to 2025; every pair is positive." width="100%">

Pearson correlation of daily returns, 2021 to 2025.

### Monthly returns

<img src="docs/assets/charts/monthly-returns.svg" alt="Heatmap of SPY monthly returns for 2021 to 2025 with each cell labelled in percent, and each year's total return beside it." width="100%">

Change in SPY's adjusted close per calendar month, with each year's return on the right.

<details>
<summary>Backtest report: mean reversion on SPY</summary>

<img src="docs/assets/charts/backtest-dashboard-mean-reversion.svg" alt="Backtest report for the mean-reversion strategy on SPY, in the same layout as the momentum report." width="100%">

</details>

## Installation and Setup

Prerequisites: Python 3.10+ and Node.js 20+ (the web frontend uses Vite 7, which needs Node 20.19 or newer). Docker is optional.

```bash
git clone https://github.com/quantsingularity/AlphaMind.git
cd AlphaMind

# Backend
cd code/backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Web frontend
cd ../../web-frontend
npm install

# Mobile frontend
cd ../mobile-frontend
npm install
```

The backend requirements include PyTorch and TensorFlow, so the first install is large. Full, environment-specific instructions are in [docs/INSTALLATION.md](docs/INSTALLATION.md).

## Running the Stack

```bash
# 1) Backend (from code/backend, venv active)
python -m main                # serves http://0.0.0.0:8000, docs at /docs

# 2) Web dashboard (from web-frontend)
npm run dev                   # http://localhost:3000, proxies /api to :8000

# 3) Mobile app (from mobile-frontend)
npm start                     # press w for web, a for Android, i for iOS
```

The web dashboard proxies API calls to port 8000. The mobile app resolves the API base URL automatically: on web it uses the host the app was opened from (so a LAN address reaches a backend on the same machine), on the Android emulator it uses `10.0.2.2:8000`, and otherwise `localhost:8000`. Override it with `EXPO_PUBLIC_API_BASE_URL`.

For a fuller local environment, a Compose file in `code/backend` starts the API together with PostgreSQL, Redis, and Kafka:

```bash
cd code/backend
docker compose up --build
```

See [docs/USAGE.md](docs/USAGE.md) and [docs/CONFIGURATION.md](docs/CONFIGURATION.md).

## API Surface

Base URL `http://localhost:8000`. Interactive docs are at `/docs` (Swagger) and `/redoc`.

| Group            | Prefix                     | Endpoints                                                                                                                                                         |
| :--------------- | :------------------------- | :---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Health           | `/health`, `/`             | Liveness check                                                                                                                                                    |
| Auth             | `/api/auth`                | `register`, `login`, `logout`, `refresh`, `profile`                                                                                                               |
| Portfolio        | `/api/v1/portfolio`        | Summary, `holdings`, `performance`, `positions`, `positions/{id}`, `positions/{id}/close`                                                                         |
| Strategies       | `/api/v1/strategies`       | List, create, detail, update, delete, `{id}/activate`, `{id}/deactivate`, `backtest`, `backtests/{id}`, `{id}/backtests`, `{id}/performance`, `{id}/equity-curve` |
| Risk             | `/api/v1/risk`             | `metrics`, `stress-scenarios`, `correlation-matrix`, `radar`                                                                                                      |
| Backtest         | `/api/v1/backtest`         | Run a backtest (POST), list results for `{strategy_id}`                                                                                                           |
| Market data      | `/api/v1/market-data`      | `status`, `quotes`, `batch-quotes`, `quote/{ticker}`, `history/{ticker}`, `historical/{ticker}`                                                                   |
| Trading          | `/api/v1/trading`          | `orders` (GET, POST), `orders/{id}` (GET, DELETE)                                                                                                                 |
| Research         | `/api/v1/research`         | `papers`, `papers/{id}`                                                                                                                                           |
| Alternative data | `/api/v1/alternative-data` | `sources`, `sources/{id}`                                                                                                                                         |

Unversioned aliases such as `/api/portfolio` exist for every group except trading. Full request and response shapes are in [docs/API.md](docs/API.md).

### Endpoint reference

Taken from the app's OpenAPI schema. Every data endpoint needs `Authorization: Bearer <token>` from `/api/auth/login`, `/api/auth/register` or, in development, `/api/auth/demo`; without one it returns 401. A test fails if a new endpoint is added without this check.

<details>
<summary>All 49 operations in the schema (the two market-data aliases share a row)</summary>

| Method | Endpoint                                          | Description                                   | Authentication |
| :----- | :------------------------------------------------ | :-------------------------------------------- | :------------- |
| GET    | `/health`                                         | Liveness check                                | None           |
| GET    | `/`                                               | Service name and version                      | None           |
| POST   | `/api/auth/register`                              | Create an account                             | None           |
| POST   | `/api/auth/login`                                 | Log in, returns a JWT                         | None           |
| GET    | `/api/auth/profile`                               | Current user's profile                        | Bearer token   |
| POST   | `/api/auth/refresh`                               | Issue a new token                             | Bearer token   |
| POST   | `/api/auth/logout`                                | Log out (no server-side effect)               | None           |
| POST   | `/api/auth/demo`                                  | Development only: a session for the demo user | None           |
| GET    | `/api/v1/portfolio/`                              | Portfolio summary                             | Bearer token   |
| GET    | `/api/v1/portfolio/{portfolio_id}`                | Portfolio summary by id                       | Bearer token   |
| GET    | `/api/v1/portfolio/holdings`                      | Holdings                                      | Bearer token   |
| GET    | `/api/v1/portfolio/performance`                   | Performance and equity curve                  | Bearer token   |
| GET    | `/api/v1/portfolio/positions`                     | Open positions                                | Bearer token   |
| GET    | `/api/v1/portfolio/positions/{position_id}`       | One position                                  | Bearer token   |
| POST   | `/api/v1/portfolio/positions/{position_id}/close` | Close a position                              | Bearer token   |
| GET    | `/api/v1/strategies/`                             | List strategies                               | Bearer token   |
| POST   | `/api/v1/strategies/`                             | Create a strategy                             | Bearer token   |
| GET    | `/api/v1/strategies/{strategy_id}`                | One strategy                                  | Bearer token   |
| PATCH  | `/api/v1/strategies/{strategy_id}`                | Update a strategy                             | Bearer token   |
| DELETE | `/api/v1/strategies/{strategy_id}`                | Delete a strategy                             | Bearer token   |
| POST   | `/api/v1/strategies/{strategy_id}/activate`       | Activate a strategy                           | Bearer token   |
| POST   | `/api/v1/strategies/{strategy_id}/deactivate`     | Deactivate a strategy                         | Bearer token   |
| POST   | `/api/v1/strategies/backtest`                     | Submit a background backtest                  | Bearer token   |
| GET    | `/api/v1/strategies/backtests/{backtest_id}`      | Background backtest result                    | Bearer token   |
| GET    | `/api/v1/strategies/{strategy_id}/backtests`      | A strategy's backtests                        | Bearer token   |
| GET    | `/api/v1/strategies/{strategy_id}/performance`    | Strategy performance figures                  | Bearer token   |
| GET    | `/api/v1/strategies/{strategy_id}/equity-curve`   | Latest backtest's equity curve                | Bearer token   |
| POST   | `/api/v1/backtest/`                               | Run a backtest and wait for the result        | Bearer token   |
| GET    | `/api/v1/backtest/{strategy_id}`                  | Stored detailed results since migration 010   | Bearer token   |
| POST   | `/api/v1/backtest/compare`                        | Compare SPY rules on one feed snapshot        | Bearer token   |
| GET    | `/api/v1/risk/metrics`                            | Risk metrics                                  | Bearer token   |
| GET    | `/api/v1/risk/stress-scenarios`                   | Stress scenarios                              | Bearer token   |
| GET    | `/api/v1/risk/correlation-matrix`                 | Correlation matrix                            | Bearer token   |
| GET    | `/api/v1/risk/radar`                              | Risk radar                                    | Bearer token   |
| GET    | `/api/v1/market-data/status`                      | Active data provider and its health           | Bearer token   |
| GET    | `/api/v1/market-data/quotes`                      | Quotes for the tracked tickers                | Bearer token   |
| GET    | `/api/v1/market-data/batch-quotes`                | Quotes for chosen tickers                     | Bearer token   |
| GET    | `/api/v1/market-data/quote/{ticker}`              | One quote                                     | Bearer token   |
| GET    | `/api/v1/market-data/history/{ticker}`            | Price history                                 | Bearer token   |
| GET    | `/api/v1/market-data/historical/{ticker}`         | Same as `history/{ticker}`                    | Bearer token   |
| GET    | `/api/v1/market-data/quotes/{ticker}`             | Same as `quote/{ticker}`                      | Bearer token   |
| GET    | `/api/v1/trading/orders`                          | List orders                                   | Bearer token   |
| POST   | `/api/v1/trading/orders`                          | Place a simulated order                       | Bearer token   |
| GET    | `/api/v1/trading/orders/{order_id}`               | One order                                     | Bearer token   |
| DELETE | `/api/v1/trading/orders/{order_id}`               | Cancel a pending order                        | Bearer token   |
| GET    | `/api/v1/research/papers`                         | Published papers behind the code              | None (public)  |
| GET    | `/api/v1/research/papers/{paper_id}`              | One paper                                     | None (public)  |
| GET    | `/api/v1/alternative-data/sources`                | Alternative-data modules and their status     | Bearer token   |
| GET    | `/api/v1/alternative-data/sources/{source_id}`    | One module                                    | Bearer token   |
| GET    | `/api/v1/alternative-data/{source_id}`            | A source's records (empty: none connected)    | Bearer token   |

</details>

## Testing

| Suite     | Directory         | Run locally                   |
| :-------- | :---------------- | :---------------------------- |
| Backend   | `code/backend`    | `pytest`                      |
| AI models | `code/ai_models`  | `PYTHONPATH=.. pytest tests/` |
| Web       | `web-frontend`    | `npm test -- --run`           |
| Mobile    | `mobile-frontend` | `npm test`                    |

Run each command from the directory shown. All four suites run in CI, and the backend job also re-runs the contract, security, and market-data tests as a separate step. Some tests are skipped when an optional library (TensorFlow or Stable-Baselines3) is not installed. See [CI/CD Pipeline](#cicd-pipeline).

### Test baseline

Measured locally on 2026-12-18 (Python 3.12.3, Node 26.15) with the full `requirements.txt` installed, including PyTorch 2.16 (CPU), TensorFlow 2.16.2, Keras 3.15, Gymnasium, Stable-Baselines3 and yfinance 0.2.66. Updated after the UI and inspection pass. The backend suite runs offline: `conftest.py` sets `MARKET_DATA_SOURCE=synthetic`, and the Yahoo Finance code path is tested against a fake provider.

| Suite     | Total | Passed | Failed | Skipped | Notes                                                          |
| :-------- | ----: | -----: | -----: | ------: | :------------------------------------------------------------- |
| Backend   |   512 |    511 |      0 |       1 | Without the ML libraries, 11 tests fail or cannot be collected |
| AI models |   154 |    154 |      0 |       0 |                                                                |
| Web       |    35 |     35 |      0 |       0 |                                                                |
| Mobile    |   137 |    137 |      0 |       0 | Run `npm ci` first                                             |

## CI/CD Pipeline

GitHub Actions (`.github/workflows/cicd.yml`) runs on pushes and pull requests to `main` and `develop`, and on manual dispatch. Every job after the first depends on **Code Quality Checks**, so the other seven run in parallel once formatting passes.

| #   | Job                          | Depends on          | What it does                                                                                                                                                          |
| :-- | :--------------------------- | :------------------ | :-------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Code Quality Checks          | None                | `autoflake` and `black --check` on Python, plus a repository-wide Prettier check (JS, TS, JSON, HTML, CSS, Markdown, Solidity, YAML)                                  |
| 2   | Backend Test & Build         | Code Quality Checks | Runs pytest with coverage, re-runs the frontend and backend contract tests, builds the backend Docker image, and uploads the image                                    |
| 3   | AI Models Test & Validation  | Code Quality Checks | Byte-compiles `ai_models`, verifies every sub-package imports, and runs the AI model tests (GPU and integration tests excluded) with coverage                         |
| 4   | Web-Frontend Test & Build    | Code Quality Checks | `npm ci`, the Vitest suite, the production Vite build, and a bundle upload                                                                                            |
| 5   | Mobile-Frontend Test & Build | Code Quality Checks | `npm ci`, the Jest suite with coverage, the Expo web export, and a bundle upload                                                                                      |
| 6   | Docs Validation              | Code Quality Checks | markdownlint, offline link and anchor checks, syntax checks for code samples, docs and scripts consistency checks, and an advisory external link check                |
| 7   | Infrastructure Validation    | Code Quality Checks | Terraform, Kubernetes (base and all overlays), and Ansible validation, plus yamllint, Docker Compose and Dockerfile checks, a frontend image build, and a secret scan |
| 8   | Scripts Validation           | Code Quality Checks | ShellCheck, syntax, shebang, and executable-bit checks on every shell script, plus a `--help` smoke test for the CLI scripts                                          |

Coverage reports are kept for 30 days and build artifacts for 7 days. The step-by-step breakdown of each job is in [.github/readme/README.md](.github/readme/README.md).

## Documentation

| Document                                                                   | Contents                                           |
| :------------------------------------------------------------------------- | :------------------------------------------------- |
| [docs/README.md](docs/README.md)                                           | Documentation index                                |
| [docs/architecture.md](docs/architecture.md)                               | System architecture                                |
| [docs/API.md](docs/API.md)                                                 | REST API reference                                 |
| [docs/INSTALLATION.md](docs/INSTALLATION.md)                               | Setup for all components                           |
| [docs/CONFIGURATION.md](docs/CONFIGURATION.md)                             | Environment variables and config                   |
| [docs/USAGE.md](docs/USAGE.md)                                             | Running and using the platform                     |
| [docs/CLI.md](docs/CLI.md)                                                 | Helper scripts reference                           |
| [docs/FEATURE_MATRIX.md](docs/FEATURE_MATRIX.md)                           | Feature status, implemented vs planned             |
| [docs/BACKTEST_RESULTS.md](docs/BACKTEST_RESULTS.md)                       | How backtests work and how to read them            |
| [docs/troubleshooting.md](docs/troubleshooting.md)                         | Common issues and fixes                            |
| [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md)                               | Contribution guide                                 |
| [docs/examples/api_usage.md](docs/examples/api_usage.md)                   | Example: calling the API from the shell and Python |
| [docs/examples/ddpg_trading.md](docs/examples/ddpg_trading.md)             | Example: the DDPG agent and trading environment    |
| [docs/examples/sentiment_analysis.md](docs/examples/sentiment_analysis.md) | Example: the alternative-data surface              |

## Roadmap

Work on the `shassani` branch, one milestone at a time; each is tested and pushed before the next starts. Details of finished milestones are in the [Development Log](#development-log).

| Milestone                               | Deliverables                                                                                                                    | Acceptance criteria                                                                                                | Status |
| :-------------------------------------- | :------------------------------------------------------------------------------------------------------------------------------ | :----------------------------------------------------------------------------------------------------------------- | :----- |
| Task 0: Test environment and baseline   | Full dependency install, test baseline, ignore local databases                                                                  | All four suites run; baseline recorded in [Test baseline](#test-baseline)                                          | Done   |
| Task 1: Real market data                | Yahoo Finance quotes and history, source labels, failure handling, `MARKET_DATA_SOURCE`                                         | Every response names its source; delayed data is never called real-time; tests run offline                         | Done   |
| Task 2: Data-driven documentation       | Maturity matrix, stack, providers, strategy comparison, endpoint reference, roadmap, 12 charts from real data, generator script | Tables trace to code or tests; charts regenerate from a stored dataset; `--check` passes in CI; nothing fabricated | Done   |
| Task 3: Authentication on endpoints     | Token required on data endpoints, users stored in the database                                                                  | Unauthenticated requests get 401; users survive a restart                                                          | Done   |
| Task 4: Per-user portfolio              | One portfolio per user, stored cash, positions valued at real prices                                                            | No shared `port-001`; totals add up across pages                                                                   | Done   |
| Task 5: Trading updates the portfolio   | Fills change positions and cash; LIMIT and STOP orders fill                                                                     | An order's effect is visible in the portfolio and tested                                                           | Done   |
| Task 6: Forecaster fix                  | `AdvancedTimeSeriesForecaster.predict` returns one value per window                                                             | `ml_alpha` predictions line up with their dates; regression test                                                   | Done   |
| Task 7: Consistent metrics              | One set of metric formulas for portfolio, risk and backtests; trade counts mean round trips                                     | Same input gives the same Sharpe, drawdown and VaR on every page; formulas tested against known values             | Done   |
| Task 8: Honest UI and passing web tests | Remove unsupported marketing claims and seeded strategy figures; fix the 4 failing web tests                                    | No claim the code cannot back; web suite fully green                                                               | Done   |

### Left for later

Found during Tasks 1–8 and not done, because they need a design decision, an outside service or more time:

- **Reproducible model results.** DDPG has a separate held-out window and benchmark. Transformer training remains stochastic. Neither is ranked in the fixed SPY table.
- **Counterparty risk.** Not applicable to a paper portfolio with no broker; returned as null and not drawn.
- **Alternative data feeds.** Satellite, SEC and social modules are research code; no live provider is connected (these need provider accounts and keys).
- **App restyle.** A light-theme restyle of the web app was raised during Task 2. The UI pass below fixed contrast, shadows, type and motion; a full redesign was not done.
- **Auth tokens in localStorage.** The web app keeps its JWT in `localStorage`, readable by any script that runs on the page. Moving it to an HttpOnly, Secure, SameSite cookie needs cookie-based auth in the API plus CSRF protection, and changes the mobile client too.
- **nginx configs not run.** The new security headers in `web-frontend/nginx.conf` and `infrastructure/docker/nginx.frontend.conf` were not checked with `nginx -t`: no nginx binary or image was available locally.
- **Profile editing and notifications.** There is no API to change a display name, and no notification service; Settings says so instead of offering controls that save nothing.
- **Walk-forward backtests and adjustable costs.** Individual backtests still use fixed costs. SPY comparisons accept adjustable commission and slippage. Rolling retraining remains open.

## Development Log

Changes made on the `shassani` branch, one task at a time, newest first.

### Paper order feedback and refresh rates (2026-12-20)

Web and mobile order forms show the API rejection reason. Mobile Features distinguishes working tools from research and disconnected feeds. Portfolio, positions, quotes and orders refresh once a minute, performance and provider status every five minutes. Manual refresh and mutation invalidation remain available.

### Strategy ownership, run history and SPY comparisons (2026-12-20)

Run `python -m alembic upgrade head` from `code/backend` before starting an Alembic-managed database. Migration 010 stores strategy ownership and detailed results. Legacy and seeded strategies remain shared. New strategies belong to the signed-in user. Accounts using the shared demo login also share that identity.

The strategy builder supports momentum, mean reversion, moving-average trend and DDPG. Trend decisions use the previous close. Cards identify the latest completed run. History includes return bars, dates, source labels and CSV export. Missing historical metadata stays unavailable.

Compare SPY strategies on the Backtest page uses a single price snapshot, a common window and adjustable costs for all eligible rules and buy-and-hold. All comparison signals use the previous close. The comparison does not overwrite card results. Individual momentum and mean-reversion runs retain their original same-close convention.

### Reproducible DDPG evaluation (2026-12-20)

The feed runner uses a chronological 70/10/20 split. Volume normalization uses training data only. Training windows, exploration, replay sampling and CPU network initialization use a fixed seed. Validation is reported separately. The test curve includes the final daily return. Updated demo descriptions and parameters apply to untouched defaults only.

Run `python scripts/evaluate_ddpg.py --verify-repeat` to compare seeds 7, 42 and 99 using the checked-in Yahoo Finance closes. The dataset has no volume, so that input is zero. The report includes sample spread, gross benchmarks and a repeat check on the first seed. The [recorded results](docs/BACKTEST_RESULTS.md#ddpg-sensitivity-check-20-december-2026) cover a single test window.

### Web research tools and account changes (2026-12-20)

The Strategies page now offers a private strategy builder, latest-run labels and a History tab with a return chart and CSV export. The Backtest page compares SPY rules with adjustable trading costs. Signing out clears cached data. A successful paper order refreshes positions, portfolio and risk data.

### Backend container builds (2026-12-20)

Both backend Dockerfiles select a CPU PyTorch wheel by default and exclude local environments, databases and caches from the build context. The CI job uses a dedicated backend layer cache and skips redundant artifact compression. Build time has not been measured.

### Strategy cards fill from backtests (2026-12-18)

- **Why the cards showed N/A.** The strategy figures are empty until a backtest measures them (the seeded figures were removed in Task 8). But the Backtest page's endpoint, `POST /api/v1/backtest/`, kept results only in a Python list in memory: it never stored the run or updated the strategy, so running a backtest in the app left the cards at N/A, and the results vanished on restart. Only the background endpoint, which the web app does not call, saved to the strategy.
- **Fix.** `POST /api/v1/backtest/` now stores the run and its figures on the strategy. Each run also stores its daily equity curve (new nullable column `backtest_runs.equity_curve_json`, Alembic migration `009_backtest_equity_curve.py`; checked upgrade, downgrade and upgrade on a fresh database), and the card draws the latest run's real curve instead of a bar that pulsed forever.
- **Card empty state.** A strategy that has never been backtested says "Not backtested yet", with a "Run a backtest" link that opens the Backtest page with that strategy selected. After a run, the cards refresh.
- **Live check** (dev server, delayed Yahoo prices): Momentum Alpha on SPY, 2019-01-01 to 2023-12-31, +60.5%, Sharpe 0.84, max drawdown 18.8%, win rate 53.8%; the card then showed those figures and the curve.
- **Backtest page.** Sharpe, Sortino, win rate, profit factor and annualised return showed 0 when they could not be measured (for example, profit factor with no losing trade); they show N/A. The final-capital figure no longer overflows its box.
- **Tests.** Backend 510 passed, 1 skipped; web 35/35. New: a backtest run from the API updates the strategy's figures and equity curve.
- **Every strategy measured at startup.** Only the strategy backtested by hand had figures. The server now runs one backtest in the background at startup for each strategy with no completed, pending or running backtest (a failed one is retried), on feed prices over the README's reference window (2021-01-01 to 2025-12-31, $100,000); see `app/services/auto_backtest.py`. `AUTO_BACKTEST_UNMEASURED=0` turns it off; the tests do. Dev results: Mean Reversion +18.3%, Sharpe 0.33 (the same as the reference table); RL Trading Agent −26.5%, Sharpe −2.70 on its evaluation window (training is random, so this changes between runs).
- **Alpha and beta measured.** They were never computed, so every strategy showed N/A. Each completed backtest now stores beta and annualised alpha (0% risk-free rate) of its daily returns against its own benchmark: SPY buy-and-hold for single-asset strategies, an equal-weight buy-and-hold of the same stocks for `rl_agent`. Runs stored before this get them from their saved equity curve at startup. Dev: Momentum beta 0.35, alpha +4.3%/yr; Mean Reversion beta 0.59, alpha −4.7%/yr; RL agent beta −0.30, alpha −8.4%/yr.
- **Win % for the RL agent stays N/A on purpose.** Win rate counts completed round trips (a buy and the sell that closes it). The agent rebalances portfolio weights every day instead, so there are no round trips to count; hovering the value says so.
- **Web types fixed.** The web `Strategy` type listed `TFT | RL | HYBRID | SENTIMENT` and no `paused` status, which the API never sends; it now matches the API (`momentum`, `mean_reversion`, `ml_alpha`, `rl_agent`; `paused`).
- **Tests.** Backend 511 passed, 1 skipped; web 35/35.

### UI pass and inspection fixes (2026-12-18)

- **Logo and dark panels fixed.** On the sign-in and sign-up pages, "Alpha" in the logo was dark text on the always-dark brand panel in light mode, so it disappeared. Always-dark areas (that panel, the home page's code block and call to action) now use an `am-dark-scope` class that applies the dark theme's colours in either theme, so the text, logo and grid inside keep their contrast.
- **Design system.** Layered shadow tokens (`--shadow-xs` to `--shadow-lg`), an ease-out curve, a hover lift for cards, a skeleton loader, staggered card entrances, a 0.97 press scale on buttons, balanced heading wraps, slashed zeros in figures, no sideways scrolling, and every motion turned off under reduced motion. A button that hid its keyboard focus outline now shows it.
- **Fixed in the UI.** The Strategies modal backdrop was solid black (`bg-opacity-*` was removed in Tailwind v4). White text on the dark-mode green button had a contrast of about 1.9:1. The stress chart coloured each loss a different hue, green included; it now uses one colour. Empty percentages showed "0.00%"; they show N/A.
- **Research library.** It listed four made-up "AlphaMind Research" papers and needed sign-in, so the public Research page said it could not load. It now lists seven published papers the code is based on (DDPG, PPO, the Transformer, Jegadeesh and Titman momentum, Hawkes processes, the Sharpe and Sortino ratios), each with a link and the repository file that uses it. Citations were checked against arXiv and OpenAlex. The endpoint is public.
- **Alternative data.** The sources reported invented counts (15.5 million data points), "active" status and latencies. They now report `not_connected`, with no counts, update time or latency, what each needs to go live and the module's file; the records endpoint returns an empty list.
- **Stress tests.** Fixed drawdowns were applied one for one (2022 was given as −19.5%; SPY fell 24.5%), with invented recovery labels, and a made-up "+3σ" shock. Now: documented S&P 500 falls with their dates, scaled by the portfolio's measured beta, plus a one-day three-sigma move from measured volatility. Recovery is not modelled and not shown. The mobile Risk screen no longer shows its own made-up fallback scenarios when offline.
- **Demo portfolio.** GOOGL and TSLA were seeded at pre-split prices, and the starting capital (100,000) had nothing to do with cost plus cash (156,800.50), so total P&L and value against start disagreed. The seed is split-adjusted and the start is cost plus cash; existing databases are repaired at startup. Windows under a year are no longer annualised: Portfolio shows the window's own return instead.
- **No fake controls.** Settings had a "Save changes" button that saved nothing and notification toggles that did nothing; the profile is now read-only and notifications are marked not available. The Backtest form's cost fields were ignored by the engine and its subtitle claimed walk-forward testing; both corrected. The strategy "Save & Retrain" button had no handler; it now saves the parameters through the API. The sign-in panel and home page claimed Temporal Fusion Transformers and real-time alternative data, which do not exist; replaced with what the code does.
- **Labels.** The dashboard chart says it is current holdings at past closes; Trading says paper orders.
- **Security.** The API sends `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy` and a strict CSP (not on `/docs`, which loads Swagger from a CDN). Both nginx configs send the same CSP; the old one blocked the Google Fonts the page uses. Checked and already in place: negative or zero quantities return 422, a negative limit price returns 400, and 500 errors return no internal detail.
- **Order matcher with several workers.** Each worker runs its own matcher, so two could fill the same order. A fill now first claims the order with `UPDATE … WHERE status = 'pending'`; only one worker can win.
- **CI image.** `infrastructure/docker/Dockerfile.backend` now copies `code/ai_models`, which the model strategies import.
- **Smaller download.** Signed-in pages and the charts load on demand: the main bundle went from 898 kB to 348 kB (from 260 to 112 kB gzipped). The 9.5 MB BMP screenshot in this README is replaced by a current 39 kB WebP, and the page has Open Graph tags with a preview image.
- **Tests.** Backend 509 passed, 1 skipped; web 35/35; mobile 137/137. New: public research links, alternative data not connected, beta-scaled stress tests, one claim per order, security headers, demo seed repair.

### Model backtests on real prices, liquidity risk, shared login limit (2026-12-18)

- **`rl_agent` on real prices.** A `HistoricalEnv` replays real daily closes of the strategy's `tickers` (default the first `n_assets` of AAPL, MSFT, GOOGL, AMZN, NVDA, META, JPM, V) instead of simulating them. The agent trains on random windows of the first 80% of days and is evaluated once, without exploration noise, on the last 20%. Observations end at day t and the reward is the t → t+1 return, so there is no lookahead. The benchmark is an equal-weight buy-and-hold of the same stocks. There is no macro data, so those inputs are zeros; PPO is not offered on real prices.
- **`ml_alpha` on real prices.** The forecaster takes the feed's daily closes for the strategy's `symbol`; same 80/20 split as before.
- **Live check** (dev server, delayed Yahoo prices, 2022-01-01 to 2025-12-31; one run each, results depend on seed and feed): `rl_agent` on AAPL, MSFT, GOOGL, AMZN evaluated 2025-03-17 onwards, +9.6%, Sharpe 1.14, max drawdown 4.6%. `ml_alpha` on SPY, evaluated from 2025-03-20, +25.9% from a single completed trade, which is close to holding SPY over that window. Momentum on SPY: +28.8%, Sharpe 0.63, 12 round trips. These are single test windows, not evidence of an edge.
- **Liquidity risk measured.** The radar's liquidity score is the number of trading days the least liquid holding would take to sell at 10% of its average daily dollar volume (last 20 days); one day or more scores 100. The demo portfolio scores 0.0 (small positions in very liquid stocks). Counterparty risk stays null: a paper portfolio has no counterparty.
- **Login limit shared across servers.** Failed logins are stored in a `login_failures` table (Alembic migration `008_login_failures.py`) instead of process memory, so the limit holds behind several servers.
- **Fix: old local databases.** The app builds tables with `create_all`, which never changes an existing table, so a local `alphamind.db` made before Tasks 7–8 kept NOT NULL on strategy and backtest figures (creating a strategy returned 500), lacked `orders.fee`, and still showed the seeded Sharpe of 2.31. At startup, `sync_legacy_schema` (in `db/session.py`) now adds missing nullable columns, relaxes NOT NULL where the model allows null, and clears the seeded figures, for databases without Alembic history only.
- **Fix: Alembic shadowed.** An empty `code/backend/alembic/__init__.py` made the migrations folder a Python package that hid the real Alembic library whenever code ran from `code/backend`; removed. `python -m alembic upgrade head` now works from there.
- **Tests.** Backend 505 passed, 1 skipped; web 35/35. New: model strategies on feed prices, liquidity score, shared limiter, legacy schema sync; migrations 001–008 checked with upgrade, downgrade and upgrade on a fresh database.

### Real data in the app, order matcher, token revocation (2026-12-18)

- **The app shows the real research data.** `scripts/generate_readme_charts.py` now also writes `web-frontend/src/data/researchData.json` (weekly equity and drawdown of the three SPY backtests, calendar-year returns, buy-and-hold statistics for the 11 tracked stocks, their return correlations, and all 83 backtest fills), from the same stored Yahoo Finance closes as the README charts. `--check` fails if it drifts, and `src/data/researchData.test.ts` checks it against the backtest table. A new `ResearchResults` component draws it: growth of $100,000, drawdown, calendar-year returns, a sortable stock table, a correlation heatmap and the latest trades. It sits on the Research page (all of it), the Strategies page (reference results while your strategies are N/A) and the Home page (performance). The three series use a fixed colour order checked for colour-vision deficiency in light and dark themes.
- **Strategy-card backtests on real prices.** `POST /api/v1/strategies/backtest` runs momentum and mean reversion on the same feed prices as `POST /api/v1/backtest/` (shared in `app/services/backtest_prices.py`), so the strategy cards fill with real-price results.
- **Background order matcher.** Pending LIMIT and STOP paper orders are checked every `ORDER_MATCH_INTERVAL_SECONDS` (default 60; 0 turns it off) at the latest feed price, instead of only when someone opens the portfolio (`app/services/order_matcher.py`, started with the app).
- **Paper commission.** `PAPER_COMMISSION_PCT` (default 0) charges a fee on each fill; it is stored on the order (`fee`) and counted in the cash check.
- **Logout revokes the token.** Tokens carry an id (`jti`); `POST /api/auth/logout` stores it in `revoked_tokens` until the token would have expired, and revoked tokens get 401. Old revocations are pruned on logout. Alembic migration `007_order_fee_and_revoked_tokens.py` adds the table and the `fee` column (checked: upgrade, downgrade, upgrade on a fresh database).
- **Tests.** Backend 496 passed, 1 skipped (matcher, fee and logout tests added); web 35/35.

### Wind-up: quick items from "Left for later" (2026-12-18)

- **Real prices for API backtests.** `POST /api/v1/backtest/` runs momentum and mean reversion on the market data feed's daily closes for the strategy's `symbol` parameter, or the request's `benchmark` (default SPY). That means delayed Yahoo Finance prices, or synthetic ones labelled as such when the feed falls back. Responses now include `symbol` and `priceSource`; ranges with fewer than 30 trading days return 422. `rl_agent` and `ml_alpha` still simulate (`priceSource: "synthetic (simulated prices)"`).
- **Position limit.** A paper BUY is refused (400) if it would make one holding more than `MAX_POSITION_PCT` of portfolio value (default 0.25). Positions already above it are not forced down.
- **No fixed risk scores.** The radar's liquidity and counterparty values (28 and 12) were constants; they are now `null`, and the web chart draws only measured scores.
- **Login rate limit.** After `LOGIN_MAX_ATTEMPTS` failed logins (default 5) within `LOGIN_WINDOW_SECONDS` (default 900), logins for that account return 429 with `Retry-After`. A successful login resets the count.
- **Error headers kept.** The global HTTP error handler dropped headers such as `WWW-Authenticate` and `Retry-After`; it now passes them through.
- **Tests.** Backend 492 passed, 1 skipped. Feed-price backtests and short ranges (`tests/test_backtest_router.py`), position limit (`tests/test_trading_service.py`), login limit and window expiry (`tests/test_auth.py`).

### Task 8: Honest UI and passing web tests (2026-12-18)

- **No invented performance.** The web and mobile Home pages showed a "Backtested performance" table (Sharpe 2.1–2.4, win rates 58–65%) that no code produced. They now show the real SPY backtests from `docs/assets/charts/data/metrics.json`, with period, data source and a past-results note. New tests in both apps (`src/data/backtestResults.test.ts`, `__tests__/utils/backtestResults.test.js`) fail if those figures drift from the file. The mobile Landing stats (Sharpe 2.4, drawdown 9%) now show the measured momentum result.
- **Seeded strategy figures removed.** The demo strategies' hard-coded Sharpe, return, drawdown, win rate, alpha and beta are gone from the seed and cleared in existing databases (Alembic migration `006_unseed_strategy_figures.py`). The columns are now nullable. A strategy's figures stay N/A until one of its backtests completes, then show that result. The strategy equity curve, which was drawn from random numbers around the seeded figures, now returns an empty curve marked "Not yet measured".
- **Claims match the code.** Removed "institutional-grade", "high-frequency execution", "microsecond arbitrage", "real-time" monitoring, a fake "Live" ticker strip, a code sample that imported a non-existent `alphamind` package and printed made-up results, an invented "core team", and a technology list naming Flask, Celery, Redis, Kafka and Prometheus (none are used). Research-only modules are labelled as such on the Home, About, Documentation, Landing, About and Features screens, in the page meta description and in the API title. The Documentation page's endpoint and auth examples now match the real `/api/v1` routes.
- **Web tests green.** The 4 Dashboard failures came from Node 26's experimental `localStorage` global, which has no `getItem` without `--localstorage-file` and hides jsdom's. `src/test/setup.ts` now installs an in-memory Storage when the global is unusable; the Dashboard test's API mock also gained the `SESSION_EXPIRED_EVENT` export added in Task 3. Web: 31/31, mobile: 137/137.
- **README fix.** The endpoint table's authentication column still said "None" for the 39 data endpoints after Task 3 (a padding mismatch); it now says "Bearer token".

### Task 7: One set of metric formulas (2026-12-18)

- **Shared formulas.** New `code/backend/app/services/metrics.py` is used by the portfolio, risk and backtest services:
  - 252 trading days, a 0% risk-free rate everywhere, sample standard deviation.
  - Sortino divides by the downside deviation over all days.
  - VaR and CVaR are historical, one-day, 95%.
  - Max drawdown is a positive fraction on every endpoint; the apps show it with a minus sign.
  - Beta and alpha are measured against SPY.
  - A metric that cannot be measured is `null` (shown as N/A), never a default such as 0 or a beta of 1.
- **Risk page measured, not assumed.** VaR, CVaR, volatility, beta and correlation came from hard-coded per-stock betas, volatilities and correlations. CVaR was the 99% VaR, Sortino was Sharpe × √2, and max drawdown was the worst open loss. All of them now come from a year of daily closes of the current holdings. That is the same curve the Portfolio page uses for its 1Y figures, so the two pages agree (tested). The correlation matrix uses measured return correlations.
- **Portfolio metrics.** Beta (0.88) and alpha were fixed numbers; they are now measured against SPY. The portfolio's `winRate` (share of up days) is gone.
- **Backtest trades are round trips.** `totalTrades` counted days on which equity changed; it now counts completed round trips (a buy and the sell that closes it). `winRate`, `profitFactor`, `avgWin` and `avgLoss` are computed over those trips, after costs, instead of over daily returns. `rl_agent` rebalances continuously, so it reports these as `null`. Alembic migration `005_nullable_backtest_metrics.py` lets stored backtests keep `null`.
- **Engine date filter.** `BacktestEngine._prepare_data` dropped the start date whenever an end date was also given; both bounds now apply.
- **Unchanged README numbers.** The strategy table and charts were already computed with the engine's real trades, so regenerating them changed only the Sortino values in `docs/assets/charts/data/metrics.json`.
- **Tests.** Known-value tests for every formula in `tests/test_metrics.py`; risk tests rewritten against the synthetic feed, including risk-page and portfolio agreement; round-trip and date-filter regressions in `tests/test_backtest_runner.py`.

### Task 6: Forecaster predict shape (2026-12-18)

- **The bug.** `AdvancedTimeSeriesForecaster.predict` returned the encoder's output for every input time-step, shape `(N, input_seq_length, output_seq_length)`, while training scores only the last step. The `ml_alpha` backtest flattened that into `N × input_seq_length` values and paired them with `N` trading dates. With the default 20-day window, most signals came from the wrong days, and any `ml_alpha` result was meaningless.
- **The fix.** `predict` now returns the last step only, one forecast per window, `(N, output_seq_length)`, matching `train` (`code/ai_models/forecasting/advanced.py`).
- **Tests.** `test_predict_shape` now checks the full shape. A new backend test, `test_ml_alpha_one_prediction_per_test_day`, records what `ml_alpha` gets from `predict` and fails if there is more than one forecast per out-of-sample day.
- **Strategy table.** `ml_alpha` stays "Not yet measured": the strategy now runs correctly, but it trains on synthetic prices only, so it has no real-price result yet.

### Task 5: Paper trading updates the portfolio (2026-12-18)

Simulation only: no broker is connected and no real order is sent.

- **Fills move money.** A BUY spends cash and opens a position, or adds to one at the average cost. A SELL needs the shares (no short selling), adds the proceeds to cash and records realised P&L; selling everything closes the position. Closing a position from the Portfolio page now credits the sale to cash at the latest price; before, it only marked the position closed.
- **MARKET orders** fill at the latest feed price plus 0.05% slippage against the trader. Without a feed they use the price sent with the order; with neither, the order is refused (400) instead of being "filled" with no price.
- **LIMIT and STOP orders fill.** They used to stay pending forever. Now a BUY LIMIT fills at or below its limit, a SELL LIMIT at or above it, a BUY STOP at or above its stop and a SELL STOP at or below it, at the latest price. They are checked when placed and whenever the portfolio or the order list is read. An order that triggers but can no longer be paid for becomes `rejected`.
- **Refusals are clear.** Not enough cash or shares, or a LIMIT/STOP order without a price, returns 400 with the reason.
- **Tests.** Fills, average cost, realised P&L, refusals and all eight LIMIT/STOP trigger cases in `tests/test_trading_service.py` (with a fake price feed); buy, sell, close and refusal through the API in `tests/test_user_portfolios.py`.

### Task 4: One portfolio per user, stored cash, feed prices (2026-12-18)

- **Per-user portfolios.** A new `portfolios` table (Alembic migration `004_add_portfolios.py`) holds each user's cash and starting capital. A user's portfolio is created on their first request: $100,000 of paper cash and no positions. The demo user keeps the seeded demo portfolio (`port-001`), now named "Demo portfolio (seeded demo data)".
- **No cross-user access.** Portfolio, position, risk and order endpoints use the caller's portfolio. Another user's portfolio ID, position or order returns 404.
- **Stored cash.** The constant 25,430.50 is gone from the service; it is now the seeded demo portfolio's stored balance.
- **Feed prices.** Portfolio reads revalue open positions at the latest market data price and save it. Responses carry `priceSource` (for example `yahoo_finance (delayed)`, `synthetic (synthetic)`, or `stored` when the feed failed) and `pricesAsOf`. Daily P&L now uses each holding's previous close instead of 4% of unrealised P&L; it is `null` (shown as N/A on web and mobile) when a previous close is missing.
- **Equity curve from prices.** `/portfolio/performance` used a sine-wave curve. It now values the current holdings at each past daily close, plus current cash, and says so in a `basis` field. With no price history it returns an empty curve marked "Not yet measured". `totalReturn` is measured against the portfolio's starting capital. Beta and alpha are still fixed values (Task 7).
- **Tests.** `tests/test_user_portfolios.py` (separate portfolios, 404 across users, per-user orders, demo portfolio) and new cases in `tests/test_portfolio_service.py` (feed revaluation, the equity curve against synthetic closes, unknown daily P&L).

### Task 3: Sign-in required, accounts in the database (2026-12-18)

- **Every data endpoint now needs a token.** All `/api/v1/*` routers and their unversioned aliases depend on `get_current_user`; only `/health` and `/api/auth/*` stay open. Before this, anyone who could reach the API could place orders, close positions or delete strategies.
- **Accounts are stored in the database** (`users` table, model `db/models/user.py`, Alembic migration `003_add_users.py`) instead of an in-memory dict, so they survive restarts and work with several server processes.
- **Demo sign-in is real.** The web app's "Continue with a demo account" used to make up a local token. It now calls a new development-only `POST /api/auth/demo`, which signs in as a shared demo user with a random, unknown password; the endpoint returns 404 in production and staging. The offline demo session is kept for when no backend is reachable.
- **Expired sessions end cleanly.** The web app signs out and returns to sign-in when the API rejects its token; the mobile app already did this.
- **Tests.** `tests/test_auth.py` replaces `test_auth.py` and `test_authentication.py`: accounts in the database, forged and expired tokens, the demo endpoint, 401 on data endpoints, and a check that every endpoint in the OpenAPI schema outside auth and health is protected. Other API tests run as a signed-in test user (`conftest.py`).

### Task 2: Data-driven documentation (2026-12-18)

The README now describes the project from verified sources: code, the OpenAPI schema, test runs and real market data.

- **New README sections:** [Project Status](#project-status), a [feature maturity matrix](#feature-maturity-matrix) with the source file behind every row, a [technology table](#where-each-technology-is-used) saying where each library is used, [Market Data Providers](#market-data-providers), [Strategy Comparison](#strategy-comparison), [Charts](#charts), an [endpoint reference](#endpoint-reference) with each endpoint's authentication requirement, and a [Roadmap](#roadmap). Existing text was kept.
- **Twelve charts from real data** in `docs/assets/charts/`, in one light card style: a backtest report dashboard for each rule-based strategy (headline numbers, equity, drawdown, return distribution, summary table, buy and sell fills), a market overview, risk against return, historical prices, strategy equity curves, strategy versus benchmark, portfolio allocation, drawdown, rolling volatility, a correlation heatmap and monthly returns. They use Yahoo Finance daily adjusted closes for SPY and the ten tracked tickers, 2021-01-04 to 2025-12-31. The only non-market input is the allocation chart's seeded demo portfolio, and it is labelled as such.
- **`scripts/generate_readme_charts.py`** downloads (`--refresh`) or loads the stored dataset, validates it, runs the backtests, writes the charts, `metrics.json`, `strategy_equity.csv` and the README strategy table, and records provenance (provider, library version, retrieval time, tickers, period, SHA-256). It stops with a clear error on missing, invalid or hand-edited data or a failed download. Rebuilding from the stored dataset gives byte-identical files.
- **Backtests on real prices.** New `run_rule_based_on_prices()` in `code/backend/app/services/backtest_runner.py` runs the existing momentum and mean-reversion rules, engine and metrics on a supplied price series, and counts completed round-trip trades. On SPY, both strategies trailed buy-and-hold over the period (+38.1% and +18.3% against +98.1%).
- **Tests.** 15 new backend tests: the real-price backtest path, data validation, checksum protection, and `--check`, which fails if the README table no longer matches the data and code.
- **Fixed:** the Task 1 README edit had overwritten the commands in the Testing table with test counts; restored.
- **Found, not fixed (later tasks):** the seeded strategy cards show hard-coded performance figures (Task 8); `BacktestEngine` drops the start-date filter when an end date is also given, which affects `ml_alpha` (Task 7, since fixed); the API's `totalTrades` counts days on which equity changed, not trades (Task 7, since fixed).

### Task 1: Real, clearly labelled market data from Yahoo Finance (2026-12-18)

Yahoo Finance through `yfinance` provides daily and intraday history and delayed quotes for free, with no API key. It was already in `requirements.txt` but its data almost never reached the app.

- **History bug fixed.** `GET /market-data/history/{ticker}?days=N` asked Yahoo for N calendar days, received about 0.69 × N trading-day bars, and then discarded them for synthetic data because it expected exactly N bars. It now returns every trading day in the window (`days=30` gives about 21 bars). Three tests that asserted exactly 30 bars were corrected.
- **Real quotes.** Quotes now use the latest Yahoo session's open, high, low, close and volume, plus `previousClose`, `change` and `changePercent` versus the previous close. They used to take only the last price and derive open, high and low as fixed percentages of it, and volume was always synthetic. `bid` and `ask` are now `null`, because free providers have no order book; they used to be invented.
- **Every response names its source.** Quotes and bars carry `source` (`yahoo_finance`, `polygon` or `synthetic`) and `dataType` (`delayed`, `end_of_day` or `synthetic`). History responses also set `X-Data-Source` and `X-Data-Type` headers. Delayed data is never called real-time.
- **Failure handling.** Quotes are cached for 60 s and daily history for 15 min, to stay inside Yahoo's informal rate limits. Each call has a timeout. After an error Yahoo is skipped for 60 s, or 5 min after a rate-limit response, and the app falls back to labelled synthetic data. Rows with missing or invalid prices are dropped. Unknown tickers return 404, invalid intervals and windows return 422, and intraday history is never synthesised (503 instead).
- **New setting `MARKET_DATA_SOURCE`** (`auto`, `yahoo` or `synthetic`) and a new endpoint `GET /api/v1/market-data/status` that reports the active provider and its health. See [docs/CONFIGURATION.md](docs/CONFIGURATION.md) and [docs/API.md](docs/API.md).
- **Web app.** The hard-coded "Live market data" header label and "Markets open" dashboard badge are replaced by a badge showing the actual source, for example "Delayed · Yahoo Finance" or "Synthetic demo data". The Market data page shows real day change, "—" for bid and ask, whole-number volumes, and the source and session date under the table and chart.
- **Mobile app.** The Market Data screen shows real day change and the data source.
- **Tests.** 24 new backend tests (the Yahoo path against a fake provider: fallback, cool-down, rate limits, caching, unknown tickers, data cleaning, interval limits), 7 web tests and 6 mobile tests. The backend test suite no longer touches the network.
- **Not changed yet.** Portfolio positions, risk metrics and backtests still use seeded or synthetic prices; for example the dashboard shows AAPL at its seeded $175.50 while Yahoo reports $328.73. Those are later tasks.

### Task 0: Working test environment and baseline (2026-12-18)

- Got all four test suites running locally and recorded the results in [Test baseline](#test-baseline).
- Capped Keras below 3.16 in `code/backend/requirements.txt`. Keras 3.16 needs NumPy 2, but the project pins NumPy below 2 for TensorFlow 2.16, so saving a Keras model failed with `ValueError: NoneType copy mode not allowed`. This fixed the two failing model save/load tests. The Dockerfiles and CI install from the same file, so they pick up the cap too.
- Stopped tracking `code/backend/test_api.db`, a temporary database the backend test suite creates and deletes on every run. It had been committed by mistake, so every test run showed it as deleted. It is now in `.gitignore`, along with the local dev database `code/backend/alphamind.db`.
- With PyTorch installed, the RL agent backtest (`POST /api/v1/backtest/` for an `rl_agent` strategy) runs instead of returning HTTP 500.

## Contributing

See [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md).

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
