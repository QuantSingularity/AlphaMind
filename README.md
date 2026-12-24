# AlphaMind

[![CI/CD Status](https://img.shields.io/github/actions/workflow/status/quantsingularity/AlphaMind/cicd.yml?branch=main&label=CI%2FCD&logo=github)](https://github.com/quantsingularity/AlphaMind/actions/workflows/cicd.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Node 20+](https://img.shields.io/badge/Node-20%2B-339933?logo=nodedotjs&logoColor=white)

AlphaMind is a full-stack quantitative trading platform with a FastAPI backend, a React web dashboard and a React Native (Expo) mobile app. It also includes a research library covering forecasting, reinforcement learning, generative models, risk and execution analytics.

<div align="center">
  <img src="docs/images/homepage.webp" alt="AlphaMind home page" width="100%">
</div>

## Table of Contents

- [Overview](#overview)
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
- [Contributing](#contributing)
- [License](#license)

## Overview

AlphaMind is a working prototype, not a production trading system.

| Topic            | Summary                                                                                                      |
| :--------------- | :----------------------------------------------------------------------------------------------------------- |
| Application tier | FastAPI backend with web and mobile clients, database accounts and one paper portfolio per user              |
| Research tier    | ML and quant modules in `code/ai_models` and `code/backend`, used by the `rl_agent` and `ml_alpha` backtests |
| Data             | Delayed Yahoo Finance data, with a labelled synthetic fallback so it runs with no external accounts          |
| Trading          | Simulated; no live broker connection                                                                         |
| Not yet live     | Alternative-data feeds (satellite, filings, sentiment)                                                       |

See the [feature maturity matrix](#feature-maturity-matrix) for detail and the [roadmap](#roadmap) for remaining work.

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

| Design choice            | Effect                           |
| :----------------------- | :------------------------------- |
| Tiers, not microservices | Clear and simple boundaries      |
| Frontends                | Own presentation                 |
| Backend                  | Owns the data contracts          |
| Contract tests           | Pin every field the clients read |

See [docs/architecture.md](docs/architecture.md) for detail.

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

Status: **Working** (does what it says), **Partial** (works with gaps).

| Feature                 | Status  | What works today                          | Still missing                     |
| :---------------------- | :-----: | :---------------------------------------- | :-------------------------------- |
| **Market data**         | Working | Delayed quotes and history with fallback  | No bid or ask prices              |
| **Authentication**      | Working | Token sign-in, logout and login limits    | Cookie-based web sessions         |
| **User accounts**       | Working | Database accounts with hashed passwords   | Roles and password reset          |
| **Portfolio**           | Working | One paper portfolio and cash per user     | Trade-based equity history        |
| **Trading**             | Working | Paper market, limit and stop orders       | Live broker connection            |
| **Rule backtests**      | Working | Momentum and mean reversion on real data  | Intraday price bars               |
| **`rl_agent` backtest** | Working | DDPG agent tested on held-out prices      | Macro inputs and PPO              |
| **`ml_alpha` backtest** | Working | Transformer forecasts on held-out prices  | Reproducible training             |
| **Strategy cards**      | Working | Private strategies with run history       | Walk-forward testing              |
| **Risk metrics**        | Working | Measured risk and stress scenarios        | Counterparty risk                 |
| **Research papers**     | Working | Published papers linked to the code       | None                              |
| **Alternative data**    | Partial | Modules listed as `not_connected`         | Live data providers               |
| **Web dashboard**       | Working | All screens, with real-price charts       | Automatic chart data refresh      |
| **Mobile app**          | Working | Web feature areas, including Strategy Lab | Notifications and profile editing |
| **Research library**    | Partial | Risk, execution and analytics modules     | API integration and cleanup       |
| **README charts**       | Working | Reproducible charts from stored data      | Model strategies in the table     |

<details>
<summary>Source files behind each feature</summary>

| Feature             | Source files                                                                                                                                                                                                                             |
| :------------------ | :--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Market data         | [`market_data_service.py`](code/backend/app/services/market_data_service.py)<br>[`test_market_data_service.py`](code/backend/tests/test_market_data_service.py)                                                                          |
| Authentication      | [`authentication.py`](code/backend/infrastructure/auth/authentication.py)<br>[`dependencies/__init__.py`](code/backend/app/api/dependencies/__init__.py)<br>[`test_auth.py`](code/backend/tests/test_auth.py)                            |
| User accounts       | [`user.py`](code/backend/db/models/user.py)<br>[`user_repository.py`](code/backend/db/repositories/user_repository.py)                                                                                                                   |
| Portfolio           | [`portfolio_service.py`](code/backend/app/services/portfolio_service.py)<br>[`portfolio_repository.py`](code/backend/db/repositories/portfolio_repository.py)<br>[`test_user_portfolios.py`](code/backend/tests/test_user_portfolios.py) |
| Trading             | [`trading_service.py`](code/backend/app/services/trading_service.py)<br>[`test_trading_service.py`](code/backend/tests/test_trading_service.py)                                                                                          |
| Rule backtests      | [`backtest_runner.py`](code/backend/app/services/backtest_runner.py)<br>[`backtest_prices.py`](code/backend/app/services/backtest_prices.py)                                                                                             |
| `rl_agent` backtest | [`backtest_runner.py`](code/backend/app/services/backtest_runner.py)                                                                                                                                                                     |
| `ml_alpha` backtest | [`backtest_runner.py`](code/backend/app/services/backtest_runner.py)                                                                                                                                                                     |
| Strategy cards      | [`strategy_service.py`](code/backend/app/services/strategy_service.py)                                                                                                                                                                   |
| Risk metrics        | [`risk_service.py`](code/backend/app/services/risk_service.py)<br>[`metrics.py`](code/backend/app/services/metrics.py)<br>[`test_metrics.py`](code/backend/tests/test_metrics.py)                                                        |
| Research papers     | [`research.py`](code/backend/app/api/v1/routers/research.py)                                                                                                                                                                             |
| Alternative data    | [`alternative_data.py`](code/backend/app/api/v1/routers/alternative_data.py)                                                                                                                                                             |
| Web dashboard       | [`src`](web-frontend/src)<br>[`ResearchResults.tsx`](web-frontend/src/components/ResearchResults.tsx)                                                                                                                                    |
| Mobile app          | [`mobile-frontend`](mobile-frontend)                                                                                                                                                                                                     |
| Research library    | [`risk`](code/backend/risk)<br>[`execution`](code/backend/execution)<br>[`analytics`](code/backend/analytics)<br>[`connectors`](code/backend/market_data/connectors)                                                                     |
| README charts       | [`generate_readme_charts.py`](scripts/generate_readme_charts.py)<br>[`test_readme_charts.py`](code/backend/tests/test_readme_charts.py)                                                                                                  |

</details>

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
| Auth            | bcrypt, PyJWT                                                                                        |
| Data layer      | SQLAlchemy 2, Alembic, SQLite (dev), MySQL and PostgreSQL (async drivers)                            |
| ML and quant    | PyTorch, TensorFlow, scikit-learn, Gymnasium, Stable-Baselines3, PyMC, QuantLib, NumPy, pandas, Dask |
| Market data     | yfinance (Yahoo Finance), optional Polygon connector                                                 |
| Web frontend    | React 19, TypeScript, Vite 7, Tailwind CSS, React Router, TanStack Query, axios, Recharts            |
| Mobile frontend | React Native, Expo, React Navigation, Redux Toolkit, React Native Paper, axios                       |
| Infrastructure  | Docker, Docker Compose, Kubernetes, Terraform, Ansible                                               |
| CI/CD           | GitHub Actions                                                                                       |
| Testing         | pytest (backend and AI models), Vitest (web), Jest (mobile)                                          |

<details>
<summary>Where each technology is used</summary>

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

</details>

## Market Data Providers

| Provider             | Data                | Used when      | Cost    | Limitation            |
| :------------------- | :------------------ | :------------- | :------ | :-------------------- |
| **Yahoo Finance**    | Quotes and history  | By default     | Free    | Delayed, rate limited |
| **Polygon**          | Previous-day quotes | Yahoo fails    | API key | No history            |
| **Synthetic**        | Generated prices    | All else fails | Free    | Not real data         |
| **Other connectors** | Varies              | Not connected  | Varies  | Not verified          |

- **Yahoo Finance:** uses `yfinance` for daily, hourly and 5-minute history, plus README chart data. No bid or ask; adjusted history can change.
- **Polygon:** requires `POLYGON_API_KEY`.
- **Synthetic:** also available on request. Always labelled `synthetic`.
- **Others:** Alpha Vantage, Bloomberg, FRED and IEX Cloud (stubs), plus Intrinio, Quandl, Refinitiv and Tiingo.

See [configuration](docs/CONFIGURATION.md) and [API](docs/API.md) docs for details.

## Strategy Comparison

Rule-based strategies backtested on daily SPY prices with the app's own engine.

| Setting           | Value                          |
| :---------------- | :----------------------------- |
| Starting capital  | $100,000                       |
| Costs per trade   | 0.1% commission, 1 bp slippage |
| Position          | Fully in SPY or in cash        |
| Signals and fills | Daily close                    |
| Sharpe ratio      | Annualised, 0% risk-free rate  |
| Completed trade   | One buy and one sell           |

These are historical simulations with untuned parameters, not real trading results or predictions. The results table below is generated by `scripts/generate_readme_charts.py`.

<!-- generated:strategy-table:start -->

| Strategy                     | Backtest period                                                                                                   | Total return | Sharpe ratio | Maximum drawdown |    Completed trades |
| :--------------------------- | :---------------------------------------------------------------------------------------------------------------- | -----------: | -----------: | ---------------: | ------------------: |
| Buy and hold SPY (benchmark) | 2021-01-04 to 2025-12-31, SPY daily                                                                               |       +98.1% |         0.89 |           -24.5% | 0 (held throughout) |
| Momentum                     | 2021-01-04 to 2025-12-31, SPY daily                                                                               |       +38.1% |         0.65 |           -22.7% |        15 (+1 open) |
| Mean reversion               | 2021-01-04 to 2025-12-31, SPY daily                                                                               |       +18.3% |         0.33 |           -18.1% |                  26 |
| RL agent (`rl_agent`)        | Not yet measured: uses a separate held-out evaluation window and multi-stock benchmark                            |          N/A |          N/A |              N/A |                 N/A |
| ML alpha (`ml_alpha`)        | Not yet measured: runs on real prices in the app, but training is random, so it is not in this reproducible table |          N/A |          N/A |              N/A |                 N/A |

<!-- generated:strategy-table:end -->

The fixed SPY table excludes the model strategies. See the [separate DDPG sensitivity check](docs/BACKTEST_RESULTS.md#ddpg-sensitivity-check-20-december-2026) for the held-out results.

## Charts

Every chart is drawn from real observations. Unless stated otherwise:

| Data      | Detail                                            |
| :-------- | :------------------------------------------------ |
| Source    | Yahoo Finance via `yfinance`, free and unofficial |
| Prices    | Daily closes, split and dividend adjusted         |
| Tickers   | SPY and the ten tracked tickers                   |
| Period    | 2021-01-04 to 2025-12-31 (1,255 trading days)     |
| Retrieved | 2026-12-18                                        |
| Freshness | End of day, not real-time                         |

| What                                                | Where                                                                                      |
| :-------------------------------------------------- | :----------------------------------------------------------------------------------------- |
| Price dataset (adjusted closes)                     | [docs/assets/charts/data/prices_close.csv](docs/assets/charts/data/prices_close.csv)       |
| Provider, retrieval time, tickers, period, checksum | [docs/assets/charts/data/provenance.json](docs/assets/charts/data/provenance.json)         |
| Strategy metrics and demo allocation                | [docs/assets/charts/data/metrics.json](docs/assets/charts/data/metrics.json)               |
| Daily strategy equity                               | [docs/assets/charts/data/strategy_equity.csv](docs/assets/charts/data/strategy_equity.csv) |
| Generator                                           | [scripts/generate_readme_charts.py](scripts/generate_readme_charts.py)                     |

To regenerate, run from the repository root with the backend requirements installed:

| Command                                              | Action                                |
| :--------------------------------------------------- | :------------------------------------ |
| `python scripts/generate_readme_charts.py`           | Rebuild from the stored dataset       |
| `python scripts/generate_readme_charts.py --refresh` | Download the data again, then rebuild |
| `python scripts/generate_readme_charts.py --check`   | Verify data and table; writes nothing |

The script validates the data before using it (no missing values, duplicate or out-of-order dates, gaps longer than six days, or non-positive prices) and stops with an error instead of filling anything in. Rebuilding from the stored dataset produces identical files. A `--refresh` can shift values slightly, because Yahoo revises adjusted history after dividends and splits.

### Backtest report: momentum on SPY

<img src="docs/assets/charts/backtest-dashboard-momentum.svg" alt="Backtest report for the momentum strategy on SPY: headline numbers, log-scale equity curve against buy and hold, drawdown, daily return distribution, a summary table, and buy and sell fills over the last 12 months." width="100%">

The app's momentum strategy on real SPY prices: headline numbers, equity against buy and hold, drawdown, daily return distribution, a summary table, and the last 12 months of positions with every buy and sell fill. The mean reversion report is under More charts.

### Strategy equity curves

<img src="docs/assets/charts/strategy-equity.svg" alt="Portfolio value of buy-and-hold SPY, momentum and mean reversion from $100,000 in 2021 to about $198k, $138k and $118k at the end of 2025." width="100%">

Portfolio value in USD of each strategy in the table above.

<details>
<summary>More charts: market, risk, drawdown, volatility, correlation and monthly returns</summary>

### Market overview

<img src="docs/assets/charts/market-overview.svg" alt="Grid of the 11 tickers with latest close, five-year and one-year change and a weekly price line for each." width="100%">

Latest close, five-year and one-year change, and weekly closes for SPY and the ten tracked tickers.

### Risk and return by ticker

<img src="docs/assets/charts/risk-return.svg" alt="Scatter of annualised return against annualised volatility for each ticker, with a dashed line marking SPY's return per unit of risk. NVDA has the highest return; TSLA and AMZN sit well below the line." width="100%">

Annualised return (CAGR) against annualised volatility, 2021 to 2025. Points above the dashed line earned more per unit of risk than SPY.

### Historical prices

<img src="docs/assets/charts/historical-prices.svg" alt="Growth of $100 in SPY, AAPL, NVDA and JPM from 2021 to 2025 on a log scale. NVDA ends near $1,426, JPM $291, AAPL $216 and SPY $198." width="100%">

Adjusted daily closes indexed to 100 on 2021-01-04, log scale.

### Strategy versus benchmark

<img src="docs/assets/charts/strategy-vs-benchmark.svg" alt="Momentum and mean reversion relative to buy-and-hold SPY; both fall behind, ending about 30% and 40% below the benchmark." width="100%">

Each strategy's value divided by the benchmark's, minus one. Below 0% means behind buy and hold.

### Portfolio allocation

<img src="docs/assets/charts/portfolio-allocation.svg" alt="Seeded demo portfolio allocation by ticker, computed three ways: the stored weight field, seed prices, and Yahoo closes on 2025-12-31. Seed prices and real closes agree (GOOGL 52% and 57%); the stored weight field (GOOGL 19%) does not." width="100%">

The **seeded demo portfolio** from `code/backend/app/main.py`, not a real account. The seed's prices are split-adjusted (GOOGL 20:1 and TSLA 3:1, both 2022), so allocation by seed prices and by real closes now agree; the stored `weight` field is an old seeded label that disagrees, and the app computes weights from prices instead.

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

### Backtest report: mean reversion on SPY

<img src="docs/assets/charts/backtest-dashboard-mean-reversion.svg" alt="Backtest report for the mean-reversion strategy on SPY, in the same layout as the momentum report." width="100%">

</details>

## Installation and Setup

| Prerequisite | Version    | Note                              |
| :----------- | :--------- | :-------------------------------- |
| Python       | 3.10+      | Backend and research code         |
| Node.js      | 20+        | Web needs 20.19 or newer (Vite 7) |
| Docker       | Any recent | Optional                          |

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

| Service     | Run from          | Command          | Access                        |
| :---------- | :---------------- | :--------------- | :---------------------------- |
| **Backend** | `code/backend`    | `python -m main` | `http://localhost:8000`       |
| **Web**     | `web-frontend`    | `npm run dev`    | `http://localhost:3000`       |
| **Mobile**  | `mobile-frontend` | `npm start`      | `w` web, `a` Android, `i` iOS |

Activate the virtual environment before starting the backend. The web app proxies `/api` to port 8000.

The mobile app picks its API address automatically. Set `EXPO_PUBLIC_API_BASE_URL` to override it.

| Mobile platform  | API address                  |
| :--------------- | :--------------------------- |
| Web              | Host the app was opened from |
| Android emulator | `10.0.2.2:8000`              |
| Other            | `localhost:8000`             |

For a fuller local environment, Docker Compose starts the API with PostgreSQL, Redis and Kafka:

```bash
cd code/backend
docker compose up --build
```

See [docs/USAGE.md](docs/USAGE.md) and [docs/CONFIGURATION.md](docs/CONFIGURATION.md).

## API Surface

| Resource     | Address                 |
| :----------- | :---------------------- |
| Base URL     | `http://localhost:8000` |
| Swagger docs | `/docs`                 |
| ReDoc        | `/redoc`                |

| Group            | Prefix                     | Endpoints                                                                                                                                                         |
| :--------------- | :------------------------- | :---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Health           | `/health`, `/`             | Liveness check                                                                                                                                                    |
| Auth             | `/api/auth`                | `register`, `login`, `logout`, `refresh`, `profile`, `demo`                                                                                                       |
| Portfolio        | `/api/v1/portfolio`        | Summary, `holdings`, `performance`, `positions`, `positions/{id}`, `positions/{id}/close`                                                                         |
| Strategies       | `/api/v1/strategies`       | List, create, detail, update, delete, `{id}/activate`, `{id}/deactivate`, `backtest`, `backtests/{id}`, `{id}/backtests`, `{id}/performance`, `{id}/equity-curve` |
| Risk             | `/api/v1/risk`             | `metrics`, `stress-scenarios`, `correlation-matrix`, `radar`                                                                                                      |
| Backtest         | `/api/v1/backtest`         | Run a backtest (POST), `compare`, list results for `{strategy_id}`                                                                                                |
| Market data      | `/api/v1/market-data`      | `status`, `quotes`, `batch-quotes`, `quote/{ticker}`, `history/{ticker}`, `historical/{ticker}`                                                                   |
| Trading          | `/api/v1/trading`          | `orders` (GET, POST), `orders/{id}` (GET, DELETE)                                                                                                                 |
| Research         | `/api/v1/research`         | `papers`, `papers/{id}`                                                                                                                                           |
| Alternative data | `/api/v1/alternative-data` | `sources`, `sources/{id}`                                                                                                                                         |

Unversioned aliases such as `/api/portfolio` exist for every group except trading. Full request and response shapes are in [docs/API.md](docs/API.md).

### Endpoint reference

Taken from the app's OpenAPI schema. Except the public research endpoints, every data endpoint needs `Authorization: Bearer <token>` from `/api/auth/login`, `/api/auth/register` or, in development, `/api/auth/demo`; without one it returns 401. A test fails if a new endpoint is added without this check.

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
| POST   | `/api/auth/logout`                                | Log out and revoke the token                  | Optional       |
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

These counts predate the latest web and mobile features, so current totals are higher.

| Environment     | Value                                             |
| :-------------- | :------------------------------------------------ |
| Measured        | 2026-12-18, locally                               |
| Runtimes        | Python 3.12.3, Node 26.15                         |
| ML libraries    | PyTorch 2.16 (CPU), TensorFlow 2.16.2, Keras 3.15 |
| Other libraries | Gymnasium, Stable-Baselines3, yfinance 0.2.66     |
| Network         | Backend tests run offline on synthetic data       |

| Suite     | Total | Passed | Failed | Skipped | Notes                                                          |
| :-------- | ----: | -----: | -----: | ------: | :------------------------------------------------------------- |
| Backend   |   512 |    511 |      0 |       1 | Without the ML libraries, 11 tests fail or cannot be collected |
| AI models |   154 |    154 |      0 |       0 |                                                                |
| Web       |    35 |     35 |      0 |       0 |                                                                |
| Mobile    |   137 |    137 |      0 |       0 | Run `npm ci` first                                             |

## CI/CD Pipeline

| Setting          | Value                                                 |
| :--------------- | :---------------------------------------------------- |
| Workflow         | `.github/workflows/cicd.yml`                          |
| Triggers         | Push and pull request to `main` and `develop`; manual |
| Order            | Code quality first, then seven jobs in parallel       |
| Coverage reports | Kept for 30 days                                      |
| Build artifacts  | Kept for 7 days                                       |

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

Each job is described step by step in [.github/readme/README.md](.github/readme/README.md).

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

| Area               | Status  | Planned work                                 | Current state                                 |
| :----------------- | :-----: | :------------------------------------------- | :-------------------------------------------- |
| **Models**         | Partial | Make Transformer training runs reproducible. | Only the DDPG agent runs with a fixed seed.   |
| **Backtesting**    | Partial | Allow custom trading costs on single runs.   | Only the SPY comparison accepts custom costs. |
| **Backtesting**    | Pending | Add walk-forward testing with retraining.    | Single runs do not yet use rolling windows.   |
| **Data**           | Blocked | Connect live feeds for alternative data.     | Provider accounts and API keys are needed.    |
| **Security**       | Pending | Move web sign-in tokens to secure cookies.   | Tokens are still held in browser storage.     |
| **Accounts**       | Pending | Let users edit their profile display name.   | The API has no profile update endpoint yet.   |
| **Accounts**       | Pending | Add a notification service for user alerts.  | No email or push alerts are sent at present.  |
| **Web app**        | Partial | Complete a full light-theme visual redesign. | Contrast, type and motion fixes are in place. |
| **Infrastructure** | Pending | Validate the new nginx security headers.     | The configs have not been tested with nginx.  |
| **Risk**           | Blocked | Measure counterparty risk for live trading.  | A broker connection is needed for this work.  |

| Status  | Meaning                  |
| :------ | :----------------------- |
| Partial | Some of the work is done |
| Pending | Not started              |
| Blocked | Needs an outside service |

## Contributing

See [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md).

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
