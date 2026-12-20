"""Market Regime Detector using a 3-state Gaussian HMM (Bull / Sideways / Bear)."""
from __future__ import annotations

import warnings
from typing import Any, Dict

import numpy as np
import pandas as pd

try:
    from hmmlearn.hmm import GaussianHMM
except Exception:
    GaussianHMM = None


def detect_market_regimes(close_series: pd.Series, n_states: int = 3, seed: int = 42) -> Dict[str, Any]:
    """Classify daily return/volatility regimes into Bull, Sideways, and Bear."""
    rets = np.log(close_series.replace(0, np.nan) / close_series.shift(1)).dropna()
    if len(rets) < 60:
        raise ValueError(f"Insufficient observations ({len(rets)}) for HMM regime detection; need at least 60.")

    vol = rets.rolling(10).std().bfill()
    X_raw = np.column_stack([rets.values, vol.values])
    # Standardize so both features have comparable scale (avoids ill-conditioned covariances)
    X = (X_raw - X_raw.mean(axis=0)) / (X_raw.std(axis=0) + 1e-12)

    def _fit_hmm():
        """Try several seeds with diagonal covariances; return None if all fail."""
        for k in range(6):
            try:
                model = GaussianHMM(
                    n_components=n_states,
                    covariance_type="diag",   # robust: always positive-definite
                    min_covar=1e-3,           # floor on variances
                    n_iter=200,
                    random_state=seed + k,
                )
                model.fit(X)
                if not np.all(np.isfinite(model.transmat_)):
                    continue
                return model
            except Exception:
                continue
        return None

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = _fit_hmm() if GaussianHMM is not None else None
        if model is not None:
            states = model.predict(X)
            probs = model.predict_proba(X)
            transmat = model.transmat_
            method = "GaussianHMM (3-state)"
        else:
            # Deterministic quantile fallback (used if hmmlearn is missing or cannot converge)
            q1, q2 = np.quantile(rets.values, [0.33, 0.67])
            states = np.where(rets.values < q1, 0, np.where(rets.values > q2, 2, 1))
            probs = np.eye(n_states)[states]
            transmat = np.full((n_states, n_states), 1.0 / n_states)
            method = "Return-Quantile Fallback"

    # Sort states by mean return: lowest -> Bear, middle -> Sideways, highest -> Bull
    state_means = {s: float(rets.values[states == s].mean()) if np.any(states == s) else 0.0 for s in range(n_states)}
    ordered = sorted(state_means.keys(), key=lambda s: state_means[s])
    label_names = ["Bear", "Sideways", "Bull"] if n_states == 3 else [f"Regime {i}" for i in range(n_states)]
    state_to_label = {ordered[i]: label_names[i] for i in range(n_states)}

    regime_stats = []
    for raw_s in ordered:
        mask = states == raw_s
        r_s = rets.values[mask]
        lbl = state_to_label[raw_s]
        ann_ret = float(r_s.mean() * 252 * 100) if len(r_s) else 0.0
        ann_vol = float(r_s.std(ddof=1) * np.sqrt(252) * 100) if len(r_s) > 1 else 0.0
        sharpe = (ann_ret / ann_vol) if ann_vol > 1e-6 else 0.0
        regime_stats.append({
            "regime": lbl,
            "days": int(mask.sum()),
            "pct_time": round(float(mask.mean() * 100), 1),
            "ann_return_pct": round(ann_ret, 2),
            "ann_vol_pct": round(ann_vol, 2),
            "sharpe": round(sharpe, 3),
        })

    current_raw = int(states[-1])
    current_label = state_to_label[current_raw]
    current_prob = {state_to_label[s]: round(float(probs[-1, s] * 100), 1) for s in ordered}

    px_aligned = close_series.reindex(rets.index)
    timeline = {
        "dates": [d.strftime("%Y-%m-%d") for d in rets.index],
        "close": px_aligned.round(4).tolist(),
        "regime": [state_to_label[int(s)] for s in states],
    }

    return {
        "method": method,
        "n_obs": int(len(rets)),
        "current_regime": current_label,
        "current_probabilities_pct": current_prob,
        "regime_stats": regime_stats,
        "timeline": timeline,
        "transition_matrix": {
            "labels": [state_to_label[s] for s in ordered],
            "matrix": [[round(float(transmat[i, j]), 3) for j in ordered] for i in ordered],
        },
    }
