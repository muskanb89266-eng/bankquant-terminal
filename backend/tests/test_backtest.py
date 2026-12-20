"""Explicit proof of NO look-ahead bias in the backtesting engine."""
from __future__ import annotations

import numpy as np
import pandas as pd

from app.models.backtest import run_backtest


def _make_ohlcv(prices: np.ndarray) -> pd.DataFrame:
    dates = pd.bdate_range("2022-01-03", periods=len(prices))
    return pd.DataFrame({
        "Open": prices,
        "High": prices * 1.01,
        "Low": prices * 0.99,
        "Close": prices,
        "Volume": np.full(len(prices), 1_000_000.0),
    }, index=dates)


def test_strict_no_lookahead_future_perturbation():
    """
    If we wildly perturb prices AFTER bar t_cut, signals and equity curve
    up to and including bar t_cut MUST remain IDENTICAL (zero look-ahead bias).
    """
    rng = np.random.default_rng(123)
    base_px = 100.0 * np.exp(np.cumsum(rng.normal(0.0004, 0.015, 250)))
    t_cut = 160

    perturbed_px = base_px.copy()
    perturbed_px[t_cut + 1:] *= 5.0  # Extreme future shock

    df_orig = _make_ohlcv(base_px)
    df_pert = _make_ohlcv(perturbed_px)

    for strat, params in [
        ("sma_crossover", {"fast": 10, "slow": 30}),
        ("ema_crossover", {"fast": 12, "slow": 26}),
        ("rsi_mean_reversion", {"oversold": 35, "overbought": 65}),
        ("macd", {}),
        ("bollinger_breakout", {"window": 20, "num_std": 2.0}),
        ("momentum", {"lookback": 15}),
    ]:
        r1 = run_backtest(df_orig, strat, params, tx_cost_bps=5, slippage_bps=2)
        r2 = run_backtest(df_pert, strat, params, tx_cost_bps=5, slippage_bps=2)
        assert r1["equity_curve"]["strategy"][:t_cut + 1] == r2["equity_curve"]["strategy"][:t_cut + 1], (
            f"LOOK-AHEAD BIAS detected in strategy {strat}!"
        )
        assert r1["equity_curve"]["position"][:t_cut + 1] == r2["equity_curve"]["position"][:t_cut + 1], (
            f"POSITION LEAK detected in strategy {strat}!"
        )


def test_signal_shift_execution_timing():
    """A jump on day t cannot be captured by a signal that only turns on at close of day t."""
    px = np.concatenate([np.full(40, 100.0), np.array([150.0, 150.0, 150.0])])
    df = _make_ohlcv(px)
    res = run_backtest(df, "momentum", {"lookback": 5}, tx_cost_bps=0, slippage_bps=0)
    # Day 40 jumps from 100 -> 150 while momentum prior to day 40 was 0 -> strategy MUST stay flat at 100k on day 40
    assert res["equity_curve"]["strategy"][40] == 100000.0
