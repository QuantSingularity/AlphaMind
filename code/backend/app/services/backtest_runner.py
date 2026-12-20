"""
Backtest execution engine.

Bridges the API layer to real simulation logic backed by ai_models and
backend.market_data.backtesting.BacktestEngine. Two live endpoints use this:

    POST /api/v1/backtest/            (app/api/v1/routers/backtest.py)
        The endpoint the web/mobile frontends actually call. Previously
        this returned entirely canned numbers from a hardcoded per-strategy
        lookup table - no simulation of any kind ran. Uses run_backtest_detailed.

    POST /api/v1/strategies/backtest  (app/api/v1/routers/strategies.py)
        A separate, DB-backed async "submit and poll" flow. Previously
        StrategyService.create_backtest only ever wrote a "pending" row -
        its own docstring said a background worker "should pick this
        up... (not yet wired to a live execution engine)", but no such
        worker existed. Uses the simpler run_backtest.

Neither endpoint, nor anything else in the backend, imported ai_models
before this module existed - grep the codebase for "from ai_models" and
this file is the only hit outside ai_models/ itself.

Dispatches by Strategy.strategy_type (see db/models/strategy.py):

    rl_agent        Trains an ai_models.agents RL agent (DDPG by default,
                     PPO if requested and stable-baselines3 is installed)
                     against ai_models.environments.TradingEnvironment,
                     then evaluates it to build an equity curve.
    ml_alpha         Trains ai_models.forecasting.AdvancedTimeSeriesForecaster
                     on a synthetic price series and trades its predicted-
                     return signal through backend.market_data.backtesting.
    momentum         Simple N-day-momentum rule, via the same BacktestEngine.
    mean_reversion   Simple z-score mean-reversion rule, ditto.

All synthetic-data paths are seeded by (symbol, start_date, end_date) so a
backtest is reproducible given the same inputs.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, TypedDict

import threading
import numpy as np

import pandas as pd
from app.services import metrics
from app.services.synthetic_market_data import generate_ohlcv
from backend.market_data.backtesting import (
    BacktestEngine,
    BacktestOrder,
    OrderSide,
    Portfolio,
)

logger = logging.getLogger(__name__)
_INIT_LOCK = threading.Lock()

_TRADING_DAYS_PER_YEAR = 252


class Trajectory(TypedDict):
    """A day-by-day equity path, the common currency every strategy
    handler below produces and every metric is derived from."""

    dates: List[str]  # length N+1; dates[0] is the start date
    equity: List[float]  # length N+1; equity[0] == initial_capital
    benchmark: List[float]  # length N+1; buy-and-hold reference, same scale
    trade_flags: List[bool]  # length N+1; True on days a trade executed
    # Return of each completed round trip (buy, then the sell that closes
    # it), after costs; None when the strategy has no discrete trades.
    trade_returns: Optional[List[float]]


def _business_dates(start_date: str, n: int) -> List[str]:
    return [d.strftime("%Y-%m-%d") for d in pd.bdate_range(start=start_date, periods=n)]


# ---------------------------------------------------------------------------
# Strategy handlers - each returns a Trajectory
# ---------------------------------------------------------------------------


def _run_rl_agent_trajectory(
    parameters: Dict[str, Any], initial_capital: float, start_date: str
) -> Trajectory:
    """Train an ai_models RL agent and evaluate it for one episode."""
    from ai_models.config import DDPGConfig, TradingEnvConfig
    from ai_models.environments import TradingEnvironment

    algorithm = str(parameters.get("algorithm", "ddpg")).lower()
    n_assets = int(parameters.get("n_assets", 5))
    # Defaults are deliberately small - this runs synchronously inside an
    # HTTP request (see app/api/v1/routers/backtest.py); a strategy that
    # wants a more thorough (and slower) training run can override these.
    max_steps = int(parameters.get("max_steps", 60))
    episodes = int(parameters.get("episodes", 10))
    transaction_cost = float(parameters.get("transaction_cost", 0.001))
    seed = parameters.get("seed")

    env_config = TradingEnvConfig(
        n_assets=n_assets, max_steps=max_steps, transaction_cost=transaction_cost
    )
    env = TradingEnvironment(env_config)

    from ai_models.agents import DDPGTradingAgent

    agent = None
    if algorithm == "ppo":
        try:
            from ai_models.agents import PPOAgent

            agent = PPOAgent(env)
            agent.learn(total_timesteps=episodes * max_steps)
        except ImportError:
            logger.warning(
                "PPO requested but stable-baselines3 is not installed; "
                "falling back to DDPG"
            )
            algorithm = "ddpg"

    if agent is None:
        agent_config = DDPGConfig(use_cuda=False)
        agent = DDPGTradingAgent(env, config=agent_config)
        agent.train(num_episodes=episodes, max_steps=max_steps)

    # One clean (noise-free) evaluation episode drives the reported equity curve.
    state, _ = env.reset(seed=seed if seed is not None else 0)
    equity = [initial_capital]
    trade_flags = [False]
    prev_weights = env.current_weights.copy()
    t = 0
    done = False
    while not done:
        action = agent.select_action(state, add_noise=False)
        state, reward, done, truncated, _ = env.step(action)
        equity.append(equity[-1] * float(np.exp(reward)))
        trade_flags.append(
            not np.allclose(env.current_weights, prev_weights, atol=1e-3)
        )
        prev_weights = env.current_weights.copy()
        t += 1
        done = done or truncated

    # Equal-weight buy-and-hold of the same simulated assets as a benchmark.
    asset_prices = env.prices[: t + 1]  # shape (t+1, n_assets)
    asset_returns = asset_prices / asset_prices[0]
    benchmark = (initial_capital * asset_returns.mean(axis=1)).tolist()

    return Trajectory(
        dates=_business_dates(start_date, len(equity)),
        equity=equity,
        benchmark=benchmark,
        trade_flags=trade_flags,
        # Continuous rebalancing between assets: no round trips to count.
        trade_returns=None,
    )


def _run_ml_alpha_trajectory(
    parameters: Dict[str, Any],
    symbol: str,
    start_date: str,
    end_date: str,
    initial_capital: float,
    prices: Optional[pd.DataFrame] = None,
) -> Trajectory:
    """Train an ai_models forecaster and trade its directional signal, on
    the given daily prices or, without them, on seeded synthetic prices."""
    from ai_models.config import TransformerConfig
    from ai_models.forecasting import AdvancedTimeSeriesForecaster

    if prices is None:
        prices = generate_ohlcv(
            symbol, start_date, end_date, seed=parameters.get("seed")
        )
    closes = prices["close"].to_numpy(dtype=np.float32)

    input_len = int(parameters.get("input_seq_length", 20))
    output_len = 1  # next-step direction is all we need for a trade signal
    n_features = 1
    min_required = input_len + output_len + 5
    if len(closes) < min_required:
        raise ValueError(
            f"Date range too short for ml_alpha: need at least {min_required} "
            f"trading days, got {len(closes)}"
        )

    returns = np.diff(closes) / closes[:-1]
    X, y = [], []
    for i in range(len(returns) - input_len - output_len + 1):
        X.append(returns[i : i + input_len])
        y.append(returns[i + input_len : i + input_len + output_len])
    X = np.asarray(X, dtype=np.float32).reshape(-1, input_len, n_features)
    y = np.asarray(y, dtype=np.float32)

    split = max(1, int(len(X) * 0.8))
    x_train, y_train = X[:split], y[:split]
    x_test = X[split:]
    if len(x_test) == 0:
        raise ValueError(
            "Date range too short for ml_alpha: no out-of-sample days left "
            "after the 80/20 train/test split"
        )

    config = TransformerConfig(
        input_seq_length=input_len,
        output_seq_length=output_len,
        num_layers=int(parameters.get("num_layers", 2)),
        d_model=int(parameters.get("d_model", 32)),
        num_heads=int(parameters.get("num_heads", 2)),
        dff=int(parameters.get("dff", 64)),
    )
    forecaster = AdvancedTimeSeriesForecaster(config)
    epochs = int(parameters.get("epochs", 5))
    forecaster.train(x_train, y_train, epochs=epochs, batch_size=16)

    # Only trade on the held-out test window - predicting on x_train too
    # would let the strategy "trade" on days the model already memorised.
    predicted_returns = forecaster.predict(x_test).reshape(-1)
    threshold = float(parameters.get("signal_threshold", 0.0))
    signal_dates = prices.index[
        input_len + split : input_len + split + len(predicted_returns)
    ]
    signals = {
        d: ("buy" if r > threshold else "sell" if r < -threshold else "flat")
        for d, r in zip(signal_dates, predicted_returns)
    }

    def strategy_fn(
        bar: Dict[str, Any], portfolio: Portfolio, engine: BacktestEngine
    ) -> None:
        if symbol not in bar:
            return
        signal = signals.get(engine.current_time, "flat")
        position = portfolio.get_position(symbol)
        price = float(bar[symbol]["close"])
        if signal == "buy" and position.quantity <= 0:
            qty = (portfolio.cash * 0.95) / price
            if qty > 0:
                engine.place_order(BacktestOrder(symbol, OrderSide.BUY, qty))
        elif signal == "sell" and position.quantity > 0:
            engine.place_order(BacktestOrder(symbol, OrderSide.SELL, position.quantity))

    engine = BacktestEngine(
        {symbol: prices},
        initial_cash=initial_capital,
        start_date=str(signal_dates[0].date()) if len(signal_dates) else start_date,
        end_date=end_date,
    )
    engine.run(strategy_fn)
    return _trajectory_from_engine(engine, prices, symbol, initial_capital)


def _run_rule_based_trajectory(
    strategy_type: str,
    parameters: Dict[str, Any],
    symbol: str,
    start_date: str,
    end_date: str,
    initial_capital: float,
) -> Trajectory:
    """Simple, real momentum / mean-reversion rules (no ai_models needed)."""
    prices = generate_ohlcv(symbol, start_date, end_date, seed=parameters.get("seed"))
    engine = _run_rule_based_engine(
        strategy_type, parameters, symbol, prices, start_date, end_date, initial_capital
    )
    return _trajectory_from_engine(engine, prices, symbol, initial_capital)


def _run_rule_based_engine(
    strategy_type: str,
    parameters: Dict[str, Any],
    symbol: str,
    prices: pd.DataFrame,
    start_date: str,
    end_date: str,
    initial_capital: float,
    *,
    commission: float = 0.001,
    slippage: float = 0.0001,
    signal_lag: int = 0,
) -> BacktestEngine:
    """Run a momentum / mean-reversion rule over ``prices`` (a frame with a
    DatetimeIndex and at least a ``close`` column) and return the finished
    engine. Signals use each day's close and orders fill at that close."""
    lookback = int(parameters.get("lookback", 20))
    closes = prices["close"]

    if strategy_type == "momentum":
        threshold = float(parameters.get("threshold", 0.02))
        momentum = closes.pct_change(lookback).shift(signal_lag)

        def signal_for(date: Any) -> str:
            m = momentum.get(date)
            if m is None or np.isnan(m):
                return "flat"
            return "buy" if m > threshold else "sell" if m < -threshold else "flat"

    elif strategy_type == "buy_hold":

        def signal_for(date: Any) -> str:
            return "buy"

    elif strategy_type == "trend":
        # Decide at yesterday's close, trade at today's close.
        above = (closes - closes.rolling(lookback).mean()).shift(1)

        def signal_for(date: Any) -> str:
            gap = above.get(date)
            if gap is None or np.isnan(gap):
                return "flat"
            return "buy" if gap > 0 else "sell"

    else:  # mean_reversion
        z_threshold = float(parameters.get("z_threshold", 1.0))
        rolling_mean = closes.rolling(lookback).mean()
        rolling_std = closes.rolling(lookback).std()
        zscore = ((closes - rolling_mean) / rolling_std.replace(0, np.nan)).shift(
            signal_lag
        )

        def signal_for(date: Any) -> str:
            z = zscore.get(date)
            if z is None or np.isnan(z):
                return "flat"
            # Price far below its rolling mean -> expect reversion upward.
            return "buy" if z < -z_threshold else "sell" if z > z_threshold else "flat"

    def strategy_fn(
        bar: Dict[str, Any], portfolio: Portfolio, engine: BacktestEngine
    ) -> None:
        if symbol not in bar:
            return
        signal = signal_for(engine.current_time)
        position = portfolio.get_position(symbol)
        price = float(bar[symbol]["close"])
        if signal == "buy" and position.quantity <= 0:
            qty = (portfolio.cash * 0.95) / price
            if strategy_type == "buy_hold":
                qty = (
                    portfolio.cash
                    / (price * (1 + commission) * (1 + slippage))
                    * (1 - 1e-10)
                )
            if qty > 0:
                engine.place_order(BacktestOrder(symbol, OrderSide.BUY, qty))
        elif signal == "sell" and position.quantity > 0:
            engine.place_order(BacktestOrder(symbol, OrderSide.SELL, position.quantity))

    engine = BacktestEngine(
        {symbol: prices},
        initial_cash=initial_capital,
        start_date=start_date,
        end_date=end_date,
        commission_rate=commission,
        slippage_params={"value": slippage},
    )
    engine.run(strategy_fn)
    return engine


