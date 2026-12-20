"""Algorithmic trading & backtesting engine with strict NO look-ahead bias (signal at t, fill at t+1)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from app.models.technicals import compute_indicators

TRADING_DAYS = 252


def generate_raw_signals(
    df: pd.DataFrame,
    strategy: str,
    params: Dict[str, Any],
    pair_close: Optional[pd.Series] = None,
) -> pd.Series:
    """
    Generate target position signals in {-1, 0, +1} at close of bar t ONLY using data <= t.
    The backtester ALWAYS shifts these signals by 1 bar (`shift(1)`) before multiplying by
    return at bar t+1, guaranteeing zero look-ahead bias.
    """
    ind = compute_indicators(df)
    close = ind["Close"].astype(float)
    strat = strategy.lower()
    sig = pd.Series(0.0, index=ind.index)

    if strat == "sma_crossover":
        fast = int(params.get("fast", 20))
        slow = int(params.get("slow", 50))
        s_f = close.rolling(fast).mean()
        s_s = close.rolling(slow).mean()
        sig = pd.Series(np.where(s_f > s_s, 1.0, 0.0), index=ind.index)
        sig[s_s.isna()] = 0.0

    elif strat == "ema_crossover":
        fast = int(params.get("fast", 12))
        slow = int(params.get("slow", 26))
        e_f = close.ewm(span=fast, adjust=False).mean()
        e_s = close.ewm(span=slow, adjust=False).mean()
        sig = pd.Series(np.where(e_f > e_s, 1.0, 0.0), index=ind.index)

    elif strat == "rsi_mean_reversion":
        low_t = float(params.get("oversold", 30))
        high_t = float(params.get("overbought", 70))
        rsi = ind["RSI14"]
        pos = 0.0
        vals = []
        for r in rsi.values:
            if np.isnan(r):
                vals.append(0.0)
                continue
            if r < low_t:
                pos = 1.0
            elif r > high_t:
                pos = 0.0
            vals.append(pos)
        sig = pd.Series(vals, index=ind.index)

    elif strat == "macd":
        sig = pd.Series(np.where(ind["MACD"] > ind["MACD_SIGNAL"], 1.0, 0.0), index=ind.index)

    elif strat == "bollinger_breakout":
        win = int(params.get("window", 20))
        num_std = float(params.get("num_std", 2.0))
        mid = close.rolling(win).mean()
        sd = close.rolling(win).std(ddof=0)
        upper = mid + num_std * sd
        lower = mid - num_std * sd
        pos = 0.0
        vals = []
        for px, up, lo, md in zip(close.values, upper.values, lower.values, mid.values):
            if np.isnan(up) or np.isnan(lo):
                vals.append(0.0)
                continue
            if px > up:
                pos = 1.0
            elif px < md:
                pos = 0.0
            vals.append(pos)
        sig = pd.Series(vals, index=ind.index)

    elif strat == "momentum":
        lookback = int(params.get("lookback", 20))
        ret_lb = close.pct_change(lookback)
        sig = pd.Series(np.where(ret_lb > 0, 1.0, 0.0), index=ind.index)
        sig[ret_lb.isna()] = 0.0

    elif strat == "pairs_trading":
        if pair_close is None or len(pair_close) < 30:
            raise ValueError("Pairs trading requires a second bank ticker.")
        pair_aligned = pair_close.reindex(ind.index).ffill()
        ratio = np.log(close / pair_aligned.replace(0, np.nan))
        win = int(params.get("window", 30))
        entry_z = float(params.get("entry_z", 1.5))
        exit_z = float(params.get("exit_z", 0.3))
        z = (ratio - ratio.rolling(win).mean()) / ratio.rolling(win).std(ddof=0).replace(0, np.nan)
        pos = 0.0
        vals = []
        for zv in z.values:
            if np.isnan(zv):
                vals.append(0.0)
                continue
            if zv < -entry_z:
                pos = 1.0  # long primary, short pair proxy (directional leg)
            elif zv > entry_z:
                pos = -1.0
            elif abs(zv) < exit_z:
                pos = 0.0
            vals.append(pos)
        sig = pd.Series(vals, index=ind.index)

    elif strat == "ml_signal":
        # Strictly walk-forward logistic regression trained only on past rows (t_train < t)
        ret = close.pct_change()
        feat = pd.DataFrame({
            "ret1": ret,
            "ret5": close.pct_change(5),
            "vol10": ret.rolling(10).std(),
            "rsi": ind["RSI14"],
            "macd_h": ind["MACD_HIST"],
        }, index=ind.index)
        target = (close.shift(-1) > close).astype(int)
        vals = np.zeros(len(ind))
        min_train = max(60, int(params.get("min_train", 80)))
        refit_every = 20
        clf = None
        scaler = None
        for i in range(min_train, len(ind) - 1):
            if clf is None or (i - min_train) % refit_every == 0:
                # Only use rows <= i-1 where target(i-1) uses close(i), known at close of bar i!
                train_slice = slice(0, i)
                X_tr = feat.iloc[train_slice].dropna()
                y_tr = target.loc[X_tr.index]
                if len(X_tr) >= 30 and y_tr.nunique() == 2:
                    scaler = StandardScaler()
                    X_s = scaler.fit_transform(X_tr.values)
                    clf = LogisticRegression(C=0.5, max_iter=300)
                    clf.fit(X_s, y_tr.values)
            if clf is not None and scaler is not None:
                row_x = feat.iloc[i:i + 1]
                if not row_x.isna().any().any():
                    prob_up = float(clf.predict_proba(scaler.transform(row_x.values))[0, 1])
                    vals[i] = 1.0 if prob_up > 0.52 else 0.0
        sig = pd.Series(vals, index=ind.index)
    else:
        raise ValueError(f"Unknown strategy: {strategy}")

    return sig.fillna(0.0).clip(-1.0, 1.0)


def _apply_sl_tp_and_execute(
    close: pd.Series,
    raw_signal: pd.Series,
    tx_cost_bps: float,
    slippage_bps: float,
    position_size: float,
    stop_loss_pct: Optional[float],
    take_profit_pct: Optional[float],
    allow_short: bool = False,
) -> Tuple[pd.Series, pd.Series, List[Dict[str, Any]]]:
    """
    Execute signals computed at close t on bar t+1 (strict shift(1) — zero look-ahead bias).
    Tracks trade log, regional tx costs, slippage, stop-loss and take-profit exits.
    """
    sig = raw_signal.copy()
    if not allow_short:
        sig = sig.clip(0.0, 1.0)

    # STRICT t -> t+1 EXECUTION
    exec_signal = sig.shift(1).fillna(0.0)
    asset_ret = close.pct_change().fillna(0.0)
    cost_rate = (float(tx_cost_bps) + float(slippage_bps)) / 10000.0
    size = float(max(0.1, min(1.0, position_size)))

    dates = close.index
    prices = close.values
    es = exec_signal.values
    ar = asset_ret.values

    strat_rets = np.zeros(len(close))
    positions = np.zeros(len(close))
    trades: List[Dict[str, Any]] = []

    current_pos = 0.0
    entry_price = 0.0
    entry_date = None
    cum_trade_ret = 0.0

    for i in range(1, len(close)):
        desired = es[i]
        px = float(prices[i])
        prev_px = float(prices[i - 1])

        # Check stop-loss / take-profit intraday proxy using prev close return
        if current_pos != 0.0 and entry_price > 0:
            unreal = current_pos * (prev_px / entry_price - 1.0)
            if stop_loss_pct and unreal <= -abs(stop_loss_pct) / 100.0:
                desired = 0.0
            elif take_profit_pct and unreal >= abs(take_profit_pct) / 100.0:
                desired = 0.0

        turnover = abs(desired - current_pos) * size
        if desired != current_pos:
            if current_pos != 0.0 and entry_date is not None:
                pnl_pct = current_pos * (prev_px / entry_price - 1.0) * 100.0 - (cost_rate * 2 * 100.0)
                trades.append({
                    "entry_date": entry_date,
                    "exit_date": dates[i].strftime("%Y-%m-%d"),
                    "direction": "LONG" if current_pos > 0 else "SHORT",
                    "entry_price": round(entry_price, 4),
                    "exit_price": round(prev_px, 4),
                    "return_pct": round(float(pnl_pct), 3),
                })
            if desired != 0.0:
                entry_price = prev_px
                entry_date = dates[i].strftime("%Y-%m-%d")
                cum_trade_ret = 0.0
            else:
                entry_price = 0.0
                entry_date = None
            current_pos = desired

        r_bar = current_pos * size * ar[i] - turnover * cost_rate
        strat_rets[i] = r_bar
        positions[i] = current_pos * size
        cum_trade_ret += r_bar

    return pd.Series(strat_rets, index=dates), pd.Series(positions, index=dates), trades


def _compute_bt_metrics(rets: pd.Series, trades: List[Dict[str, Any]], rf_annual: float = 0.0) -> Dict[str, Any]:
    r = rets.dropna().astype(float)
    eq = (1.0 + r).cumprod()
    n_years = max(len(r) / TRADING_DAYS, 1e-6)
    total_ret = float(eq.iloc[-1] - 1.0)
    cagr = float(eq.iloc[-1] ** (1.0 / n_years) - 1.0) if eq.iloc[-1] > 0 else -1.0
    ann_vol = float(r.std(ddof=1) * np.sqrt(TRADING_DAYS))
    sharpe = (float(r.mean() * TRADING_DAYS) - rf_annual) / ann_vol if ann_vol > 1e-10 else 0.0
    down = r[r < 0]
    down_vol = float(down.std(ddof=1) * np.sqrt(TRADING_DAYS)) if len(down) > 2 else ann_vol
    sortino = (float(r.mean() * TRADING_DAYS) - rf_annual) / down_vol if down_vol > 1e-10 else 0.0

    dd = eq / eq.cummax() - 1.0
    max_dd = float(dd.min())
    calmar = cagr / abs(max_dd) if abs(max_dd) > 1e-6 else 0.0

    wins = [t["return_pct"] for t in trades if t["return_pct"] > 0]
    losses = [abs(t["return_pct"]) for t in trades if t["return_pct"] <= 0]
    win_rate = (len(wins) / len(trades) * 100.0) if trades else 0.0
    profit_factor = (sum(wins) / sum(losses)) if losses and sum(losses) > 0 else (99.9 if wins else 0.0)

    return {
        "total_return_pct": round(total_ret * 100, 2),
        "cagr_pct": round(cagr * 100, 2),
        "volatility_pct": round(ann_vol * 100, 2),
        "sharpe": round(sharpe, 3),
        "sortino": round(sortino, 3),
        "calmar": round(calmar, 3),
        "max_drawdown_pct": round(max_dd * 100, 2),
        "win_rate_pct": round(win_rate, 2),
        "profit_factor": round(float(profit_factor), 2),
        "trade_count": len(trades),
    }


def _monthly_heatmap(rets: pd.Series) -> Dict[str, Any]:
    monthly = (1.0 + rets).resample("ME").prod() - 1.0
    rows: Dict[int, Dict[int, float]] = {}
    for dt, val in monthly.items():
        y = int(dt.year)
        m = int(dt.month)
        rows.setdefault(y, {})[m] = round(float(val * 100), 2)
    years = sorted(rows.keys())
    months = list(range(1, 13))
    z = [[rows[y].get(m, None) for m in months] for y in years]
    return {"years": years, "months": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], "matrix": z}


def run_backtest(
    df: pd.DataFrame,
    strategy: str = "sma_crossover",
    params: Optional[Dict[str, Any]] = None,
    pair_close: Optional[pd.Series] = None,
    tx_cost_bps: float = 5.0,
    slippage_bps: float = 3.0,
    position_size: float = 1.0,
    stop_loss_pct: Optional[float] = None,
    take_profit_pct: Optional[float] = None,
    initial_capital: float = 100000.0,
    rf_pct: float = 0.0,
) -> Dict[str, Any]:
    """Run full backtest + walk-forward 70/30 OOS summary."""
    params = params or {}
    close = df["Close"].astype(float)
    raw_sig = generate_raw_signals(df, strategy, params, pair_close=pair_close)
    allow_short = strategy.lower() == "pairs_trading"
    strat_rets, pos, trades = _apply_sl_tp_and_execute(
        close, raw_sig, tx_cost_bps, slippage_bps, position_size, stop_loss_pct, take_profit_pct, allow_short=allow_short
    )

    bh_rets = close.pct_change().fillna(0.0)
    eq_strat = (1.0 + strat_rets).cumprod() * initial_capital
    eq_bh = (1.0 + bh_rets).cumprod() * initial_capital
    dd_strat = ((eq_strat / eq_strat.cummax() - 1.0) * 100.0).round(2)
    dd_bh = ((eq_bh / eq_bh.cummax() - 1.0) * 100.0).round(2)

    rf_ann = float(rf_pct) / 100.0
    metrics = _compute_bt_metrics(strat_rets, trades, rf_ann)
    bh_metrics = _compute_bt_metrics(bh_rets, [], rf_ann)

    # Walk-forward 70% in-sample / 30% out-of-sample split
    split_idx = int(len(strat_rets) * 0.7)
    is_metrics = _compute_bt_metrics(strat_rets.iloc[:split_idx], [], rf_ann)
    oos_metrics = _compute_bt_metrics(strat_rets.iloc[split_idx:], [], rf_ann)

    return {
        "strategy": strategy,
        "params": params,
        "n_obs": int(len(close)),
        "start_date": close.index.min().strftime("%Y-%m-%d"),
        "end_date": close.index.max().strftime("%Y-%m-%d"),
        "execution_rule": "Strictly NO look-ahead bias: signal computed at close(t), executed at bar(t+1).",
        "costs": {"tx_cost_bps": tx_cost_bps, "slippage_bps": slippage_bps, "position_size": position_size},
        "metrics": metrics,
        "buy_and_hold": bh_metrics,
        "walk_forward": {
            "split_date": close.index[split_idx].strftime("%Y-%m-%d") if split_idx < len(close) else None,
            "in_sample": is_metrics,
            "out_of_sample": oos_metrics,
        },
        "equity_curve": {
            "dates": [d.strftime("%Y-%m-%d") for d in close.index],
            "strategy": eq_strat.round(2).tolist(),
            "buy_and_hold": eq_bh.round(2).tolist(),
            "drawdown_pct": dd_strat.tolist(),
            "bh_drawdown_pct": dd_bh.tolist(),
            "position": pos.round(2).tolist(),
        },
        "monthly_returns": _monthly_heatmap(strat_rets),
        "trades": trades[-200:],
    }


def optimize_backtest_params(
    df: pd.DataFrame,
    strategy: str,
    tx_cost_bps: float = 5.0,
    slippage_bps: float = 3.0,
    rf_pct: float = 0.0,
) -> Dict[str, Any]:
    """Grid search parameters on first 70% (IS) and evaluate strictly on final 30% (OOS)."""
    split_idx = int(len(df) * 0.7)
    is_df = df.iloc[:split_idx]
    oos_df = df.iloc[split_idx:]
    if len(is_df) < 40 or len(oos_df) < 20:
        raise ValueError("Insufficient history for in-sample / out-of-sample parameter optimization.")

    grids: Dict[str, List[Dict[str, Any]]] = {
        "sma_crossover": [{"fast": f, "slow": s} for f in (5, 10, 15, 20) for s in (30, 50, 80, 100) if f < s],
        "ema_crossover": [{"fast": f, "slow": s} for f in (8, 12, 16) for s in (26, 40, 60) if f < s],
        "rsi_mean_reversion": [{"oversold": lo, "overbought": hi} for lo in (25, 30, 35) for hi in (65, 70, 75)],
        "bollinger_breakout": [{"window": w, "num_std": sd} for w in (15, 20, 30) for sd in (1.5, 2.0, 2.5)],
        "momentum": [{"lookback": lb} for lb in (10, 20, 30, 60, 90)],
        "macd": [{}],
    }
    candidates = grids.get(strategy.lower(), [{}])
    rows = []
    for p in candidates:
        res_is = run_backtest(is_df, strategy, p, tx_cost_bps=tx_cost_bps, slippage_bps=slippage_bps, rf_pct=rf_pct)
        res_oos = run_backtest(oos_df, strategy, p, tx_cost_bps=tx_cost_bps, slippage_bps=slippage_bps, rf_pct=rf_pct)
        rows.append({
            "params": p,
            "is_sharpe": res_is["metrics"]["sharpe"],
            "is_return_pct": res_is["metrics"]["total_return_pct"],
            "oos_sharpe": res_oos["metrics"]["sharpe"],
            "oos_return_pct": res_oos["metrics"]["total_return_pct"],
            "overfit_gap": round(res_is["metrics"]["sharpe"] - res_oos["metrics"]["sharpe"], 3),
        })

    rows.sort(key=lambda r: r["is_sharpe"], reverse=True)
    best = rows[0] if rows else None
    overfit_warning = bool(best and best["overfit_gap"] > 0.7)
    return {
        "strategy": strategy,
        "split_date": df.index[split_idx].strftime("%Y-%m-%d"),
        "best_in_sample": best,
        "overfit_warning": overfit_warning,
        "message": (
            f"Warning: IS Sharpe ({best['is_sharpe']}) exceeds OOS Sharpe ({best['oos_sharpe']}) by {best['overfit_gap']}. High overfitting risk!"
            if overfit_warning
            else "Out-of-sample degradation is within moderate bounds; always verify across multiple horizons."
        ) if best else "No grid candidates evaluated.",
        "results": rows,
    }
