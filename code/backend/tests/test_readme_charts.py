"""
Tests for scripts/generate_readme_charts.py, which builds the README charts and
strategy table from stored Yahoo Finance data. They keep the README numbers
traceable: if the data, the backtest code or the README table drift apart,
these fail.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "generate_readme_charts.py"


@pytest.fixture(scope="module")
def charts():
    spec = importlib.util.spec_from_file_location("generate_readme_charts", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look the module up
    spec.loader.exec_module(module)
    return module


def test_readme_table_matches_stored_data() -> None:
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--check"],
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert result.returncode == 0, result.stderr
    assert "consistent" in result.stdout


def test_stored_dataset_is_valid(charts) -> None:
    prices, provenance = charts.load_stored()
    charts.validate_prices(prices)
    assert provenance["provider"] == "Yahoo Finance"
    assert provenance["rows"] == len(prices)
    assert list(prices.columns) == charts.TICKERS


def _clean_frame(charts) -> pd.DataFrame:
    dates = pd.bdate_range(charts.START, charts.END)
    data = {t: np.linspace(100, 200, len(dates)) for t in charts.TICKERS}
    return pd.DataFrame(data, index=dates)


def test_validation_accepts_clean_data(charts) -> None:
    charts.validate_prices(_clean_frame(charts))


@pytest.mark.parametrize(
    "damage, message",
    [
        (lambda df: df.iloc[::2], "only"),
        (lambda df: df.drop(columns="SPY"), "missing tickers"),
        (
            lambda df: df.assign(AAPL=df["AAPL"].where(df.index.day != 15)),
            "missing values",
        ),
        (lambda df: df.assign(JPM=-df["JPM"]), "non-positive"),
        (lambda df: pd.concat([df, df.iloc[[5]]]).sort_index(), "duplicate"),
        (lambda df: df.drop(df.index[100:110]), "gap"),
        (lambda df: df.iloc[30:], "starts late"),
    ],
)
def test_validation_rejects_bad_data(charts, damage, message) -> None:
    with pytest.raises(charts.DataError, match=message):
        charts.validate_prices(damage(_clean_frame(charts)))


def test_edited_dataset_is_rejected(charts, tmp_path, monkeypatch) -> None:
    edited = tmp_path / "prices_close.csv"
    edited.write_text(charts.PRICES_CSV.read_text().replace(".", ",", 1))
    monkeypatch.setattr(charts, "PRICES_CSV", edited)
    with pytest.raises(charts.DataError, match="checksum"):
        charts.load_stored()


def test_strategy_table_marks_unmeasured_strategies(charts) -> None:
    import json

    metrics = json.loads(charts.METRICS_JSON.read_text())
    table = charts.strategy_table(metrics)
    assert "Buy and hold SPY (benchmark)" in table
    assert table.count("Not yet measured") == 2
    assert table.count("N/A") == 2 * 4