def _completed_round_trips(engine: BacktestEngine) -> int:
    """Long-only rules: every filled SELL closes a position, so it ends one
    completed (round-trip) trade. A position still open at the end is not
    counted."""
    return sum(1 for o in engine.filled_orders if o.side == OrderSide.SELL)


def _round_trip_returns(engine: BacktestEngine) -> List[float]:
    """Return of each completed round trip, after commission: the sale
    proceeds over the average cost of the shares sold, minus 1."""
    cost: Dict[str, float] = {}
    qty: Dict[str, float] = {}
    out: List[float] = []
    for o in engine.filled_orders:
        q, p = float(o.filled_quantity or o.quantity), float(o.filled_price)
        c = float(getattr(o, "commission", 0.0) or 0.0)
        if o.side == OrderSide.BUY:
            cost[o.symbol] = cost.get(o.symbol, 0.0) + q * p + c
            qty[o.symbol] = qty.get(o.symbol, 0.0) + q
        elif qty.get(o.symbol, 0.0) > 0:
            basis = cost[o.symbol] / qty[o.symbol] * q
            out.append((q * p - c) / basis - 1 if basis else 0.0)
            cost[o.symbol] -= basis
            qty[o.symbol] -= q
    return out


def run_rule_based_on_prices(
    strategy_type: str,
    parameters: Dict[str, Any],
    prices: pd.DataFrame,
    initial_capital: float,
    symbol: str = "SYMBOL",
    *,
    commission: float = 0.001,
    slippage: float = 0.0001,
    signal_lag: int = 0,
) -> Dict[str, Any]:
    """Backtest ``momentum`` or ``mean_reversion`` on a supplied daily price
    series, for example real Yahoo Finance history, instead of the synthetic
    series the API uses. Same rules, engine, costs (0.1% commission, 1 bp
    slippage) and metrics as ``run_backtest_detailed``.

    Returns ``stats`` and ``benchmarkStats`` (buy-and-hold of the same series,
    no costs) in the ``run_backtest_detailed`` shape, plus ``completedTrades``
    (round trips), ``openPositionAtEnd`` and ``trades`` (each fill's date,
    side and price). ``stats["totalTrades"]`` equals ``completedTrades``.
    """
    if strategy_type not in ("momentum", "mean_reversion", "trend", "buy_hold"):
        raise ValueError(f"Unsupported strategy_type for real prices: {strategy_type}")
    if not isinstance(prices.index, pd.DatetimeIndex) or "close" not in prices:
        raise ValueError("prices needs a DatetimeIndex and a 'close' column")
    if len(prices) < 2:
        raise ValueError("prices needs at least two rows")
    prices = prices.sort_index()
    start = str(prices.index[0].date())
    end = str(prices.index[-1].date())
    engine = _run_rule_based_engine(
        strategy_type,
        parameters,
        symbol,
        prices,
        start,
        end,
        initial_capital,
        commission=commission,
        slippage=slippage,
        signal_lag=signal_lag,
    )
    trajectory = _trajectory_from_engine(engine, prices, symbol, initial_capital)
    benchmark = Trajectory(
        dates=trajectory["dates"],
        equity=trajectory["benchmark"],
        benchmark=trajectory["benchmark"],
        trade_flags=[False] * len(trajectory["dates"]),
        trade_returns=None,
    )
    return {
        "trajectory": trajectory,
        "stats": _compute_full_stats(trajectory, initial_capital),
        "benchmarkStats": _compute_full_stats(benchmark, initial_capital),
        "completedTrades": _completed_round_trips(engine),
        "trades": [
            {
                "date": str(pd.Timestamp(o.filled_time).date()),
                "side": o.side.value,
                "price": float(o.filled_price),
            }
            for o in engine.filled_orders
        ],
        "openPositionAtEnd": bool(engine.portfolio.get_position(symbol).quantity > 0),
    }


