"""Multi-method portfolio optimization engine with constraints, frontier, Monte Carlo & FX risk."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import leaves_list, linkage
from scipy.optimize import minimize
from scipy.spatial.distance import squareform

TRADING_DAYS = 252


def _ensure_psd(cov: np.ndarray, eps: float = 1e-8) -> np.ndarray:
    cov = 0.5 * (cov + cov.T)
    eigvals, eigvecs = np.linalg.eigh(cov)
    eigvals = np.maximum(eigvals, eps)
    return eigvecs @ np.diag(eigvals) @ eigvecs.T


def _build_constraints(
    n: int,
    min_w: float,
    max_w: float,
    country_map: Optional[Dict[str, str]] = None,
    symbols: Optional[List[str]] = None,
    max_country_w: Optional[float] = None,
):
    bounds = [(min_w, max_w) for _ in range(n)]
    constraints: List[Dict[str, Any]] = [{"type": "eq", "fun": lambda w: np.sum(w) - 1.0}]
    if max_country_w is not None and country_map and symbols:
        groups: Dict[str, List[int]] = {}
        for i, sym in enumerate(symbols):
            c = country_map.get(sym, "OTHER")
            groups.setdefault(c, []).append(i)
        if len(groups) > 1:
            for idxs in groups.values():
                if max_country_w * len(groups) >= 1.0 - 1e-6:
                    constraints.append(
                        {"type": "ineq", "fun": lambda w, ii=idxs: max_country_w - np.sum(w[ii])}
                    )
    return bounds, constraints


def _project_bounds(w: np.ndarray, min_w: float, max_w: float) -> np.ndarray:
    w = np.clip(w, min_w, max_w)
    s = np.sum(w)
    if s <= 0:
        return np.ones_like(w) / len(w)
    w = w / s
    # Iterative clip-renormalize
    for _ in range(10):
        over = w > max_w + 1e-9
        under = w < min_w - 1e-9
        if not np.any(over) and not np.any(under):
            break
        w = np.clip(w, min_w, max_w)
        free = (w > min_w + 1e-9) & (w < max_w - 1e-9)
        diff = 1.0 - np.sum(w)
        if np.any(free):
            w[free] += diff / np.sum(free)
        else:
            w = w / np.sum(w)
            break
    return w / np.sum(w)


def _optimize_min_var(cov: np.ndarray, bounds, constraints) -> np.ndarray:
    n = cov.shape[0]
    w0 = np.ones(n) / n
    res = minimize(
        lambda w: float(w @ cov @ w),
        w0,
        method="SLSQP",
        bounds=bounds,
        constraints=constraints,
        options={"ftol": 1e-10, "maxiter": 500},
    )
    return res.x if res.success else w0


def _optimize_max_sharpe(mu: np.ndarray, cov: np.ndarray, rf: float, bounds, constraints) -> np.ndarray:
    n = len(mu)
    w0 = np.ones(n) / n

    def neg_sharpe(w: np.ndarray) -> float:
        ret = float(w @ mu)
        vol = float(np.sqrt(max(w @ cov @ w, 1e-12)))
        return -(ret - rf) / vol

    res = minimize(
        neg_sharpe,
        w0,
        method="SLSQP",
        bounds=bounds,
        constraints=constraints,
        options={"ftol": 1e-10, "maxiter": 500},
    )
    return res.x if res.success else _optimize_min_var(cov, bounds, constraints)


def _optimize_mvo(mu: np.ndarray, cov: np.ndarray, rf: float, bounds, constraints, risk_aversion: float = 2.5) -> np.ndarray:
    n = len(mu)
    w0 = np.ones(n) / n
    res = minimize(
        lambda w: -(float(w @ mu) - 0.5 * risk_aversion * float(w @ cov @ w)),
        w0,
        method="SLSQP",
        bounds=bounds,
        constraints=constraints,
        options={"ftol": 1e-10, "maxiter": 500},
    )
    return res.x if res.success else w0


def _optimize_risk_parity(cov: np.ndarray, bounds, constraints) -> np.ndarray:
    n = cov.shape[0]
    w0 = np.ones(n) / n

    def obj(w: np.ndarray) -> float:
        pvar = float(w @ cov @ w)
        if pvar <= 1e-14:
            return 1e6
        rc = w * (cov @ w) / np.sqrt(pvar)
        target = np.sqrt(pvar) / n
        return float(np.sum((rc - target) ** 2))

    res = minimize(
        obj,
        w0,
        method="SLSQP",
        bounds=bounds,
        constraints=constraints,
        options={"ftol": 1e-12, "maxiter": 600},
    )
    return res.x if res.success else w0


def _get_ivp(cov: np.ndarray) -> np.ndarray:
    ivp = 1.0 / np.maximum(np.diag(cov), 1e-12)
    return ivp / ivp.sum()


def _get_cluster_var(cov: np.ndarray, items: List[int]) -> float:
    sub = cov[np.ix_(items, items)]
    w = _get_ivp(sub).reshape(-1, 1)
    return float((w.T @ sub @ w).item())


def _optimize_hrp(returns: pd.DataFrame, min_w: float, max_w: float) -> np.ndarray:
    n = returns.shape[1]
    if n == 1:
        return np.array([1.0])
    cov = _ensure_psd(returns.cov().values * TRADING_DAYS)
    corr = returns.corr().fillna(0.0).values
    corr = np.clip(corr, -1.0, 1.0)
    np.fill_diagonal(corr, 1.0)
    dist = np.sqrt(np.clip(0.5 * (1.0 - corr), 0.0, 1.0))
    np.fill_diagonal(dist, 0.0)
    condensed = squareform(dist, checks=False)
    link = linkage(condensed, method="single")
    order = list(leaves_list(link))

    weights = pd.Series(1.0, index=order, dtype=float)
    clusters = [order]
    while clusters:
        next_clusters = []
        for c in clusters:
            if len(c) > 1:
                mid = len(c) // 2
                left, right = c[:mid], c[mid:]
                v_l = _get_cluster_var(cov, left)
                v_r = _get_cluster_var(cov, right)
                alpha = 1.0 - v_l / max(v_l + v_r, 1e-12)
                weights[left] *= alpha
                weights[right] *= 1.0 - alpha
                next_clusters.extend([left, right])
        clusters = next_clusters

    w_arr = np.array([weights[i] for i in range(n)], dtype=float)
    return _project_bounds(w_arr, min_w, max_w)


def _optimize_black_litterman(
    mu_hist: np.ndarray,
    cov: np.ndarray,
    rf: float,
    bounds,
    constraints,
    tau: float = 0.05,
    delta: float = 2.5,
    views: Optional[Dict[str, float]] = None,
    symbols: Optional[List[str]] = None,
) -> Tuple[np.ndarray, np.ndarray]:
    n = len(mu_hist)
    w_mkt = np.ones(n) / n  # Equal market-cap proxy when live cap weights unavailable
    pi = delta * (cov @ w_mkt) + rf

    if views and symbols:
        p_rows = []
        q_vals = []
        for i, sym in enumerate(symbols):
            if sym in views and views[sym] is not None:
                row = np.zeros(n)
                row[i] = 1.0
                p_rows.append(row)
                q_vals.append(float(views[sym]))
        if p_rows:
            P = np.array(p_rows)
            Q = np.array(q_vals)
            omega = np.diag(np.diag(P @ (tau * cov) @ P.T))
            omega = np.maximum(omega, 1e-8)
            tau_cov_inv = np.linalg.inv(tau * cov)
            mid_inv = np.linalg.inv(tau_cov_inv + P.T @ np.linalg.inv(omega) @ P)
            mu_bl = mid_inv @ (tau_cov_inv @ pi + P.T @ np.linalg.inv(omega) @ Q)
        else:
            mu_bl = 0.5 * pi + 0.5 * mu_hist
    else:
        # Shrink sample means toward equilibrium prior for stability
        mu_bl = 0.6 * pi + 0.4 * mu_hist

    w = _optimize_max_sharpe(mu_bl, cov, rf, bounds, constraints)
    return w, mu_bl


def _optimize_cvar(returns: pd.DataFrame, bounds, constraints, alpha: float = 0.95) -> np.ndarray:
    """Minimize empirical CVaR(alpha) using smooth Rockafellar-Uryasev formulation."""
    R = returns.values  # (T, N)
    T, N = R.shape
    w0 = np.ones(N) / N

    def cvar_obj(w: np.ndarray) -> float:
        losses = -(R @ w)
        var_q = np.quantile(losses, alpha)
        tail = losses[losses >= var_q]
        return float(np.mean(tail)) if len(tail) else float(var_q)

    res = minimize(
        cvar_obj,
        w0,
        method="SLSQP",
        bounds=bounds,
        constraints=constraints,
        options={"ftol": 1e-8, "maxiter": 300},
    )
    return res.x if res.success else _optimize_min_var(_ensure_psd(returns.cov().values * TRADING_DAYS), bounds, constraints)


def compute_portfolio_metrics(
    port_rets: pd.Series,
    rf_annual: float,
    bench_rets: Optional[pd.Series] = None,
) -> Dict[str, Any]:
    r = port_rets.dropna().astype(float)
    if len(r) < 5:
        return {}
    ann_ret = float(r.mean() * TRADING_DAYS)
    ann_vol = float(r.std(ddof=1) * np.sqrt(TRADING_DAYS))
    sharpe = (ann_ret - rf_annual) / ann_vol if ann_vol > 1e-10 else 0.0

    downside = r[r < 0]
    down_vol = float(downside.std(ddof=1) * np.sqrt(TRADING_DAYS)) if len(downside) > 2 else ann_vol
    sortino = (ann_ret - rf_annual) / down_vol if down_vol > 1e-10 else 0.0

    cum = np.exp(r.cumsum())
    running_max = cum.cummax()
    dd = (cum / running_max) - 1.0
    max_dd = float(dd.min())
    total_ret = float(cum.iloc[-1] - 1.0)

    var_95 = float(np.quantile(r, 0.05))
    cvar_95 = float(r[r <= var_95].mean()) if (r <= var_95).any() else var_95
    var_99 = float(np.quantile(r, 0.01))
    cvar_99 = float(r[r <= var_99].mean()) if (r <= var_99).any() else var_99

    beta = None
    if bench_rets is not None and len(bench_rets) > 10:
        aligned = pd.concat([r.rename("p"), bench_rets.rename("b")], axis=1).dropna()
        if len(aligned) > 10:
            var_b = float(np.var(aligned["b"], ddof=1))
            if var_b > 1e-12:
                beta = float(np.cov(aligned["p"], aligned["b"], ddof=1)[0, 1] / var_b)

    return {
        "expected_return_pct": round(ann_ret * 100, 2),
        "volatility_pct": round(ann_vol * 100, 2),
        "total_return_pct": round(total_ret * 100, 2),
        "sharpe": round(sharpe, 3),
        "sortino": round(sortino, 3),
        "max_drawdown_pct": round(max_dd * 100, 2),
        "var_95_daily_pct": round(var_95 * 100, 2),
        "cvar_95_daily_pct": round(cvar_95 * 100, 2),
        "var_99_daily_pct": round(var_99 * 100, 2),
        "cvar_99_daily_pct": round(cvar_99 * 100, 2),
        "beta": round(beta, 3) if beta is not None else None,
        "calmar": round((ann_ret / abs(max_dd)), 3) if abs(max_dd) > 1e-6 else None,
    }


def run_portfolio_optimization(
    returns: pd.DataFrame,
    method: str = "max_sharpe",
    rf_pct: float = 4.3,
    min_weight: float = 0.0,
    max_weight: float = 1.0,
    max_country_weight: Optional[float] = None,
    country_map: Optional[Dict[str, str]] = None,
    currency_map: Optional[Dict[str, str]] = None,
    bench_returns: Optional[pd.Series] = None,
    bl_views_pct: Optional[Dict[str, float]] = None,
    mc_sims: int = 300,
    mc_days: int = 252,
    seed: int = 42,
) -> Dict[str, Any]:
    """Run all 8 portfolio optimization methods and return rich analytics for the selected one."""
    syms = list(returns.columns)
    n = len(syms)
    if n < 2:
        raise ValueError("Portfolio optimization requires at least 2 banks.")
    if len(returns) < 15:
        raise ValueError(f"Insufficient overlapping observations ({len(returns)}); need at least 15.")

    min_w = float(max(0.0, min(min_weight, 1.0 / n)))
    max_w = float(min(1.0, max(max_weight, 1.0 / n)))
    rf = float(rf_pct) / 100.0

    mu = returns.mean().values * TRADING_DAYS
    cov = _ensure_psd(returns.cov().values * TRADING_DAYS)
    bounds, constraints = _build_constraints(n, min_w, max_w, country_map, syms, max_country_w=max_country_weight)

    bl_views = {k: v / 100.0 for k, v in bl_views_pct.items()} if bl_views_pct else None
    w_bl, mu_bl = _optimize_black_litterman(mu, cov, rf, bounds, constraints, views=bl_views, symbols=syms)

    methods_map: Dict[str, np.ndarray] = {
        "equal_weight": np.ones(n) / n,
        "min_variance": _optimize_min_var(cov, bounds, constraints),
        "max_sharpe": _optimize_max_sharpe(mu, cov, rf, bounds, constraints),
        "mvo": _optimize_mvo(mu, cov, rf, bounds, constraints),
        "risk_parity": _optimize_risk_parity(cov, bounds, constraints),
        "hrp": _optimize_hrp(returns, min_w, max_w),
        "black_litterman": w_bl,
        "cvar": _optimize_cvar(returns, bounds, constraints),
    }

    # Ensure strictly normalized
    for k in list(methods_map.keys()):
        w = np.maximum(methods_map[k], 0.0)
        methods_map[k] = w / max(w.sum(), 1e-12)

    method_key = method.lower()
    if method_key not in methods_map:
        method_key = "max_sharpe"

    comparison = {}
    for m_name, w_arr in methods_map.items():
        pr = pd.Series(returns.values @ w_arr, index=returns.index)
        metrics = compute_portfolio_metrics(pr, rf, bench_returns)
        comparison[m_name] = {
            "weights": {syms[i]: round(float(w_arr[i]), 5) for i in range(n)},
            "metrics": metrics,
        }

    selected_w = methods_map[method_key]
    selected_port_rets = pd.Series(returns.values @ selected_w, index=returns.index)
    selected_metrics = comparison[method_key]["metrics"]

    # Efficient frontier cloud + curve
    rng = np.random.default_rng(seed)
    cloud_rets, cloud_vols, cloud_sharpes = [], [], []
    n_cloud = 600
    for _ in range(n_cloud):
        rw = rng.dirichlet(np.ones(n))
        rw = _project_bounds(rw, min_w, max_w)
        r_a = float(rw @ mu)
        v_a = float(np.sqrt(max(rw @ cov @ rw, 1e-12)))
        cloud_rets.append(round(r_a * 100, 3))
        cloud_vols.append(round(v_a * 100, 3))
        cloud_sharpes.append(round((r_a - rf) / v_a, 3))

    # Trace frontier line
    frontier_vols, frontier_rets = [], []
    min_r, max_r = float(np.min(mu)), float(np.max(mu))
    if max_r - min_r > 1e-4:
        for tr in np.linspace(min_r, max_r, 20):
            cons = constraints + [{"type": "eq", "fun": lambda w, t=tr: float(w @ mu) - t}]
            res = minimize(
                lambda w: float(w @ cov @ w),
                np.ones(n) / n,
                method="SLSQP",
                bounds=bounds,
                constraints=cons,
                options={"ftol": 1e-9, "maxiter": 250},
            )
            if res.success:
                frontier_rets.append(round(float(res.x @ mu) * 100, 3))
                frontier_vols.append(round(float(np.sqrt(max(res.x @ cov @ res.x, 1e-12))) * 100, 3))

    # CML line from (0, rf) through max_sharpe portfolio
    ms_metrics = comparison["max_sharpe"]["metrics"]
    cml_max_vol = max(cloud_vols + [ms_metrics.get("volatility_pct", 20.0)]) * 1.15
    cml = {
        "vol_pct": [0.0, round(cml_max_vol, 2)],
        "ret_pct": [
            round(rf_pct, 2),
            round(rf_pct + ms_metrics.get("sharpe", 0.0) * cml_max_vol, 2),
        ],
    }

    # Monte Carlo fan chart (geometric Brownian motion on selected portfolio)
    daily_mu = float(selected_port_rets.mean())
    daily_sig = float(selected_port_rets.std(ddof=1))
    horizon_days = min(mc_days, 504)
    shocks = rng.normal(daily_mu, daily_sig, size=(mc_sims, horizon_days))
    paths = np.exp(np.cumsum(shocks, axis=1)) * 100.0  # start at 100
    days_axis = list(range(1, horizon_days + 1))
    mc_fan = {
        "days": days_axis,
        "p5": [round(float(x), 2) for x in np.percentile(paths, 5, axis=0)],
        "p25": [round(float(x), 2) for x in np.percentile(paths, 25, axis=0)],
        "p50": [round(float(x), 2) for x in np.percentile(paths, 50, axis=0)],
        "p75": [round(float(x), 2) for x in np.percentile(paths, 75, axis=0)],
        "p95": [round(float(x), 2) for x in np.percentile(paths, 95, axis=0)],
        "prob_loss_pct": round(float(np.mean(paths[:, -1] < 100.0) * 100), 2),
        "n_sims": mc_sims,
        "seed": seed,
    }

    # Correlation matrix & rolling pairwise avg correlation
    corr_df = returns.corr().round(3)
    rolling_win = min(60, max(15, len(returns) // 4))
    rolling_corr_dates = []
    rolling_corr_vals = []
    if n >= 2 and len(returns) > rolling_win:
        rc = returns.rolling(rolling_win).corr()
        for dt in returns.index[rolling_win - 1:]:
            try:
                mat = rc.loc[dt].values
                upper = mat[np.triu_indices(n, k=1)]
                val = float(np.nanmean(upper))
                if not np.isnan(val):
                    rolling_corr_dates.append(dt.strftime("%Y-%m-%d"))
                    rolling_corr_vals.append(round(val, 3))
            except Exception:
                continue

    # Exposure breakdown
    country_exposure: Dict[str, float] = {}
    currency_exposure: Dict[str, float] = {}
    for i, sym in enumerate(syms):
        w_pct = float(selected_w[i] * 100)
        c = (country_map or {}).get(sym, "UNKNOWN")
        ccy = (currency_map or {}).get(sym, "USD")
        country_exposure[c] = round(country_exposure.get(c, 0.0) + w_pct, 2)
        currency_exposure[ccy] = round(currency_exposure.get(ccy, 0.0) + w_pct, 2)

    # Asset individual stats table
    asset_stats = []
    for i, sym in enumerate(syms):
        s_ret = returns[sym]
        m = compute_portfolio_metrics(s_ret, rf, bench_returns)
        asset_stats.append({
            "symbol": sym,
            "region": (country_map or {}).get(sym, "N/A"),
            "currency": (currency_map or {}).get(sym, "N/A"),
            "weight_pct": round(float(selected_w[i] * 100), 2),
            **m,
        })

    # Cumulative equity curve for selected portfolio vs equal weight
    eq_w = methods_map["equal_weight"]
    eq_rets = pd.Series(returns.values @ eq_w, index=returns.index)
    cum_sel = (np.exp(selected_port_rets.cumsum()) * 100).round(2)
    cum_eq = (np.exp(eq_rets.cumsum()) * 100).round(2)

    return {
        "selected_method": method_key,
        "rf_pct": rf_pct,
        "n_obs": int(len(returns)),
        "start_date": returns.index.min().strftime("%Y-%m-%d"),
        "end_date": returns.index.max().strftime("%Y-%m-%d"),
        "symbols": syms,
        "weights": {syms[i]: round(float(selected_w[i]), 5) for i in range(n)},
        "metrics": selected_metrics,
        "comparison": comparison,
        "asset_stats": asset_stats,
        "bl_implied_returns_pct": {syms[i]: round(float(mu_bl[i] * 100), 2) for i in range(n)},
        "efficient_frontier": {
            "cloud": {"vol_pct": cloud_vols, "ret_pct": cloud_rets, "sharpe": cloud_sharpes},
            "curve": {"vol_pct": frontier_vols, "ret_pct": frontier_rets},
            "cml": cml,
        },
        "correlation": {
            "symbols": syms,
            "matrix": corr_df.values.tolist(),
        },
        "rolling_correlation": {
            "window": rolling_win,
            "dates": rolling_corr_dates,
            "avg_corr": rolling_corr_vals,
        },
        "cumulative_curve": {
            "dates": [d.strftime("%Y-%m-%d") for d in returns.index],
            "selected": cum_sel.tolist(),
            "equal_weight": cum_eq.tolist(),
        },
        "monte_carlo": mc_fan,
        "country_exposure_pct": country_exposure,
        "currency_exposure_pct": currency_exposure,
        "seed": seed,
    }
