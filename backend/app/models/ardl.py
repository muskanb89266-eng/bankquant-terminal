"""ARDL (Autoregressive Distributed Lag) engine with auto-lag AIC/BIC, Pesaran bounds test, ECM & diagnostics."""
from __future__ import annotations

import warnings
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from statsmodels.stats.diagnostic import acorr_breusch_godfrey, breaks_cusumolsresid, het_breuschpagan
from statsmodels.stats.stattools import jarque_bera

from app.models.stationarity import run_stationarity_tests

# Pesaran, Shin & Smith (2001) Case III (unrestricted intercept, no trend) 5% approximate bounds: k -> (I0, I1)
PESARAN_BOUNDS_5PCT: Dict[int, Tuple[float, float]] = {
    1: (4.94, 5.73),
    2: (3.79, 4.85),
    3: (3.23, 4.35),
    4: (2.86, 4.01),
    5: (2.62, 3.79),
    6: (2.45, 3.61),
    7: (2.32, 3.50),
}
PESARAN_BOUNDS_10PCT: Dict[int, Tuple[float, float]] = {
    1: (4.04, 4.78),
    2: (3.17, 4.14),
    3: (2.72, 3.77),
    4: (2.45, 3.52),
    5: (2.26, 3.35),
    6: (2.12, 3.23),
    7: (2.03, 3.13),
}
PESARAN_BOUNDS_1PCT: Dict[int, Tuple[float, float]] = {
    1: (6.84, 7.84),
    2: (5.15, 6.36),
    3: (4.29, 5.61),
    4: (3.74, 5.06),
    5: (3.41, 4.68),
    6: (3.15, 4.43),
    7: (2.96, 4.26),
}


def _build_ardl_design(
    y: pd.Series, X: pd.DataFrame, p: int, q: int
) -> Tuple[pd.Series, pd.DataFrame]:
    """Construct design matrix for ARDL(p, q, ..., q) in levels."""
    cols: Dict[str, pd.Series] = {}
    for lag in range(1, p + 1):
        cols[f"{y.name}_L{lag}"] = y.shift(lag)
    for col in X.columns:
        for lag in range(0, q + 1):
            cols[f"{col}_L{lag}"] = X[col].shift(lag)
    design = pd.DataFrame(cols, index=y.index)
    joined = pd.concat([y.rename("__Y__"), design], axis=1).dropna()
    return joined["__Y__"], joined.drop(columns=["__Y__"])


def _build_ecm_design(
    y: pd.Series, X: pd.DataFrame, p: int, q: int
) -> Tuple[pd.Series, pd.DataFrame, List[str]]:
    """Construct conditional ECM (unrestricted) regression for Pesaran bounds test."""
    dy = y.diff()
    cols: Dict[str, pd.Series] = {f"__LVL_Y_L1": y.shift(1)}
    level_names = ["__LVL_Y_L1"]
    for col in X.columns:
        nm = f"__LVL_{col}_L1"
        cols[nm] = X[col].shift(1)
        level_names.append(nm)
    for lag in range(1, p):
        cols[f"d_{y.name}_L{lag}"] = dy.shift(lag)
    for col in X.columns:
        dx = X[col].diff()
        for lag in range(0, q):
            cols[f"d_{col}_L{lag}"] = dx.shift(lag)
    design = pd.DataFrame(cols, index=y.index)
    joined = pd.concat([dy.rename("__DY__"), design], axis=1).dropna()
    return joined["__DY__"], joined.drop(columns=["__DY__"]), level_names