def run_ml_alpha_on_prices(
    parameters: Dict[str, Any],
    prices: pd.DataFrame,
    initial_capital: float,
    symbol: str = "SYMBOL",
) -> Dict[str, Any]:
    """ml_alpha on a supplied daily price series (for example delayed Yahoo
    Finance closes): trains on the first 80% of windows and trades only the
    held-out last 20%. Returns ``stats`` in the run_backtest_detailed shape."""
    prices = prices.sort_index()
    trajectory = _run_ml_alpha_trajectory(
        parameters,
        symbol,
        str(prices.index[0].date()),
        str(prices.index[-1].date()),
        initial_capital,
        prices=prices,
    )
    return {"stats": _compute_full_stats(trajectory, initial_capital)}


def run_rl_agent_on_prices(
    parameters: Dict[str, Any],
    closes: pd.DataFrame,
    volumes: pd.DataFrame,
    initial_capital: float,
) -> Dict[str, Any]:
    """DDPG portfolio agent on real daily closes of several stocks.

    Trains on the first 70%, validates on the next 10% and is evaluated once,
    without exploration noise, on the held-out last 20%. Observations use
    prices up to day t and the reward is the t -> t+1 return, so there is no
    lookahead. There is no macro data, so the macro inputs are zeros. The
    benchmark is an equal-weight buy-and-hold of the same stocks over the
    test window. PPO is not offered on real prices (its environment differs),
    so ``algorithm`` is always ``ddpg`` here.
    """
    from ai_models.agents import DDPGTradingAgent
    from ai_models.config import DDPGConfig, TradingEnvConfig
    from ai_models.environments import TradingEnvironment

    import torch

    closes = closes.sort_index().dropna()
    volumes = volumes.reindex(closes.index).fillna(0.0)
    n_assets = closes.shape[1]
    train_end = int(len(closes) * 0.7)
    split = int(len(closes) * 0.8)
    window = 10
    max_steps = int(parameters.get("max_steps", 60))
    episodes = int(parameters.get("episodes", 10))
    if train_end <= max_steps or len(closes) - split < window + 2:
        raise ValueError(
            f"Date range too short for rl_agent: {len(closes)} trading days; "
            f"need at least {max(int(np.ceil((max_steps+1)/0.7)), 5*(window+1)+1)}"
        )
    seed = int(parameters.get("seed", 0))
    px = closes.to_numpy(dtype=np.float32)
    vol = volumes.to_numpy(dtype=np.float32)
    vol = vol / (vol[:train_end].mean(axis=0, keepdims=True) + 1e-8)

    class HistoricalEnv(TradingEnvironment):
        """Replays a slice of real prices instead of simulating them."""

        def __init__(self, lo: int, hi: int, steps: int, random_start: bool):
            super().__init__(
                TradingEnvConfig(
                    n_assets=n_assets,
                    window=window,
                    max_steps=steps,
                    transaction_cost=float(parameters.get("transaction_cost", 0.001)),
                )
            )
            self._lo, self._hi, self._random = lo, hi, random_start
            self._rng = np.random.default_rng(seed)

        def reset(self, seed=None, options=None):
            self.current_step = 0
            self.current_weights = (
                np.ones(self.n_assets, dtype=np.float32) / self.n_assets
            )
            last_start = self._hi - self.max_steps - 1
            start = (
                int(self._rng.integers(self._lo, last_start + 1))
                if self._random
                else self._lo
            )
            self.prices = px[start : start + self.max_steps + 1]
            self.log_returns = np.diff(np.log(self.prices), axis=0)
            self.volumes = vol[start : start + self.max_steps]
            self.macro = np.zeros((self.max_steps, self.n_macro), dtype=np.float32)
            self._start = start
            return self._get_obs(), {}

        def step(self, action):
            # Historical slices have steps+1 closes, including the final reward.
            obs, reward, _, truncated, info = super().step(action)
            return obs, reward, self.current_step >= self.max_steps, truncated, info

    if not (
        0 <= seed <= 2**32 - 1
        and 1 <= episodes <= 500
        and 1 <= max_steps <= 500
        and episodes * max_steps <= 30000
    ):
        raise ValueError(
            "Use a nonnegative 32-bit seed, 1–500 episodes and steps, at most 30,000 total steps"
        )
    train_env = HistoricalEnv(0, train_end, max_steps, random_start=True)
    # Keep other requests' replay sampling and exploration independent.
    config = DDPGConfig(
        use_cuda=False,
        **{
            k: float(parameters[k])
            for k in ("actor_lr", "critic_lr", "gamma")
            if k in parameters
        },
    )
    with _INIT_LOCK, torch.random.fork_rng(devices=[]):
        torch.random.default_generator.manual_seed(seed)
        agent = DDPGTradingAgent(train_env, config=config)
    agent.replay_buffer.rng.seed(seed)
    agent.noise.rng = np.random.default_rng(seed)
    agent.train(num_episodes=episodes, max_steps=max_steps)

    def evaluate(lo, hi):
        env = HistoricalEnv(lo, hi, hi - lo - 1, random_start=False)
        state, _ = env.reset()
        equity = [initial_capital]
        flags = [False]
        prev = env.current_weights.copy()
        for _ in range(env.max_steps):
            action = agent.select_action(state, add_noise=False)
            state, reward, done, truncated, _ = env.step(action)
            equity.append(equity[-1] * float(np.exp(reward)))
            flags.append(not np.allclose(env.current_weights, prev, atol=1e-3))
            prev = env.current_weights.copy()
            if done or truncated:
                break
        return equity, flags

    validation, _ = evaluate(train_end, split)
    equity, flags = evaluate(split, len(closes))
    n = len(equity)
    test_px = px[split : split + n]
    benchmark = (initial_capital * (test_px / test_px[0]).mean(axis=1)).tolist()
    dates = [str(d.date()) for d in closes.index[split : split + n]]
    trajectory = Trajectory(
        dates=dates,
        equity=equity,
        benchmark=benchmark,
        trade_flags=flags,
        trade_returns=None,
    )
    stats = _compute_full_stats(trajectory, initial_capital)
    stats.update(
        algorithm="ddpg",
        seed=seed,
        episodes=episodes,
        maxSteps=max_steps,
        validationReturn=validation[-1] / initial_capital - 1,
        testStart=dates[0],
        testEnd=dates[-1],
    )
    return {"stats": stats, "tickers": list(closes.columns)}


