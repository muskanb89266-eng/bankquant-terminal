"""Explainable AI: SHAP feature attributions explaining why the model predicts UP or DOWN today."""
from __future__ import annotations

import warnings
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from app.models.ml_models import build_ml_features

try:
    import shap
except Exception:
    shap = None


def explain_latest_prediction(
    df: pd.DataFrame,
    target_horizon: int = 1,
    sentiment_score: Optional[float] = None,
    health_score: Optional[float] = None,
    seed: int = 42,
) -> Dict[str, Any]:
    """Compute SHAP values for the latest observation predicting next-period direction."""
    data = build_ml_features(df, target_horizon=target_horizon, sentiment_score=sentiment_score, health_score=health_score)
    if len(data) < 60:
        raise ValueError(f"Insufficient observations ({len(data)}) for SHAP analysis; need at least 60.")

    feature_cols = [c for c in data.columns if c not in ("target_ret", "target_dir")]
    X_df = data[feature_cols]
    y = data["target_dir"].values

    clf = RandomForestClassifier(n_estimators=120, max_depth=5, min_samples_leaf=5, random_state=seed)
    clf.fit(X_df.iloc[:-1].values, y[:-1])

    x_latest = X_df.iloc[-1:]
    prob_up = float(clf.predict_proba(x_latest.values)[0, 1])
    base_value = float(np.mean(y[:-1]))
    method = "SHAP TreeExplainer"

    shap_vals = None
    if shap is not None:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                explainer = shap.TreeExplainer(clf)
                sv = explainer.shap_values(x_latest.values)
                if isinstance(sv, list):
                    shap_vals = np.asarray(sv[1])[0]
                elif isinstance(sv, np.ndarray) and sv.ndim == 3:
                    shap_vals = sv[0, :, 1]
                else:
                    shap_vals = np.asarray(sv)[0]
                ev = explainer.expected_value
                if isinstance(ev, (list, np.ndarray)) and len(ev) > 1:
                    base_value = float(ev[1])
            except Exception:
                shap_vals = None

    if shap_vals is None:
        # Perturbation fallback if SHAP TreeExplainer encounters version variance
        method = "Mean-Baseline Perturbation Fallback"
        means = X_df.iloc[:-1].mean().values
        contribs = []
        for i in range(len(feature_cols)):
            x_pert = x_latest.values.copy()
            x_pert[0, i] = means[i]
            p_pert = float(clf.predict_proba(x_pert)[0, 1])
            contribs.append(prob_up - p_pert)
        shap_vals = np.array(contribs)

    items = []
    for i, feat in enumerate(feature_cols):
        val = float(x_latest.iloc[0, i])
        sv_i = float(shap_vals[i])
        items.append({
            "feature": feat,
            "value": round(val, 4),
            "shap_value": round(sv_i, 5),
            "direction": "Bullish" if sv_i >= 0 else "Bearish",
        })
    items.sort(key=lambda r: abs(r["shap_value"]), reverse=True)

    top_pos = [r for r in items if r["shap_value"] > 0][:3]
    top_neg = [r for r in items if r["shap_value"] < 0][:3]
    direction_lbl = "UP" if prob_up >= 0.5 else "DOWN"
    pos_txt = ", ".join([f"{r['feature']} ({r['shap_value']:+.3f})" for r in top_pos]) or "none"
    neg_txt = ", ".join([r['feature'] + f" ({r['shap_value']:+.3f})" for r in top_neg]) or "none"
    summary = (
        f"Model predicts {direction_lbl} (P(UP) = {prob_up*100:.1f}%, baseline {base_value*100:.1f}%). "
        f"Top bullish drivers: {pos_txt}. Top bearish drivers: {neg_txt}."
    )

    return {
        "method": method,
        "prediction": direction_lbl,
        "prob_up_pct": round(prob_up * 100, 2),
        "base_value_pct": round(base_value * 100, 2),
        "as_of_date": X_df.index[-1].strftime("%Y-%m-%d"),
        "contributions": items,
        "summary": summary,
    }