def run_ardl_analysis(
    df_levels: pd.DataFrame,
    dependent_col: str,
    exog_cols: List[str],
    max_p: int = 4,
    max_q: int = 4,
    ic: str = "aic",
    forecast_steps: int = 10,
    use_log_levels: bool = True,
) -> Dict[str, Any]:
    """
    Fit ARDL(p, q) with AIC/BIC lag selection, Pesaran bounds test, long/short-run
    coefficients, ECT, residual diagnostics, CUSUM stability, and forecast CI.
    """
    cols = [dependent_col] + [c for c in exog_cols if c != dependent_col and c in df_levels.columns]
    if dependent_col not in df_levels.columns or len(cols) < 2:
        raise ValueError("ARDL requires a dependent bank and at least 1 explanatory variable.")

    data = df_levels[cols].dropna().astype(float)
    if len(data) < 35:
        raise ValueError(f"Insufficient overlapping observations ({len(data)}); need at least 35.")

    # Convert strictly positive series to log-levels for elasticity interpretation
    transformed = pd.DataFrame(index=data.index)
    log_flags: Dict[str, bool] = {}
    for c in cols:
        if use_log_levels and (data[c] > 0).all():
            transformed[c] = np.log(data[c])
            log_flags[c] = True
        else:
            transformed[c] = data[c]
            log_flags[c] = False

    # Pre-model stationarity checks (ADF & KPSS on levels and first differences)
    stationarity = []
    for c in cols:
        lvl_test = run_stationarity_tests(transformed[c], name=c)
        diff_test = run_stationarity_tests(transformed[c].diff().dropna(), name=f"Δ{c}")
        stationarity.append({
            "variable": c,
            "log_transformed": log_flags[c],
            "level": lvl_test,
            "first_diff": diff_test,
        })

    y = transformed[dependent_col].rename(dependent_col)
    X = transformed[[c for c in cols if c != dependent_col]]
    k = len(X.columns)

    # Cap lags safely for sample size
    eff_max_p = max(1, min(max_p, len(data) // 12, 5))
    eff_max_q = max(1, min(max_q, len(data) // 12, 5))
    criterion = "bic" if ic.lower() == "bic" else "aic"

    best_score = np.inf
    best_pq = (1, 1)
    best_model = None
    best_y_fit = None
    best_X_fit = None
    lag_grid: List[Dict[str, Any]] = []

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for p in range(1, eff_max_p + 1):
            for q in range(0, eff_max_q + 1):
                y_d, X_d = _build_ardl_design(y, X, p, q)
                if len(y_d) <= X_d.shape[1] + 10:
                    continue
                X_c = sm.add_constant(X_d, has_constant="add")
                try:
                    mod = sm.OLS(y_d, X_c).fit()
                    score = float(mod.bic if criterion == "bic" else mod.aic)
                    lag_grid.append({
                        "p": p,
                        "q": q,
                        "aic": round(float(mod.aic), 2),
                        "bic": round(float(mod.bic), 2),
                        "adj_r2": round(float(mod.rsquared_adj), 4),
                    })
                    if score < best_score:
                        best_score = score
                        best_pq = (p, q)
                        best_model = mod
                        best_y_fit = y_d
                        best_X_fit = X_c
                except Exception:
                    continue

    if best_model is None or best_y_fit is None or best_X_fit is None:
        raise ValueError("ARDL model failed to converge with the selected variables.")

    best_p, best_q = best_pq
    params = best_model.params
    pvals = best_model.pvalues
    bse = best_model.bse

    # AR sum & long-run multipliers theta_j = sum(beta_j,l) / (1 - sum(phi_i))
    phi_sum = sum(float(params.get(f"{dependent_col}_L{lag}", 0.0)) for lag in range(1, best_p + 1))
    denom = 1.0 - phi_sum
    long_run_coeffs: List[Dict[str, Any]] = []
    for c in X.columns:
        beta_sum = sum(float(params.get(f"{c}_L{lag}", 0.0)) for lag in range(0, best_q + 1))
        lr_val = beta_sum / denom if abs(denom) > 1e-6 else np.nan
        # Delta-method approximate SE (simplified diagonal sum)
        se_sum = np.sqrt(sum(float(bse.get(f"{c}_L{lag}", 0.0)) ** 2 for lag in range(0, best_q + 1)))
        lr_se = se_sum / abs(denom) if abs(denom) > 1e-6 else np.nan
        t_stat = (lr_val / lr_se) if (lr_se and not np.isnan(lr_se) and lr_se > 1e-10) else np.nan
        df_resid = max(int(best_model.df_resid), 1)
        p_approx = float(2 * (1 - stats.t.cdf(abs(t_stat), df_resid))) if not np.isnan(t_stat) else np.nan
        long_run_coeffs.append({
            "variable": c,
            "coefficient": None if np.isnan(lr_val) else round(float(lr_val), 4),
            "std_error": None if np.isnan(lr_se) else round(float(lr_se), 4),
            "t_stat": None if np.isnan(t_stat) else round(float(t_stat), 3),
            "p_value": None if np.isnan(p_approx) else round(float(p_approx), 5),
            "significant_5pct": bool(not np.isnan(p_approx) and p_approx < 0.05),
        })

    # Short-run table
    short_run_coeffs: List[Dict[str, Any]] = []
    for name in params.index:
        short_run_coeffs.append({
            "term": str(name),
            "coefficient": round(float(params[name]), 5),
            "std_error": round(float(bse[name]), 5),
            "t_stat": round(float(best_model.tvalues[name]), 3),
            "p_value": round(float(pvals[name]), 5),
            "significant_5pct": bool(pvals[name] < 0.05),
        })

    # Conditional ECM & Pesaran Bounds F-test
    bounds_test: Dict[str, Any] = {"available": False}
    ect_value: Optional[float] = None
    ect_pval: Optional[float] = None
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            dy_e, X_e, lvl_names = _build_ecm_design(y, X, best_p, best_q)
            X_ec = sm.add_constant(X_e, has_constant="add")
            ecm_mod = sm.OLS(dy_e, X_ec).fit()
            ect_value = round(float(ecm_mod.params.get("__LVL_Y_L1", 0.0)), 5)
            ect_pval = round(float(ecm_mod.pvalues.get("__LVL_Y_L1", 1.0)), 5)

            # Wald F-test that all lagged level coefficients == 0
            r_mat = np.zeros((len(lvl_names), len(ecm_mod.params)))
            for i, nm in enumerate(lvl_names):
                idx = list(ecm_mod.params.index).index(nm)
                r_mat[i, idx] = 1.0
            wald = ecm_mod.f_test(r_mat)
            f_stat = float(np.asarray(wald.fvalue).item())
            k_key = max(1, min(k, 7))
            i0_5, i1_5 = PESARAN_BOUNDS_5PCT[k_key]
            i0_10, i1_10 = PESARAN_BOUNDS_10PCT[k_key]
            i0_1, i1_1 = PESARAN_BOUNDS_1PCT[k_key]
            if f_stat > i1_5:
                verdict = "Cointegrated (long-run relationship exists at 5%)"
                coint = True
            elif f_stat < i0_5:
                verdict = "No cointegration (fail to reject H0 at 5%)"
                coint = False
            else:
                verdict = "Inconclusive (F-stat falls between I(0) and I(1) bounds)"
                coint = None
            bounds_test = {
                "available": True,
                "f_stat": round(f_stat, 3),
                "k": k,
                "bounds_10pct": {"I0": i0_10, "I1": i1_10},
                "bounds_5pct": {"I0": i0_5, "I1": i1_5},
                "bounds_1pct": {"I0": i0_1, "I1": i1_1},
                "cointegrated_5pct": coint,
                "verdict": verdict,
                "ect_coeff": ect_value,
                "ect_p_value": ect_pval,
            }
        except Exception as exc:
            bounds_test = {"available": False, "error": str(exc)}

    # Residual diagnostics
    resid = best_model.resid
    diagnostics: Dict[str, Any] = {}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            bg_stat, bg_p, _, _ = acorr_breusch_godfrey(best_model, nlags=min(4, max(1, len(resid) // 15)))
            diagnostics["breusch_godfrey"] = {
                "test": "Breusch-Godfrey (Serial Correlation)",
                "stat": round(float(bg_stat), 4),
                "p_value": round(float(bg_p), 5),
                "pass_5pct": bool(bg_p >= 0.05),
                "note": "No serial correlation" if bg_p >= 0.05 else "Autocorrelation detected",
            }
        except Exception:
            pass
        try:
            bp_stat, bp_p, _, _ = het_breuschpagan(resid, best_X_fit)
            diagnostics["breusch_pagan"] = {
                "test": "Breusch-Pagan (Heteroskedasticity)",
                "stat": round(float(bp_stat), 4),
                "p_value": round(float(bp_p), 5),
                "pass_5pct": bool(bp_p >= 0.05),
                "note": "Homoskedastic residuals" if bp_p >= 0.05 else "Heteroskedasticity detected",
            }
        except Exception:
            pass
        try:
            jb_stat, jb_p, skew, kurt = jarque_bera(resid)
            diagnostics["jarque_bera"] = {
                "test": "Jarque-Bera (Normality)",
                "stat": round(float(jb_stat), 4),
                "p_value": round(float(jb_p), 5),
                "skew": round(float(skew), 3),
                "kurtosis": round(float(kurt), 3),
                "pass_5pct": bool(jb_p >= 0.05),
                "note": "Residuals near-normal" if jb_p >= 0.05 else "Fat tails / non-normal residuals (common in equities)",
            }
        except Exception:
            pass
        try:
            cusum_stat, cusum_p, _ = breaks_cusumolsresid(resid, ddof=best_X_fit.shape[1])
            diagnostics["cusum"] = {
                "test": "CUSUM (Parameter Stability)",
                "stat": round(float(cusum_stat), 4),
                "p_value": round(float(cusum_p), 5),
                "pass_5pct": bool(cusum_p >= 0.05),
                "note": "Stable coefficients" if cusum_p >= 0.05 else "Potential structural break detected",
            }
        except Exception:
            pass

    # CUSUM plotted series with 5% bands
    n_res = len(resid)
    sigma_r = float(np.std(resid, ddof=1)) or 1e-8
    cusum_series = (np.cumsum(resid.values) / (sigma_r * np.sqrt(n_res))).tolist()
    cusum_t = np.linspace(0, 1, n_res)
    cusum_upper = (0.948 * (1 + 2 * cusum_t)).tolist()
    cusum_lower = (-0.948 * (1 + 2 * cusum_t)).tolist()

    # Actual vs fitted (in original price scale if log transformed)
    is_y_log = log_flags[dependent_col]
    actual_vals = np.exp(best_y_fit.values) if is_y_log else best_y_fit.values
    fitted_vals = np.exp(best_model.fittedvalues.values) if is_y_log else best_model.fittedvalues.values

    # Iterative h-step forecast holding exogenous variables at last observed level
    last_y = list(y.iloc[-best_p:].values)
    last_X_vals = {c: list(X[c].iloc[-(best_q + 1):].values) for c in X.columns}
    resid_se = float(np.sqrt(best_model.mse_resid))
    fc_vals, fc_lo, fc_hi, fc_dates = [], [], [], []
    last_dt = y.index[-1]
    for step in range(1, forecast_steps + 1):
        row = {"const": 1.0}
        for lag in range(1, best_p + 1):
            row[f"{dependent_col}_L{lag}"] = last_y[-lag]
        for c in X.columns:
            for lag in range(0, best_q + 1):
                arr = last_X_vals[c]
                row[f"{c}_L{lag}"] = arr[-1 - lag] if (lag + 1) <= len(arr) else arr[0]
        x_vec = np.array([row.get(col, 0.0) for col in best_X_fit.columns])
        pred = float(x_vec @ params.values)
        ci_half = 1.96 * resid_se * np.sqrt(step)
        last_y.append(pred)
        fc_dt = last_dt + pd.offsets.BDay(step)
        fc_dates.append(fc_dt.strftime("%Y-%m-%d"))
        if is_y_log:
            fc_vals.append(round(float(np.exp(pred)), 4))
            fc_lo.append(round(float(np.exp(pred - ci_half)), 4))
            fc_hi.append(round(float(np.exp(pred + ci_half)), 4))
        else:
            fc_vals.append(round(pred, 4))
            fc_lo.append(round(pred - ci_half, 4))
            fc_hi.append(round(pred + ci_half, 4))

    # Plain-English interpretation
    interp_lines = [
        f"Selected ARDL({best_p}, {best_q}) by minimizing {criterion.upper()} ({best_score:.2f}) across {int(best_model.nobs)} observations (Adj. R² = {best_model.rsquared_adj:.3f})."
    ]
    if bounds_test.get("available"):
        interp_lines.append(
            f"Pesaran Bounds Test: F = {bounds_test['f_stat']} vs 5% bounds [{bounds_test['bounds_5pct']['I0']}, {bounds_test['bounds_5pct']['I1']}] → {bounds_test['verdict']}."
        )
        if ect_value is not None and ect_value < 0:
            pct_adj = abs(ect_value) * 100
            interp_lines.append(
                f"Error Correction Term (ECT) = {ect_value:.4f} (p = {ect_pval}): about {pct_adj:.1f}% of any short-run disequilibrium corrects back toward long-run equilibrium each trading day."
            )
        elif ect_value is not None:
            interp_lines.append(
                f"Error Correction Term (ECT) = {ect_value:.4f} is non-negative, indicating no stable mean-reverting convergence."
            )
    sig_lr = [r for r in long_run_coeffs if r.get("significant_5pct") and r.get("coefficient") is not None]
    if sig_lr:
        drivers = ", ".join([f"{r['variable']} ({r['coefficient']:+.3f})" for r in sig_lr])
        interp_lines.append(f"Statistically significant long-run drivers (5%): {drivers}.")
    else:
        interp_lines.append("No individual explanatory variable reached 5% long-run significance on this horizon.")

    return {
        "dependent": dependent_col,
        "exogenous": list(X.columns),
        "selected_order": {"p": best_p, "q": best_q, "criterion": criterion.upper()},
        "n_obs": int(best_model.nobs),
        "start_date": best_y_fit.index.min().strftime("%Y-%m-%d"),
        "end_date": best_y_fit.index.max().strftime("%Y-%m-%d"),
        "log_transformed": is_y_log,
        "fit_stats": {
            "r2": round(float(best_model.rsquared), 4),
            "adj_r2": round(float(best_model.rsquared_adj), 4),
            "aic": round(float(best_model.aic), 2),
            "bic": round(float(best_model.bic), 2),
            "durbin_watson": round(float(sm.stats.stattools.durbin_watson(resid)), 3),
            "f_stat": round(float(best_model.fvalue), 2) if best_model.fvalue is not None else None,
            "f_pvalue": round(float(best_model.f_pvalue), 6) if best_model.f_pvalue is not None else None,
        },
        "stationarity": stationarity,
        "bounds_test": bounds_test,
        "long_run_coefficients": long_run_coeffs,
        "short_run_coefficients": short_run_coeffs,
        "diagnostics": diagnostics,
        "cusum_plot": {
            "dates": [d.strftime("%Y-%m-%d") for d in best_y_fit.index],
            "cusum": [round(float(v), 4) for v in cusum_series],
            "upper": [round(float(v), 4) for v in cusum_upper],
            "lower": [round(float(v), 4) for v in cusum_lower],
        },
        "actual_vs_fitted": {
            "dates": [d.strftime("%Y-%m-%d") for d in best_y_fit.index],
            "actual": [round(float(v), 4) for v in actual_vals],
            "fitted": [round(float(v), 4) for v in fitted_vals],
        },
        "forecast": {
            "dates": fc_dates,
            "mean": fc_vals,
            "lower_95": fc_lo,
            "upper_95": fc_hi,
        },
        "lag_grid": sorted(lag_grid, key=lambda r: r[criterion])[:12],
        "interpretation": " ".join(interp_lines),
    }