def _trajectory_from_engine(
    engine: BacktestEngine, prices: pd.DataFrame, symbol: str, initial_capital: float
) -> Trajectory:
    """Convert BacktestEngine's own equity_curve (already correctly
    date-stamped - see backend/market_data/backtesting.py:Portfolio.update)
    into a Trajectory, adding a buy-and-hold benchmark from the same
    price series."""
    points = engine.performance["equity_curve"]
    if not points:
        return Trajectory(
            dates=[str(prices.index[0].date())] if len(prices) else [],
            equity=[initial_capital],
            benchmark=[initial_capital],
            trade_flags=[False],
            trade_returns=[],
        )
    dates = [str(p["time"].date()) for p in points]
    equity = [float(p["equity"]) for p in points]

    aligned_close = prices["close"].reindex(pd.to_datetime(dates), method="ffill")
    first_close = float(aligned_close.iloc[0]) or 1.0
    benchmark = (initial_capital * (aligned_close / first_close)).tolist()

    equity_arr = np.array(equity)
    trade_flags = [False] + list(np.abs(np.diff(equity_arr)) > 1e-9)
    return Trajectory(
        dates=dates,
        equity=equity,
        benchmark=benchmark,
        trade_flags=trade_flags,
        trade_returns=_round_trip_returns(engine),
    )


