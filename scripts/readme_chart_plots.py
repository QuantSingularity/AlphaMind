"""Chart drawing for scripts/generate_readme_charts.py.

Light theme only: white cards on a pale page, the validated dataviz reference
palette for series, text in text colours, and direct labels or tables beside
every coloured mark. All numbers come from the Analysis built by the main
script; nothing here invents data.
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

PAGE = "#f4f6f8"
CARD = "#ffffff"
BORDER = "#e1e5ea"
INK = "#191919"
INK2 = "#666666"
GRID = "#edf0f3"
AXIS = "#c2c2c2"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600"]  # validated slots 1-4
UP_TEXT = "#006c10"  # success text
DOWN_TEXT = "#c4312f"
UP_MARK = "#0aac23"  # status good
DOWN_MARK = "#dc3c3d"  # status critical
DIVERGING = ("#c4312f", "#efefef", "#1757ac")  # negative, zero, positive
TRADING_DAYS = 252

CHART_NAMES = [
    "backtest-dashboard-momentum",
    "backtest-dashboard-mean-reversion",
    "market-overview",
    "risk-return",
    "historical-prices",
    "strategy-equity",
    "strategy-vs-benchmark",
    "portfolio-allocation",
    "drawdown",
    "rolling-volatility",
    "correlation-heatmap",
    "monthly-returns",
]


def _plt():
    import matplotlib

    matplotlib.use("Agg")
    logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "svg.fonttype": "none",  # text stays text: small, searchable files
            "svg.hashsalt": "alphamind-readme-charts",  # stable ids, identical reruns
            "font.family": "sans-serif",
            "font.sans-serif": ["Helvetica", "Arial", "DejaVu Sans"],
            "font.size": 9,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "lines.linewidth": 1.5,
            "lines.solid_capstyle": "round",
            "figure.dpi": 96,
        }
    )
    return plt


# ---------------------------------------------------------------------------
# Layout helpers
# ---------------------------------------------------------------------------


class Canvas:
    """A page of white cards. Rectangles are in inches from the top left."""

    def __init__(self, plt, width: float, height: float):
        self.plt = plt
        self.w, self.h = width, height
        self.fig = plt.figure(figsize=(width, height))
        self.fig.patch.set_facecolor(PAGE)

    def _fig_rect(self, x, y, w, h):
        return (x / self.w, 1 - (y + h) / self.h, w / self.w, h / self.h)

    def card(self, x, y, w, h, title=None, subtitle=None):
        from matplotlib.patches import FancyBboxPatch

        fx, fy, fw, fh = self._fig_rect(x, y, w, h)
        self.fig.patches.append(
            FancyBboxPatch(
                (fx, fy),
                fw,
                fh,
                boxstyle="round,pad=0,rounding_size=0.008",
                transform=self.fig.transFigure,
                facecolor=CARD,
                edgecolor=BORDER,
                linewidth=0.8,
                zorder=-10,
            )
        )
        if title:
            self.text(x + 0.22, y + 0.3, title, size=10.5, weight="bold")
        if subtitle:
            self.text(x + 0.22, y + 0.52, subtitle, size=8.5, color=INK2)

    def axes(self, x, y, w, h):
        ax = self.fig.add_axes(self._fig_rect(x, y, w, h))
        ax.set_facecolor(CARD)
        ax.grid(True, axis="y", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        ax.spines["bottom"].set_color(AXIS)
        ax.tick_params(colors=INK2, length=0, labelsize=8)
        ax.xaxis.label.set_color(INK2)
        ax.yaxis.label.set_color(INK2)
        return ax

    def text(
        self, x, y, s, size=9, color=INK, weight="normal", ha="left", va="baseline"
    ):
        self.fig.text(
            x / self.w,
            1 - y / self.h,
            s,
            fontsize=size,
            color=color,
            fontweight=weight,
            ha=ha,
            va=va,
        )

    def header(self, title, subtitle):
        self.text(0.3, 0.48, title, size=15, weight="bold")
        self.text(0.3, 0.78, subtitle, size=9, color=INK2)

    def footer(self, source):
        self.text(0.3, self.h - 0.18, source, size=7.5, color=INK2)

    def save(self, path: Path, written: list):
        self.fig.savefig(
            path,
            format="svg",
            facecolor=PAGE,
            metadata={"Date": None, "Creator": "scripts/generate_readme_charts.py"},
        )
        self.plt.close(self.fig)
        written.append(path)


def single_chart(plt, title, subtitle, source, width=10.0, height=5.2):
    """A page with one card holding one plot; returns (canvas, axes)."""
    c = Canvas(plt, width, height)
    c.card(0.2, 0.2, width - 0.4, height - 0.55, title, subtitle)
    ax = c.axes(0.95, 1.15, width - 3.0, height - 2.05)
    c.footer(source)
    return c, ax


def legend(ax, ncol, loc="lower left", anchor=(0.0, 1.0)):
    leg = ax.legend(
        loc=loc,
        bbox_to_anchor=anchor,
        ncol=ncol,
        frameon=False,
        fontsize=8,
        handlelength=1.6,
        borderaxespad=0.2,
    )
    for t in leg.get_texts():
        t.set_color(INK)


def label_ends(ax, series: dict, fmt):
    """Direct labels at the right end of each line, nudged apart."""
    lo, hi = ax.get_ylim()
    if ax.get_yscale() == "log":
        frac = lambda v: (np.log(v) - np.log(lo)) / (
            np.log(hi) - np.log(lo)
        )  # noqa: E731
    else:
        frac = lambda v: (v - lo) / (hi - lo)  # noqa: E731
    placed = []
    for value, name in sorted((s.iloc[-1], n) for n, s in series.items()):
        y = frac(value)
        if placed and y - placed[-1] < 0.075:
            y = placed[-1] + 0.075
        placed.append(y)
        ax.annotate(
            f"{name}  {fmt(value)}",
            xy=(1.0, frac(value)),
            xycoords="axes fraction",
            xytext=(1.015, y),
            textcoords="axes fraction",
            color=INK,
            fontsize=8,
            va="center",
        )


def lines(ax, frame: pd.DataFrame, colours=None, styles=None):
    out = {}
    for i, col in enumerate(frame.columns):
        ax.plot(
            frame.index,
            frame[col],
            color=(colours or SERIES)[i],
            linestyle=(styles or {}).get(col, "-"),
            label=col,
        )
        out[col] = frame[col].dropna()
    return out


def pct_fmt(decimals=0):
    import matplotlib.ticker as mticker

    return mticker.PercentFormatter(1.0, decimals=decimals)


def signed(v, decimals=1, suffix="%"):
    return f"{v:+.{decimals}f}{suffix}"


def delta_colour(v):
    return UP_TEXT if v >= 0 else DOWN_TEXT


# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------


def draw_all(a, out_dir: Path, initial_capital: float, benchmark: str) -> list[Path]:
    plt = _plt()
    out_dir.mkdir(parents=True, exist_ok=True)
    first, last = a.prices.index[0].date(), a.prices.index[-1].date()
    retrieved = a.provenance["retrievedAtUtc"][:10]
    src = (
        f"Source: Yahoo Finance via yfinance, daily adjusted close, {first} to {last}, "
        f"retrieved {retrieved}. End-of-day data, not real-time. "
        "Data: docs/assets/charts/data/"
    )
    bt_src = (
        f"Backtest on real {benchmark} prices ({first} to {last}) with AlphaMind's "
        "backtest engine, 0.1% commission + 1 bp slippage. Historical simulation, "
        "not live trading."
    )
    written: list[Path] = []
    returns = a.prices.pct_change().dropna()
    rows = {r["strategy"]: r for r in a.metrics["strategies"]}
    bench_label = "Buy and hold SPY"
    bench_row = rows["Buy and hold SPY (benchmark)"]

    for name, label in (("momentum", "Momentum"), ("mean-reversion", "Mean reversion")):
        backtest_dashboard(
            plt,
            a,
            label,
            rows[label],
            bench_row,
            bench_label,
            benchmark,
            initial_capital,
            bt_src,
            out_dir / f"backtest-dashboard-{name}.svg",
            written,
        )
    market_overview(plt, a, src, out_dir / "market-overview.svg", written)
    risk_return(
        plt, returns, a.prices, benchmark, src, out_dir / "risk-return.svg", written
    )

    # Historical prices, indexed to 100.
    import matplotlib.ticker as mticker

    picks = ["SPY", "AAPL", "NVDA", "JPM"]
    growth = a.prices[picks] / a.prices[picks].iloc[0] * 100
    c, ax = single_chart(
        plt,
        "Historical prices: growth of $100",
        f"Adjusted close indexed to 100 on {first} (log scale, USD)",
        src,
    )
    series = lines(ax, growth)
    ax.set_yscale("log")
    ax.yaxis.set_major_locator(mticker.FixedLocator([50, 100, 200, 400, 800, 1600]))
    ax.yaxis.set_minor_locator(mticker.NullLocator())
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.set_ylabel("Value of $100 invested (USD)")
    ax.axhline(100, color=AXIS, linewidth=0.8)
    legend(ax, 4)
    label_ends(ax, series, lambda v: f"${v:,.0f}")
    c.save(out_dir / "historical-prices.svg", written)

    # Strategy equity curves.
    usd_k = mticker.FuncFormatter(lambda v, _: f"${v / 1000:,.0f}k")
    c, ax = single_chart(
        plt,
        "Strategy equity curves on SPY",
        f"Portfolio value, starting with ${initial_capital:,.0f} (USD)",
        bt_src,
    )
    series = lines(ax, a.equity, styles={bench_label: (0, (4, 2))})
    ax.fill_between(
        a.equity.index,
        initial_capital,
        a.equity[bench_label],
        color=SERIES[0],
        alpha=0.06,
        linewidth=0,
    )
    ax.yaxis.set_major_formatter(usd_k)
    ax.set_ylabel("Portfolio value (USD)")
    legend(ax, 3)
    label_ends(ax, series, lambda v: f"${v / 1000:,.0f}k")
    c.save(out_dir / "strategy-equity.svg", written)

    # Strategy versus benchmark.
    rel = a.equity.drop(columns=bench_label).div(a.equity[bench_label], axis=0) - 1
    c, ax = single_chart(
        plt,
        "Strategies versus buy-and-hold SPY",
        "Strategy value relative to the benchmark (%); below 0 means behind it",
        bt_src,
    )
    series = lines(ax, rel, colours=SERIES[1:])
    ax.axhline(0, color=AXIS, linewidth=0.8)
    ax.yaxis.set_major_formatter(pct_fmt())
    ax.set_ylabel("Relative to benchmark (%)")
    legend(ax, 2)
    label_ends(ax, series, lambda v: f"{v * 100:+.0f}%")
    c.save(out_dir / "strategy-vs-benchmark.svg", written)

    allocation_chart(plt, a, last, out_dir / "portfolio-allocation.svg", written)

    # Drawdown.
    drawdown = a.equity / a.equity.cummax() - 1
    c, ax = single_chart(
        plt,
        "Drawdown from previous peak",
        "Decline from the highest portfolio value so far (%)",
        bt_src,
    )
    ax.fill_between(
        drawdown.index,
        0,
        drawdown[bench_label],
        color=SERIES[0],
        alpha=0.1,
        linewidth=0,
    )
    series = lines(ax, drawdown, styles={bench_label: (0, (4, 2))})
    ax.axhline(0, color=AXIS, linewidth=0.8)
    ax.yaxis.set_major_formatter(pct_fmt())
    ax.set_ylabel("Drawdown (%)")
    legend(ax, 3)
    worst = {k: v.min() for k, v in drawdown.items()}
    label_ends(
        ax,
        {f"{k} worst": pd.Series([v]) for k, v in worst.items()},
        lambda v: f"{v * 100:.1f}%",
    )
    c.save(out_dir / "drawdown.svg", written)

    # Rolling volatility.
    window = 63
    vol = returns[["SPY", "AAPL", "NVDA"]].rolling(window).std() * np.sqrt(TRADING_DAYS)
    c, ax = single_chart(
        plt,
        f"Rolling volatility ({window} trading days)",
        "Annualised standard deviation of daily returns (%)",
        src,
    )
    series = lines(ax, vol.dropna())
    ax.set_ylim(bottom=0)
    ax.yaxis.set_major_formatter(pct_fmt())
    ax.set_ylabel("Annualised volatility (%)")
    legend(ax, 3)
    label_ends(ax, series, lambda v: f"{v * 100:.0f}%")
    c.save(out_dir / "rolling-volatility.svg", written)

    correlation_chart(
        plt, returns, first, last, src, out_dir / "correlation-heatmap.svg", written
    )
    monthly_chart(
        plt, a.prices[benchmark], first, src, out_dir / "monthly-returns.svg", written
    )
    return written


def backtest_dashboard(
    plt,
    a,
    label,
    row,
    bench_row,
    bench_label,
    benchmark,
    initial_capital,
    source,
    path,
    written,
):
    import matplotlib.ticker as mticker

    equity = a.equity[label]
    bench = a.equity[bench_label]
    trades = a.trades[a.trades["strategy"] == label]
    W, H = 13.0, 12.6
    c = Canvas(plt, W, H)
    c.header(
        f"{label} on {benchmark} · backtest report",
        f"{row['rule']} · long or cash · ${initial_capital:,.0f} start · "
        f"{a.metrics['period']} · daily · costs 0.1% + 1 bp",
    )

    # KPI tiles.
    diff = (row["totalReturn"] - bench_row["totalReturn"]) * 100
    tiles = [
        (
            "TOTAL RETURN",
            signed(row["totalReturn"] * 100),
            f"Buy and hold {signed(bench_row['totalReturn'] * 100)}",
            delta_colour(row["totalReturn"]),
        ),
        (
            "ANNUALISED RETURN",
            signed(row["annualisedReturn"] * 100),
            f"Buy and hold {signed(bench_row['annualisedReturn'] * 100)}",
            delta_colour(row["annualisedReturn"]),
        ),
        (
            "SHARPE RATIO",
            f"{row['sharpeRatio']:.2f}",
            f"Buy and hold {bench_row['sharpeRatio']:.2f}",
            INK,
        ),
        (
            "MAX DRAWDOWN",
            f"{-row['maxDrawdown'] * 100:.1f}%",
            f"Buy and hold {-bench_row['maxDrawdown'] * 100:.1f}%",
            INK,
        ),
        (
            "COMPLETED TRADES",
            f"{row['completedTrades']}",
            "+1 still open" if row["openPositionAtEnd"] else "none open at end",
            INK,
        ),
        (
            "VS BUY AND HOLD",
            f"{diff:+.1f} pts",
            "total return difference",
            delta_colour(diff),
        ),
    ]
    tile_w, gap, top = (W - 0.4 - 5 * 0.15) / 6, 0.15, 1.05
    for i, (name, value, sub, colour) in enumerate(tiles):
        x = 0.2 + i * (tile_w + gap)
        c.card(x, top, tile_w, 1.15)
        c.text(x + 0.2, top + 0.32, name, size=7.5, color=INK2)
        c.text(x + 0.2, top + 0.72, value, size=17, color=colour)
        c.text(x + 0.2, top + 0.98, sub, size=7.5, color=INK2)

    # Equity curve.
    left_w = 8.55
    y = 2.4
    c.card(
        0.2,
        y,
        left_w,
        3.4,
        "Equity curve",
        "Portfolio value, log scale (USD); dashed: buy and hold",
    )
    ax = c.axes(0.95, y + 0.85, left_w - 1.0, 2.3)
    ax.fill_between(
        equity.index,
        equity.min() * 0.97,
        equity,
        color=SERIES[0],
        alpha=0.08,
        linewidth=0,
    )
    ax.plot(equity.index, equity, color=SERIES[0], label=label)
    ax.plot(
        bench.index,
        bench,
        color=INK2,
        linestyle=(0, (4, 2)),
        linewidth=1.1,
        label=bench_label,
    )
    ax.set_yscale("log")
    ax.set_ylim(equity.min() * 0.97, max(equity.max(), bench.max()) * 1.03)
    ax.yaxis.set_major_locator(
        mticker.FixedLocator([80e3, 100e3, 120e3, 140e3, 160e3, 200e3, 250e3])
    )
    ax.yaxis.set_minor_locator(mticker.NullLocator())
    ax.yaxis.set_major_formatter(
        mticker.FuncFormatter(lambda v, _: f"${v / 1000:,.0f}k")
    )
    legend(ax, 2, loc="upper left", anchor=(0.0, 1.0))

    # Summary table.
    tx = 0.2 + left_w + 0.15
    tw = W - tx - 0.2
    c.card(
        tx,
        y,
        tw,
        3.4,
        "Performance summary",
        "Same engine, costs and formulas for both",
    )
    table = [
        ("Metric", label, "Buy and hold"),
        (
            "Total return",
            signed(row["totalReturn"] * 100),
            signed(bench_row["totalReturn"] * 100),
        ),
        (
            "Annualised return",
            signed(row["annualisedReturn"] * 100),
            signed(bench_row["annualisedReturn"] * 100),
        ),
        (
            "Annualised volatility",
            f"{row['annualisedVolatility'] * 100:.1f}%",
            f"{bench_row['annualisedVolatility'] * 100:.1f}%",
        ),
        (
            "Sharpe ratio",
            f"{row['sharpeRatio']:.2f}",
            f"{bench_row['sharpeRatio']:.2f}",
        ),
        (
            "Maximum drawdown",
            f"{-row['maxDrawdown'] * 100:.1f}%",
            f"{-bench_row['maxDrawdown'] * 100:.1f}%",
        ),
        ("Completed trades", str(row["completedTrades"]), "0"),
        ("Final value", f"${equity.iloc[-1]:,.0f}", f"${bench.iloc[-1]:,.0f}"),
    ]
    from matplotlib.patches import Rectangle

    row_h = 0.3
    for i, cells in enumerate(table):
        ry = y + 0.8 + i * row_h
        if i % 2 == 1:
            fx, fy, fw, fh = c._fig_rect(tx + 0.15, ry, tw - 0.3, row_h)
            c.fig.patches.append(
                Rectangle(
                    (fx, fy),
                    fw,
                    fh,
                    transform=c.fig.transFigure,
                    facecolor="#f6f8fa",
                    edgecolor="none",
                    zorder=-5,
                )
            )
        weight = "bold" if i == 0 else "normal"
        colour = INK2 if i == 0 else INK
        c.text(tx + 0.25, ry + 0.2, cells[0], size=8.5, color=colour, weight=weight)
        c.text(
            tx + tw - 1.3,
            ry + 0.2,
            cells[1],
            size=8.5,
            color=colour,
            weight=weight,
            ha="right",
        )
        c.text(
            tx + tw - 0.25,
            ry + 0.2,
            cells[2],
            size=8.5,
            color=colour,
            weight=weight,
            ha="right",
        )

    # Drawdown.
    y2 = y + 3.55
    dd = equity / equity.cummax() - 1
    bdd = bench / bench.cummax() - 1
    c.card(
        0.2,
        y2,
        left_w,
        2.55,
        "Drawdown",
        "Decline from the previous peak (%); dashed: buy and hold",
    )
    ax = c.axes(0.95, y2 + 0.85, left_w - 1.0, 1.45)
    ax.fill_between(dd.index, 0, dd, color=DOWN_MARK, alpha=0.25, linewidth=0)
    ax.plot(dd.index, dd, color=DOWN_MARK, linewidth=1.0, label=label)
    ax.plot(
        bdd.index,
        bdd,
        color=INK2,
        linestyle=(0, (4, 2)),
        linewidth=1.0,
        label=bench_label,
    )
    ax.yaxis.set_major_formatter(pct_fmt())
    legend(ax, 2, loc="lower left", anchor=(0.0, 0.0))

    # Daily return distribution.
    c.card(
        tx,
        y2,
        tw,
        2.55,
        "Daily returns",
        "Share of days (%); strategy: days invested only",
    )
    ax = c.axes(tx + 0.6, y2 + 0.85, tw - 0.85, 1.45)
    strat_r = equity.pct_change().dropna()
    strat_r = strat_r[strat_r.abs() > 1e-12]
    bench_r = bench.pct_change().dropna()
    bins = np.arange(-0.05, 0.0501, 0.0025)
    w_s = np.full(len(strat_r), 1 / len(strat_r))
    w_b = np.full(len(bench_r), 1 / len(bench_r))
    ax.hist(
        strat_r.clip(-0.05, 0.05),
        bins=bins,
        weights=w_s,
        color=SERIES[0],
        alpha=0.75,
        label=f"{label} ({len(strat_r)} days)",
        rwidth=0.88,
    )
    ax.hist(
        bench_r.clip(-0.05, 0.05),
        bins=bins,
        weights=w_b,
        histtype="step",
        color=INK2,
        linewidth=1.0,
        label=f"Buy and hold ({len(bench_r)} days)",
    )
    ax.xaxis.set_major_formatter(pct_fmt())
    ax.yaxis.set_major_formatter(pct_fmt())
    legend(ax, 1, loc="upper left", anchor=(0.0, 1.0))

    # Price and signals, last 12 months.
    y3 = y2 + 2.7
    close = a.prices[benchmark]
    window = close.iloc[-TRADING_DAYS:]
    start = window.index[0]
    c.card(
        0.2,
        y3,
        W - 0.4,
        3.05,
        f"Positions and signals, last 12 months ({window.index[0].date()} to {window.index[-1].date()})",
        f"{benchmark} adjusted close (USD); shaded: invested; markers: fills",
    )
    ax = c.axes(0.95, y3 + 0.85, W - 1.6, 1.95)
    ax.plot(window.index, window, color=INK, linewidth=1.1, label=f"{benchmark} close")
    t = trades.assign(date=pd.to_datetime(trades["date"])).sort_values("date")
    holding_from = None
    for _, tr in t.iterrows():
        if tr["side"] == "buy":
            holding_from = tr["date"]
        elif holding_from is not None:
            if tr["date"] >= start:
                ax.axvspan(
                    max(holding_from, start),
                    tr["date"],
                    color=UP_MARK,
                    alpha=0.08,
                    linewidth=0,
                )
            holding_from = None
    if holding_from is not None:
        ax.axvspan(
            max(holding_from, start),
            window.index[-1],
            color=UP_MARK,
            alpha=0.08,
            linewidth=0,
        )
    tw_ = t[t["date"] >= start]
    buys, sells = tw_[tw_["side"] == "buy"], tw_[tw_["side"] == "sell"]
    ax.scatter(
        buys["date"],
        buys["price"] * 0.985,
        marker="^",
        s=60,
        color=UP_MARK,
        edgecolor=CARD,
        linewidth=1.2,
        zorder=3,
        label=f"Buy ({len(buys)})",
    )
    ax.scatter(
        sells["date"],
        sells["price"] * 1.015,
        marker="v",
        s=60,
        color=DOWN_MARK,
        edgecolor=CARD,
        linewidth=1.2,
        zorder=3,
        label=f"Sell ({len(sells)})",
    )
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:,.0f}"))
    legend(ax, 3, loc="upper left", anchor=(0.0, 1.0))
    c.footer(source)
    c.save(path, written)


def market_overview(plt, a, source, path, written):
    prices = a.prices
    first, last = prices.index[0].date(), prices.index[-1].date()
    cols, n = 4, len(prices.columns)
    rows_n = int(np.ceil((n + 1) / cols))
    tile_w, tile_h, gap = 3.0, 1.55, 0.15
    W = 0.2 * 2 + cols * tile_w + (cols - 1) * gap
    H = 1.15 + rows_n * (tile_h + gap) + 0.3
    c = Canvas(plt, W, H)
    c.header(
        "Market overview",
        f"Tracked tickers and the SPY benchmark, adjusted close in USD, {first} to {last}",
    )
    for i, ticker in enumerate(prices.columns):
        x = 0.2 + (i % cols) * (tile_w + gap)
        y = 1.1 + (i // cols) * (tile_h + gap)
        s = prices[ticker]
        total = s.iloc[-1] / s.iloc[0] - 1
        year = s.iloc[-1] / s.iloc[-TRADING_DAYS - 1] - 1
        colour = UP_MARK if total >= 0 else DOWN_MARK
        c.card(x, y, tile_w, tile_h)
        c.text(x + 0.18, y + 0.32, ticker, size=10, weight="bold")
        c.text(x + tile_w - 0.18, y + 0.32, f"${s.iloc[-1]:,.2f}", size=10, ha="right")
        arrow = "▲" if total >= 0 else "▼"
        c.text(
            x + 0.18,
            y + 0.56,
            f"{arrow} {total * 100:+.0f}% 5y",
            size=8,
            color=delta_colour(total),
        )
        arrow1 = "▲" if year >= 0 else "▼"
        c.text(
            x + tile_w - 0.18,
            y + 0.56,
            f"{arrow1} {year * 100:+.1f}% 1y",
            size=8,
            color=delta_colour(year),
            ha="right",
        )
        ax = c.axes(x + 0.18, y + 0.7, tile_w - 0.36, tile_h - 0.85)
        weekly = s.resample("W").last()
        ax.plot(weekly.index, weekly, color=colour, linewidth=1.2)
        ax.fill_between(
            weekly.index, weekly.min(), weekly, color=colour, alpha=0.08, linewidth=0
        )
        ax.set_ylim(weekly.min(), weekly.max() * 1.02)
        ax.axis("off")
    i = n
    x = 0.2 + (i % cols) * (tile_w + gap)
    y = 1.1 + (i // cols) * (tile_h + gap)
    c.card(x, y, tile_w, tile_h)
    for k, line_ in enumerate(
        [
            "How to read",
            "5y: change since the first close",
            "1y: change over the last 252 days",
            "Line: weekly closes, own scale",
            "Source: Yahoo Finance (delayed)",
        ]
    ):
        c.text(
            x + 0.18,
            y + 0.32 + k * 0.25,
            line_,
            size=8 if k else 9,
            color=INK2 if k else INK,
            weight="normal" if k else "bold",
        )
    c.footer(source)
    c.save(path, written)


def risk_return(plt, returns, prices, benchmark, source, path, written):
    years = (prices.index[-1] - prices.index[0]).days / 365.25
    cagr = (prices.iloc[-1] / prices.iloc[0]) ** (1 / years) - 1
    vol = returns.std(ddof=0) * np.sqrt(TRADING_DAYS)
    c, ax = single_chart(
        plt,
        "Risk and return by ticker",
        "Annualised return (CAGR) against annualised volatility of daily returns",
        source,
        width=10.0,
        height=6.2,
    )
    others = [t for t in prices.columns if t != benchmark]
    ax.scatter(
        vol[others],
        cagr[others],
        s=70,
        color=SERIES[0],
        edgecolor=CARD,
        linewidth=1.5,
        zorder=3,
        label="Tracked tickers",
    )
    ax.scatter(
        [vol[benchmark]],
        [cagr[benchmark]],
        s=90,
        color=SERIES[1],
        edgecolor=CARD,
        linewidth=1.5,
        zorder=4,
        label=benchmark,
    )
    xmax = vol.max() * 1.12
    slope = cagr[benchmark] / vol[benchmark]
    ax.plot(
        [0, xmax],
        [0, slope * xmax],
        color=AXIS,
        linestyle=(0, (4, 3)),
        linewidth=1.0,
        label=f"Same return per unit of risk as {benchmark}",
    )
    for t in prices.columns:
        ax.annotate(
            t,
            (vol[t], cagr[t]),
            xytext=(7, 4),
            textcoords="offset points",
            fontsize=8,
            color=INK,
        )
    ax.axhline(0, color=AXIS, linewidth=0.8)
    ax.set_xlim(0, xmax)
    ax.xaxis.set_major_formatter(pct_fmt())
    ax.yaxis.set_major_formatter(pct_fmt())
    ax.set_xlabel("Annualised volatility (%)")
    ax.set_ylabel("Annualised return (%)")
    ax.grid(True, axis="x", color=GRID, linewidth=0.8)
    legend(ax, 3)
    c.save(path, written)


def allocation_chart(plt, a, last, path, written):
    c, ax = single_chart(
        plt,
        "Seeded demo portfolio: allocation",
        "Share of portfolio by ticker (%). Demo holdings from app/main.py, not a real account",
        f"Quantities, prices and weights: _seed_demo_data() in code/backend/app/main.py. "
        f"Yahoo close: adjusted close on {last}.",
    )
    alloc = a.allocation
    k = len(alloc.columns)
    height = 0.8 / k
    y = np.arange(len(alloc.index))
    for i, col in enumerate(alloc.columns):
        offs = y + (i - (k - 1) / 2) * height
        ax.barh(offs, alloc[col], height=height * 0.88, color=SERIES[i], label=col)
        for yi, value in zip(offs, alloc[col]):
            ax.text(
                value + 0.005,
                yi,
                f"{value * 100:.0f}%",
                va="center",
                fontsize=7.5,
                color=INK2,
            )
    ax.set_yticks(y, alloc.index)
    ax.invert_yaxis()
    ax.grid(False, axis="y")
    ax.grid(True, axis="x", color=GRID, linewidth=0.8)
    ax.spines["bottom"].set_visible(False)
    ax.xaxis.set_major_formatter(pct_fmt())
    ax.set_xlabel("Share of portfolio (%)")
    legend(ax, 3)
    c.save(path, written)


def _cmap():
    import matplotlib.colors as mcolors

    return mcolors.LinearSegmentedColormap.from_list("div", list(DIVERGING))


def annotate_cells(ax, values, cmap, vmin, vmax, fmt):
    import matplotlib.colors as mcolors

    norm = mcolors.Normalize(vmin, vmax)
    for (i, j), v in np.ndenumerate(values):
        if np.isnan(v):
            continue
        r, g, b, _ = cmap(norm(v))
        colour = "#ffffff" if 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.5 else INK
        ax.text(j, i, fmt(v), ha="center", va="center", fontsize=7.5, color=colour)


def _heatmap_axes(ax):
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)


def _colorbar(c, im, ax, label, fmt=None, ticks=None):
    cbar = c.fig.colorbar(im, ax=ax, fraction=0.035, pad=0.03, format=fmt)
    if ticks is not None:
        cbar.set_ticks(ticks)
    cbar.outline.set_visible(False)
    cbar.ax.tick_params(colors=INK2, length=0, labelsize=8)
    cbar.set_label(label, color=INK2, fontsize=8.5)


def correlation_chart(plt, returns, first, last, source, path, written):
    corr = returns.corr()
    c = Canvas(plt, 10.0, 8.6)
    c.card(
        0.2,
        0.2,
        9.6,
        8.05,
        "Correlation of daily returns",
        f"Pearson correlation, {first} to {last} (-1 to +1)",
    )
    ax = c.axes(1.0, 1.05, 7.4, 6.4)
    cmap = _cmap()
    im = ax.imshow(corr.to_numpy(), cmap=cmap, vmin=-1, vmax=1)
    ax.set_xticks(range(len(corr)), corr.columns, rotation=45, ha="right")
    ax.set_yticks(range(len(corr)), corr.index)
    _heatmap_axes(ax)
    annotate_cells(ax, corr.to_numpy(), cmap, -1, 1, lambda v: f"{v:.2f}")
    _colorbar(c, im, ax, "Correlation")
    c.footer(source)
    c.save(path, written)


def monthly_returns(close: pd.Series) -> pd.DataFrame:
    month_end = close.resample("ME").last()
    start = pd.Series([close.iloc[0]], index=[close.index[0] - pd.Timedelta(days=1)])
    ret = pd.concat([start, month_end]).pct_change().iloc[1:]
    table = pd.DataFrame(
        {"year": ret.index.year, "month": ret.index.month, "r": ret.to_numpy()}
    )
    grid = table.pivot(index="year", columns="month", values="r")
    names = [
        "Jan",
        "Feb",
        "Mar",
        "Apr",
        "May",
        "Jun",
        "Jul",
        "Aug",
        "Sep",
        "Oct",
        "Nov",
        "Dec",
    ]
    grid.columns = names[: len(grid.columns)]
    yearly = close.resample("YE").last()
    year_ret = pd.concat([start, yearly]).pct_change().iloc[1:]
    grid["Year"] = year_ret.to_numpy()
    return grid


def monthly_chart(plt, close, first, source, path, written):
    grid = monthly_returns(close)
    months = grid.drop(columns="Year")
    span = float(np.ceil(np.nanmax(np.abs(months.to_numpy())) * 20) / 20)
    c = Canvas(plt, 11.0, 4.9)
    c.card(
        0.2,
        0.2,
        10.6,
        4.35,
        "SPY monthly and yearly returns",
        f"Change in adjusted close (%). The first month and year start from {first}",
    )
    ax = c.axes(0.85, 1.05, 8.2, 2.9)
    cmap = _cmap()
    im = ax.imshow(months.to_numpy(), cmap=cmap, vmin=-span, vmax=span, aspect="auto")
    ax.set_xticks(range(12), months.columns)
    ax.set_yticks(range(len(months.index)), months.index)
    _heatmap_axes(ax)
    annotate_cells(
        ax, months.to_numpy(), cmap, -span, span, lambda v: f"{v * 100:+.1f}"
    )
    _colorbar(
        c,
        im,
        ax,
        "Monthly return (%)",
        fmt=pct_fmt(),
        ticks=np.linspace(-span, span, 5),
    )
    # Yearly column as text, so it does not share the monthly colour scale.
    c.text(10.05, 1.0, "Year", size=8.5, color=INK2, weight="bold", ha="center")
    for i, v in enumerate(grid["Year"]):
        yy = 1.05 + (i + 0.5) * 2.9 / len(grid) + 0.05
        c.text(
            10.05,
            yy,
            f"{v * 100:+.1f}%",
            size=9,
            color=delta_colour(v),
            ha="center",
            va="center",
        )
    c.footer(source)
    c.save(path, written)
