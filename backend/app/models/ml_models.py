"""ML Lab (TimeSeriesSplit only), VAR (Granger + IRF), VECM (Johansen), and GARCH(1,1)."""
from __future__ import annotations

import warnings
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, GradientBoostingRegressor, RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import TimeSeriesSplit
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor
from statsmodels.tsa.api import VAR
from statsmodels.tsa.vector_ar.vecm import VECM, coint_johansen

from app.models.technicals import compute_indicators

try:
    from arch import arch_model
except Exception:
    arch_model = None


def build_ml_features(
    df: pd.DataFrame,
    target_horizon: int = 1,
    sentiment_score: Optional[float] = None,
    health_score: Optional[float] = None,
) -> pd.DataFrame:
    """Build strictly backward-looking features for next-day/week bank prediction."""
    ind = compute_indicators(df)
    close = ind["Close"].astype(float)
    vol = ind["Volume"].astype(float).replace(0, np.nan)
    ret = np.log(close / close.shift(1))

    feat = pd.DataFrame(index=ind.index)
    feat["ret_lag1"] = ret
    feat["ret_lag2"] = ret.shift(1)
    feat["ret_lag3"] = ret.shift(2)
    feat["ret_lag5"] = ret.shift(4)
    feat["mom_5"] = np.log(close / close.shift(5))
    feat["mom_10"] = np.log(close / close.shift(10))
    feat["mom_20"] = np.log(close / close.shift(20))
    feat["vol_10"] = ret.rolling(10).std()
    feat["vol_20"] = ret.rolling(20).std()
    feat["rsi_14"] = ind["RSI14"]
    feat["macd_hist"] = ind["MACD_HIST"]
    feat["bb_pos"] = (close - ind["BB_LOWER"]) / (ind["BB_UPPER"] - ind["BB_LOWER"]).replace(0, np.nan)
    feat["vol_chg_5"] = vol.pct_change(5).clip(-5, 5).fillna(0.0)
    feat["sma_ratio_20_50"] = (ind["SMA20"] / ind["SMA50"]) - 1.0
    feat["dow"] = pd.to_datetime(ind.index).dayofweek.astype(float)
    feat["month"] = pd.to_datetime(ind.index).month.astype(float)
    if sentiment_score is not None:
        feat["news_sentiment"] = float(sentiment_score)
    if health_score is not None:
        feat["bank_health_score"] = float(health_score)

    fwd_ret = np.log(close.shift(-target_horizon) / close)
    feat["target_ret"] = fwd_ret
    feat["target_dir"] = (fwd_ret > 0).astype(int)
    return feat.dropna()