# ---------------------------------------------------------------------------
# Shared metric computation
# ---------------------------------------------------------------------------


def _trajectory_for(
    strategy_type: str,
    parameters: Dict[str, Any],
    start_date: str,
    end_date: str,
    initial_capital: float,
) -> Trajectory:
    symbol = str(parameters.get("symbol", "SIM"))
    if strategy_type == "rl_agent":
        return _run_rl_agent_trajectory(parameters, initial_capital, start_date)
    if strategy_type == "ml_alpha":
        return _run_ml_alpha_trajectory(
            parameters, symbol, start_date, end_date, initial_capital
        )
    if strategy_type in ("momentum", "mean_reversion"):
        return _run_rule_based_trajectory(
            strategy_type, parameters, symbol, start_date, end_date, initial_capital
        )
    raise ValueError(f"Unsupported strategy_type: {strategy_type}")


def _compute_simple_stats(
    trajectory: Trajectory, initial_capital: float
) -> Dict[str, Any]:
    """The 6-field subset app.services.strategy_service.complete_backtest
    stores (used by the async /api/v1/strategies/backtest flow). Same
    formulas as the full stats."""
    full = _compute_full_stats(trajectory, initial_capital)
    return {
        "final_capital": full["finalCapital"],
        "total_return": full["totalReturn"],
        "sharpe_ratio": full["sharpeRatio"],
        "max_drawdown": full["maxDrawdown"],
        "total_trades": full["totalTrades"],
        "win_rate": full["winRate"],
    }


def _compute_full_stats(
    trajectory: Trajectory, initial_capital: float
) -> Dict[str, Any]:
    """The full field set app/api/v1/routers/backtest.py's BacktestResult
    needs, from the shared formulas in app.services.metrics. Trade counts and
    win rates are over completed round trips, not days. A metric that cannot
    be measured (for example a Sharpe ratio with no price movement) is None."""
    dates = trajectory["dates"]
    equity = np.array(trajectory["equity"], dtype=float)
    benchmark = np.array(trajectory["benchmark"], dtype=float)

    total_return = float(equity[-1] / initial_capital - 1) if initial_capital else 0.0
    m = metrics.curve_metrics(equity)
    dd = metrics.drawdowns(equity)
    max_drawdown = m["maxDrawdown"] or 0.0
    annualised = m["annualisedReturn"]
    calmar_ratio = (
        float(annualised / max_drawdown)
        if annualised is not None and max_drawdown > 0
        else None
    )

    max_drawdown_duration = 0
    current_run = 0
    for d in dd:
        if d < 0:
            current_run += 1
            max_drawdown_duration = max(max_drawdown_duration, current_run)
        else:
            current_run = 0

    trades = metrics.trade_stats(trajectory.get("trade_returns"))

    best_month = None
    worst_month = None
    if len(dates) > 1:
        equity_series = pd.Series(equity, index=pd.to_datetime(dates))
        monthly = equity_series.resample("ME").last().pct_change().dropna()
        if len(monthly):
            best_month = float(monthly.max())
            worst_month = float(monthly.min())

    equity_curve = [
        {
            "date": dates[i],
            "equity": round(float(equity[i]), 2),
            "benchmark": round(float(benchmark[i]), 2),
            "drawdown": round(float(dd[i]) * 100, 3),
        }
        for i in range(len(dates))
    ]

    return {
        "finalCapital": float(equity[-1]),
        "totalReturn": total_return,
        "annualisedReturn": annualised if annualised is not None else 0.0,
        "sharpeRatio": m["sharpeRatio"],
        "sortinoRatio": m["sortinoRatio"],
        "calmarRatio": calmar_ratio,
        "maxDrawdown": max_drawdown,
        "maxDrawdownDuration": max_drawdown_duration,
        "winRate": trades["winRate"],
        "profitFactor": trades["profitFactor"],
        "totalTrades": trades["totalTrades"],
        "avgWin": trades["avgWin"],
        "avgLoss": trades["avgLoss"],
        "bestMonth": best_month,
        "worstMonth": worst_month,
        "equityCurve": equity_curve,
    }