def run_ml_benchmark(
    df: pd.DataFrame,
    target_horizon: int = 1,
    n_splits: int = 5,
    sentiment_score: Optional[float] = None,
    health_score: Optional[float] = None,
    seed: int = 42,
) -> Dict[str, Any]:
    """
    Chronological TimeSeriesSplit CV (NEVER random shuffle) comparing:
    Logistic Regression, Decision Tree, Random Forest, Gradient Boosting + Naive & Buy-and-Hold.
    """
    data = build_ml_features(df, target_horizon=target_horizon, sentiment_score=sentiment_score, health_score=health_score)
    if len(data) < 60:
        raise ValueError(f"Insufficient observations ({len(data)}) for ML TimeSeriesSplit; need at least 60.")

    feature_cols = [c for c in data.columns if c not in ("target_ret", "target_dir")]
    X = data[feature_cols].values
    y_cls = data["target_dir"].values
    y_reg = data["target_ret"].values

    eff_splits = max(3, min(n_splits, len(data) // 25))
    tscv = TimeSeriesSplit(n_splits=eff_splits)

    clf_defs = {
        "Logistic Regression": lambda: LogisticRegression(C=0.5, max_iter=500, random_state=seed),
        "Decision Tree": lambda: DecisionTreeClassifier(max_depth=4, min_samples_leaf=8, random_state=seed),
        "Random Forest": lambda: RandomForestClassifier(n_estimators=120, max_depth=5, min_samples_leaf=5, random_state=seed),
        "Gradient Boosting": lambda: GradientBoostingClassifier(n_estimators=80, max_depth=3, learning_rate=0.05, random_state=seed),
    }
    reg_defs = {
        "Ridge Regression": lambda: Ridge(alpha=10.0),
        "Decision Tree": lambda: DecisionTreeRegressor(max_depth=4, min_samples_leaf=8, random_state=seed),
        "Random Forest": lambda: RandomForestRegressor(n_estimators=100, max_depth=5, random_state=seed),
        "Gradient Boosting": lambda: GradientBoostingRegressor(n_estimators=80, max_depth=3, learning_rate=0.05, random_state=seed),
    }

    leaderboard = []
    latest_probs: Dict[str, float] = {}
    best_cm = None
    best_name = None
    best_f1 = -1.0
    feat_importances: Dict[str, float] = {}

    for name, factory in clf_defs.items():
        y_true_all, y_pred_all, y_prob_all = [], [], []
        last_model = None
        last_scaler = None
        for tr, te in tscv.split(X):
            if len(np.unique(y_cls[tr])) < 2:
                continue
            scaler = StandardScaler()
            X_tr = scaler.fit_transform(X[tr])
            X_te = scaler.transform(X[te])
            mdl = factory()
            mdl.fit(X_tr, y_cls[tr])
            preds = mdl.predict(X_te)
            probs = mdl.predict_proba(X_te)[:, 1] if hasattr(mdl, "predict_proba") else preds.astype(float)
            y_true_all.extend(y_cls[te].tolist())
            y_pred_all.extend(preds.tolist())
            y_prob_all.extend(probs.tolist())
            last_model, last_scaler = mdl, scaler

        if not y_true_all:
            continue
        acc = float(accuracy_score(y_true_all, y_pred_all))
        prec = float(precision_score(y_true_all, y_pred_all, zero_division=0))
        rec = float(recall_score(y_true_all, y_pred_all, zero_division=0))
        f1 = float(f1_score(y_true_all, y_pred_all, zero_division=0))
        try:
            auc = float(roc_auc_score(y_true_all, y_prob_all))
        except Exception:
            auc = 0.5

        leaderboard.append({
            "model": name,
            "accuracy_pct": round(acc * 100, 2),
            "precision_pct": round(prec * 100, 2),
            "recall_pct": round(rec * 100, 2),
            "f1_pct": round(f1 * 100, 2),
            "roc_auc": round(auc, 3),
            "n_oos": len(y_true_all),
        })

        if f1 > best_f1:
            best_f1 = f1
            best_name = name
            best_cm = confusion_matrix(y_true_all, y_pred_all, labels=[0, 1]).tolist()
            if last_model is not None and hasattr(last_model, "feature_importances_"):
                feat_importances = {
                    feature_cols[i]: round(float(v), 4)
                    for i, v in enumerate(last_model.feature_importances_)
                }
            elif last_model is not None and hasattr(last_model, "coef_"):
                vals = np.abs(last_model.coef_[0])
                vals = vals / max(vals.sum(), 1e-12)
                feat_importances = {
                    feature_cols[i]: round(float(v), 4)
                    for i, v in enumerate(vals)
                }

        if last_model is not None and last_scaler is not None:
            latest_probs[name] = round(float(last_model.predict_proba(last_scaler.transform(X[-1:]))[0, 1]), 4)

    # Naive baseline (majority class / always-up buy-and-hold direction)
    maj_class = int(np.mean(y_cls) >= 0.5)
    naive_pred = np.full_like(y_cls[int(len(y_cls) / (eff_splits + 1)):], maj_class)
    naive_true = y_cls[int(len(y_cls) / (eff_splits + 1)):]
    naive_acc = float(accuracy_score(naive_true, naive_pred)) * 100
    bh_ret_pct = float((np.exp(np.sum(y_reg)) - 1.0) * 100)

    leaderboard.append({
        "model": f"Naive Baseline (Always {'UP' if maj_class == 1 else 'DOWN'})",
        "accuracy_pct": round(naive_acc, 2),
        "precision_pct": round(naive_acc if maj_class == 1 else 0.0, 2),
        "recall_pct": 100.0 if maj_class == 1 else 0.0,
        "f1_pct": round(float(f1_score(naive_true, naive_pred, zero_division=0)) * 100, 2),
        "roc_auc": 0.5,
        "n_oos": len(naive_true),
    })
    leaderboard.sort(key=lambda r: (r["roc_auc"], r["accuracy_pct"]), reverse=True)

    # Regression benchmarks
    reg_board = []
    for name, factory in reg_defs.items():
        yt_all, yp_all = [], []
        for tr, te in tscv.split(X):
            sc = StandardScaler()
            m = factory()
            m.fit(sc.fit_transform(X[tr]), y_reg[tr])
            yp_all.extend(m.predict(sc.transform(X[te])).tolist())
            yt_all.extend(y_reg[te].tolist())
        rmse = float(np.sqrt(mean_squared_error(yt_all, yp_all))) * 100
        mae = float(mean_absolute_error(yt_all, yp_all)) * 100
        r2 = float(r2_score(yt_all, yp_all))
        reg_board.append({
            "model": name,
            "rmse_pct": round(rmse, 3),
            "mae_pct": round(mae, 3),
            "r2": round(r2, 4),
        })

    # Prefer Random Forest importance if available for cleaner visual
    sorted_fi = sorted(feat_importances.items(), key=lambda x: -x[1])
    avg_prob_up = float(np.mean(list(latest_probs.values()))) if latest_probs else 0.5

    return {
        "n_obs": int(len(data)),
        "cv_scheme": f"TimeSeriesSplit ({eff_splits} folds, chronological, zero shuffle)",
        "target_horizon_days": target_horizon,
        "features_used": feature_cols,
        "leaderboard": leaderboard,
        "regression_board": reg_board,
        "best_model": best_name,
        "confusion_matrix": best_cm,
        "feature_importance": [{"feature": k, "importance": v} for k, v in sorted_fi],
        "latest_prob_up_by_model": latest_probs,
        "ensemble_prob_up": round(avg_prob_up, 4),
        "buy_and_hold_return_pct": round(bh_ret_pct, 2),
        "seed": seed,
    }


def run_var_vecm_analysis(prices_df: pd.DataFrame, max_lags: int = 5, irf_steps: int = 10) -> Dict[str, Any]:
    """Run VAR (with Granger causality & IRFs) + Johansen cointegration / VECM."""
    clean = prices_df.dropna().astype(float)
    if clean.shape[1] < 2:
        raise ValueError("VAR/VECM requires at least 2 bank series.")
    if len(clean) < 50:
        raise ValueError(f"Insufficient observations ({len(clean)}) for VAR/VECM; need at least 50.")

    log_px = np.log(clean.replace(0, np.nan)).dropna()
    rets = log_px.diff().dropna() * 100.0  # percent log returns

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        var_mod = VAR(rets)
        eff_max = min(max_lags, max(1, len(rets) // 25))
        lag_order = var_mod.select_order(maxlags=eff_max)
        p_opt = int(lag_order.aic or 1)
        p_opt = max(1, min(p_opt, eff_max))
        var_fit = var_mod.fit(p_opt)

        # Granger causality matrix
        cols = list(rets.columns)
        granger_rows = []
        for caused in cols:
            for causing in cols:
                if caused == causing:
                    continue
                try:
                    test = var_fit.test_causality(caused, [causing], kind="f")
                    granger_rows.append({
                        "causing": causing,
                        "caused": caused,
                        "f_stat": round(float(test.test_statistic), 3),
                        "p_value": round(float(test.pvalue), 5),
                        "significant_5pct": bool(test.pvalue < 0.05),
                    })
                except Exception:
                    continue

        # Impulse responses for shock in first variable across all others
        irf = var_fit.irf(irf_steps)
        irf_data = {}
        for i, target in enumerate(cols):
            irf_data[target] = [round(float(irf.irfs[step, i, 0]), 4) for step in range(irf_steps + 1)]

        # Johansen cointegration & VECM
        johansen_rows = []
        vecm_alpha = {}
        coint_rank = 0
        try:
            jres = coint_johansen(log_px.values, det_order=0, k_ar_diff=min(p_opt, 3))
            for r in range(len(cols)):
                trace_stat = float(jres.lr1[r])
                crit_5 = float(jres.cvt[r, 1])
                sig = trace_stat > crit_5
                if sig:
                    coint_rank += 1
                johansen_rows.append({
                    "hypothesis": f"r <= {r}",
                    "trace_stat": round(trace_stat, 3),
                    "critical_5pct": round(crit_5, 3),
                    "reject_null": sig,
                })
            if coint_rank > 0:
                use_r = min(coint_rank, len(cols) - 1)
                vecm_fit = VECM(log_px, k_ar_diff=min(p_opt, 2), coint_rank=use_r, deterministic="ci").fit()
                for i, c in enumerate(cols):
                    vecm_alpha[c] = [round(float(x), 4) for x in vecm_fit.alpha[i]]
        except Exception:
            pass

    return {
        "symbols": cols,
        "n_obs": int(len(rets)),
        "var_lag": p_opt,
        "var_aic": round(float(var_fit.aic), 3),
        "granger_causality": granger_rows,
        "irf_shock_source": cols[0],
        "irf_steps": list(range(irf_steps + 1)),
        "irf_responses": irf_data,
        "johansen_test": johansen_rows,
        "cointegration_rank_5pct": coint_rank,
        "vecm_error_correction_alpha": vecm_alpha,
    }


def run_garch_forecast(close_series: pd.Series, horizon: int = 10) -> Dict[str, Any]:
    """Fit GARCH(1,1) on daily percentage log returns and forecast annualized volatility."""
    rets = np.log(close_series.replace(0, np.nan) / close_series.shift(1)).dropna() * 100.0
    if len(rets) < 60:
        raise ValueError(f"Insufficient observations ({len(rets)}) for GARCH(1,1); need at least 60.")

    if arch_model is not None:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            am = arch_model(rets, vol="Garch", p=1, q=1, mean="Constant", dist="Normal")
            res = am.fit(disp="off")
            params = res.params
            omega = float(params.get("omega", 0.01))
            alpha = float(params.get("alpha[1]", 0.08))
            beta = float(params.get("beta[1]", 0.88))
            cond_vol_daily = res.conditional_volatility
            cond_vol_ann = (cond_vol_daily * np.sqrt(252)).round(2)
            fc = res.forecast(horizon=horizon)
            fc_var = fc.variance.iloc[-1].values
            fc_vol_ann = [round(float(np.sqrt(max(v, 0.0)) * np.sqrt(252)), 2) for v in fc_var]
            method = "GARCH(1,1) MLE"
    else:
        # Fallback EWMA volatility if arch unavailable
        omega, alpha, beta = 0.0, 0.06, 0.94
        ewma_var = rets.ewm(alpha=0.06, adjust=False).var().bfill()
        cond_vol_ann = (np.sqrt(ewma_var) * np.sqrt(252)).round(2)
        last_v = float(cond_vol_ann.iloc[-1])
        fc_vol_ann = [round(last_v, 2)] * horizon
        method = "EWMA Volatility Fallback"

    persistence = alpha + beta
    last_dt = rets.index[-1]
    fc_dates = [(last_dt + pd.offsets.BDay(i)).strftime("%Y-%m-%d") for i in range(1, horizon + 1)]
    return {
        "method": method,
        "n_obs": int(len(rets)),
        "params": {
            "omega": round(omega, 5),
            "alpha": round(alpha, 4),
            "beta": round(beta, 4),
            "persistence": round(persistence, 4),
        },
        "current_vol_ann_pct": round(float(cond_vol_ann.iloc[-1]), 2),
        "long_run_vol_ann_pct": round(
            float(np.sqrt(max(omega / max(1.0 - persistence, 1e-4), 0.0)) * np.sqrt(252)), 2
        ) if persistence < 0.999 and omega > 0 else round(float(cond_vol_ann.mean()), 2),
        "history": {
            "dates": [d.strftime("%Y-%m-%d") for d in cond_vol_ann.index[-252:]],
            "vol_ann_pct": cond_vol_ann.iloc[-252:].tolist(),
        },
        "forecast": {
            "dates": fc_dates,
            "vol_ann_pct": fc_vol_ann,
        },
    }