# ---------------------------------------------------------------------------
# Public entry points
# ---------------------------------------------------------------------------


def run_backtest(
    strategy_type: str,
    parameters: Dict[str, Any],
    start_date: str,
    end_date: str,
    initial_capital: float,
) -> Dict[str, Any]:
    """Execute a backtest and return the 6-field result
    StrategyService.complete_backtest expects: final_capital, total_return,
    sharpe_ratio, max_drawdown, total_trades, win_rate. Used by the async
    /api/v1/strategies/backtest flow.
    """
    trajectory = _trajectory_for(
        strategy_type, parameters, start_date, end_date, initial_capital
    )
    stats = _compute_simple_stats(trajectory, initial_capital)
    if strategy_type == "rl_agent":
        stats["algorithm"] = str(parameters.get("algorithm", "ddpg")).lower()
        if stats["algorithm"] == "ppo":
            try:
                import stable_baselines3  # noqa: F401
            except ImportError:
                stats["algorithm"] = "ddpg"
    return stats


def run_backtest_detailed(
    strategy_type: str,
    parameters: Dict[str, Any],
    start_date: str,
    end_date: str,
    initial_capital: float,
) -> Dict[str, Any]:
    """Execute a backtest and return the full field set (including the
    equity curve) app/api/v1/routers/backtest.py's BacktestResult needs.
    Used by the live, frontend-facing /api/v1/backtest endpoint.
    """
    trajectory = _trajectory_for(
        strategy_type, parameters, start_date, end_date, initial_capital
    )
    return _compute_full_stats(trajectory, initial_capital)
