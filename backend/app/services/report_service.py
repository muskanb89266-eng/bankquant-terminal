"""PDF (ReportLab) & Excel (OpenPyXL) report generator + One-Page Methodology Cheat Sheet."""
from __future__ import annotations

import io
from datetime import datetime, timezone
from typing import Any, Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import openpyxl
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image as RLImage,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

NAVY = colors.HexColor("#0B1220")
BLUE = colors.HexColor("#3B82F6")
SLATE = colors.HexColor("#475569")
LIGHT_BG = colors.HexColor("#F1F5F9")
GAIN = colors.HexColor("#059669")
LOSS = colors.HexColor("#DC2626")


def _make_weights_chart(scenario_result: Dict[str, Any]) -> io.BytesIO:
    """Render side-by-side optimal weights chart across horizons."""
    horizons = list(scenario_result.get("horizons_data", {}).keys())
    symbols = scenario_result.get("symbols", [])
    fig, ax = plt.subplots(figsize=(7.2, 3.0), dpi=140)
    if horizons and symbols:
        import numpy as np
        x = np.arange(len(symbols))
        width = 0.72 / max(len(horizons), 1)
        palette = ["#3B82F6", "#8B5CF6", "#00C48C", "#FFB020", "#FF4D5E"]
        for i, h in enumerate(horizons):
            w_map = (scenario_result["horizons_data"][h].get("portfolio") or {}).get("weights") or {}
            vals = [float(w_map.get(s, 0.0)) * 100 for s in symbols]
            ax.bar(x + (i - (len(horizons) - 1) / 2) * width, vals, width, label=h, color=palette[i % len(palette)])
        ax.set_xticks(x)
        ax.set_xticklabels(symbols, fontsize=8)
        ax.set_ylabel("Optimal Weight (%)", fontsize=8)
        ax.set_title("Optimal Max-Sharpe Weights Across Horizons", fontsize=10, fontweight="bold")
        ax.grid(axis="y", alpha=0.3)
        ax.legend(fontsize=8)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)
    return buf


def build_scenario_pdf(result: Dict[str, Any]) -> bytes:
    """Generate a professional multi-page PDF report for a Multi-Scenario run."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=1.7 * cm, rightMargin=1.7 * cm, topMargin=1.6 * cm, bottomMargin=1.6 * cm)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle("TitleBQ", parent=styles["Title"], textColor=NAVY, fontSize=24, leading=28, spaceAfter=12)
    h1_style = ParagraphStyle("H1BQ", parent=styles["Heading1"], textColor=NAVY, fontSize=14, spaceBefore=12, spaceAfter=6)
    h2_style = ParagraphStyle("H2BQ", parent=styles["Heading2"], textColor=BLUE, fontSize=11, spaceBefore=8, spaceAfter=4)
    body_style = ParagraphStyle("BodyBQ", parent=styles["BodyText"], fontSize=9.2, leading=13, textColor=colors.HexColor("#1E293B"))
    small_style = ParagraphStyle("SmallBQ", parent=styles["BodyText"], fontSize=7.8, leading=10.5, textColor=SLATE)

    story: List[Any] = []
    symbols = result.get("symbols", [])
    horizons = result.get("horizons", [])
    gen_ts = result.get("generated_at", datetime.now(timezone.utc).isoformat())

    # COVER PAGE
    story.append(Spacer(1, 3.2 * cm))
    story.append(Paragraph("BANKQUANT TERMINAL", ParagraphStyle("Eyebrow", parent=styles["Normal"], fontSize=10, textColor=BLUE, spaceAfter=8)))
    story.append(Paragraph("Multi-Scenario Quantitative Banking Analysis Report", title_style))
    story.append(Paragraph(f"Universe: {', '.join(symbols)}", h2_style))
    story.append(Paragraph(f"Horizons: {', '.join(horizons)} · Base Currency: {result.get('base_currency', 'USD')}", body_style))
    story.append(Spacer(1, 1.2 * cm))

    meta_rows = [
        ["Parameter", "Value"],
        ["Generated (UTC)", gen_ts],
        ["Assets Analyzed", ", ".join(symbols)],
        ["Horizons Compared", ", ".join(horizons)],
        ["Base Currency", result.get("base_currency", "USD")],
        ["Return Basis", "FX-Adjusted Log Returns" if result.get("use_fx_adjusted", True) else "Local Currency Log Returns"],
        ["Calendar Alignment", result.get("align_method", "inner").upper()],
        ["Random Seed", str(result.get("seed", 42))],
    ]
    t = Table(meta_rows, colWidths=[5.5 * cm, 11.5 * cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t)
    story.append(Spacer(1, 4 * cm))
    story.append(Paragraph(
        "<b>DISCLAIMER:</b> For educational/research purposes only. Not investment advice. Data may be delayed or inaccurate.",
        small_style,
    ))
    story.append(PageBreak())

    # EXECUTIVE SUMMARY
    story.append(Paragraph("1. Executive Summary", h1_style))
    story.append(Paragraph(result.get("executive_summary", "Multi-horizon quantitative comparison completed."), body_style))
    story.append(Spacer(1, 0.3 * cm))

    # Weights comparison chart
    chart_buf = _make_weights_chart(result)
    story.append(RLImage(chart_buf, width=16.5 * cm, height=6.9 * cm))
    story.append(Spacer(1, 0.4 * cm))

    # Data & Methodology
    story.append(Paragraph("2. Methodology & Rigor Standards", h1_style))
    meth_text = (
        "All return analyses use split/dividend-adjusted daily log returns converted to the selected base currency via live/cached FX pairs. "
        "Sub-unit quotes (e.g., LSE pence GBp, JSE cents ZAc) are automatically normalized prior to FX conversion. "
        "Portfolio Optimization compares 8 frameworks (Equal Weight, Min Variance, Max Sharpe, MVO, Risk Parity, HRP, Black-Litterman, CVaR). "
        "ARDL selects lags by AIC/BIC and evaluates cointegration via Pesaran Bounds F-tests plus Breusch-Godfrey, Breusch-Pagan, Jarque-Bera, and CUSUM diagnostics. "
        "Backtests strictly compute signals at close(t) and execute at t+1 (zero look-ahead bias) including regional transaction costs and slippage. "
        "ML models use strictly chronological TimeSeriesSplit validation against naive majority-class baselines."
    )
    story.append(Paragraph(meth_text, body_style))

    # Results per horizon
    story.append(Paragraph("3. Comparison Summary Across Horizons", h1_style))
    comp_rows = [["Horizon", "Obs", "Exp. Ret %", "Vol %", "Sharpe", "Max DD %", "ARDL F-Stat", "BT Return %", "ML Best AUC"]]
    for h in horizons:
        hd = result.get("horizons_data", {}).get(h, {})
        pm = (hd.get("portfolio") or {}).get("metrics") or {}
        ab = (hd.get("ardl") or {}).get("bounds_test") or {}
        bm = (hd.get("backtest") or {}).get("metrics") or {}
        ml_lb = (hd.get("ml") or {}).get("leaderboard") or []
        best_auc = ml_lb[0].get("roc_auc", "N/A") if ml_lb else "N/A"
        comp_rows.append([
            h,
            str((hd.get("portfolio") or {}).get("n_obs", "N/A")),
            str(pm.get("expected_return_pct", "N/A")),
            str(pm.get("volatility_pct", "N/A")),
            str(pm.get("sharpe", "N/A")),
            str(pm.get("max_drawdown_pct", "N/A")),
            str(ab.get("f_stat", "N/A")),
            str(bm.get("total_return_pct", "N/A")),
            str(best_auc),
        ])
    ct = Table(comp_rows, colWidths=[1.6 * cm, 1.3 * cm, 2.0 * cm, 1.6 * cm, 1.6 * cm, 1.8 * cm, 2.0 * cm, 2.1 * cm, 2.0 * cm])
    ct.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.8),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(ct)
    story.append(Spacer(1, 0.3 * cm))

    # Weights table per horizon
    story.append(Paragraph("4. Optimal Weights Per Horizon (Max Sharpe %)", h1_style))
    w_header = ["Bank Ticker"] + [f"{h} (%)" for h in horizons]
    w_rows = [w_header]
    for s in symbols:
        row = [s]
        for h in horizons:
            wm = ((result.get("horizons_data", {}).get(h, {}).get("portfolio") or {}).get("weights") or {})
            val = wm.get(s)
            row.append(f"{float(val) * 100:.1f}" if val is not None else "N/A")
        w_rows.append(row)
    wt = Table(w_rows, colWidths=[4.5 * cm] + [3.0 * cm] * max(len(horizons), 1))
    wt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.2),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(wt)
    story.append(Spacer(1, 0.4 * cm))

    # Horizon narratives
    story.append(Paragraph("5. Detailed Notes Per Horizon", h1_style))
    for h in horizons:
        hd = result.get("horizons_data", {}).get(h, {})
        story.append(Paragraph(f"Horizon: {h}", h2_style))
        ardl_interp = (hd.get("ardl") or {}).get("interpretation") or "ARDL skipped or insufficient history."
        story.append(Paragraph(f"<b>ARDL:</b> {ardl_interp}", body_style))
        wf = (hd.get("backtest") or {}).get("walk_forward") or {}
        if wf:
            oos = wf.get("out_of_sample") or {}
            story.append(Paragraph(
                f"<b>Backtest ({(hd.get('backtest') or {}).get('strategy', 'N/A')}):</b> "
                f"Full Sharpe={((hd.get('backtest') or {}).get('metrics') or {}).get('sharpe', 'N/A')}, "
                f"OOS Sharpe={oos.get('sharpe', 'N/A')}, OOS Return={oos.get('total_return_pct', 'N/A')}%.",
                body_style,
            ))

    story.append(Spacer(1, 0.5 * cm))
    story.append(Paragraph("6. Risk Disclosures, Limitations & Conclusion", h1_style))
    story.append(Paragraph(
        "Historical correlations, betas, and optimal weights are non-stationary and can shift sharply during banking crises. "
        "Short horizons (1M–1Y) carry high estimation noise in mean return inputs. "
        "Public market feeds may carry delays or missing fundamental disclosures (displayed as N/A). "
        "All outputs are reproducible using the random seed, date range, and parameter table recorded on the cover page.",
        body_style,
    ))

    doc.build(story)
    return buf.getvalue()


def build_scenario_excel(result: Dict[str, Any]) -> bytes:
    """Generate multi-sheet Excel workbook containing raw comparison tables."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Summary"
    hdr_fill = PatternFill("solid", fgColor="0B1220")
    hdr_font = Font(color="FFFFFF", bold=True)

    headers = ["Horizon", "Obs", "Exp Return %", "Vol %", "Sharpe", "Sortino", "Max DD %", "ARDL F-Stat", "ARDL ECT", "BT Total Ret %", "BT Sharpe", "ML Best Model", "ML Best AUC"]
    ws.append(headers)
    for col in range(1, len(headers) + 1):
        c = ws.cell(row=1, column=col)
        c.fill = hdr_fill
        c.font = hdr_font

    for h in result.get("horizons", []):
        hd = result.get("horizons_data", {}).get(h, {})
        pf = hd.get("portfolio") or {}
        pm = pf.get("metrics") or {}
        ab = (hd.get("ardl") or {}).get("bounds_test") or {}
        bm = (hd.get("backtest") or {}).get("metrics") or {}
        ml_lb = (hd.get("ml") or {}).get("leaderboard") or []
        ws.append([
            h, pf.get("n_obs"), pm.get("expected_return_pct"), pm.get("volatility_pct"),
            pm.get("sharpe"), pm.get("sortino"), pm.get("max_drawdown_pct"),
            ab.get("f_stat"), ab.get("ect_coeff"), bm.get("total_return_pct"), bm.get("sharpe"),
            ml_lb[0].get("model") if ml_lb else None, ml_lb[0].get("roc_auc") if ml_lb else None,
        ])

    # Weights sheet
    ws_w = wb.create_sheet("Weights")
    horizons = result.get("horizons", [])
    ws_w.append(["Symbol"] + horizons)
    for s in result.get("symbols", []):
        row = [s]
        for h in horizons:
            wm = ((result.get("horizons_data", {}).get(h, {}).get("portfolio") or {}).get("weights") or {})
            val = wm.get(s)
            row.append(round(float(val) * 100, 2) if val is not None else None)
        ws_w.append(row)

    # ARDL Long-run coefficients sheet
    ws_a = wb.create_sheet("ARDL_LongRun")
    ws_a.append(["Horizon", "Variable", "Long-Run Coeff", "Std Error", "t-stat", "p-value", "Significant 5%"])
    for h in horizons:
        lrs = (result.get("horizons_data", {}).get(h, {}).get("ardl") or {}).get("long_run_coefficients") or []
        for r in lrs:
            ws_a.append([h, r.get("variable"), r.get("coefficient"), r.get("std_error"), r.get("t_stat"), r.get("p_value"), r.get("significant_5pct")])

    # ML Leaderboard sheet
    ws_m = wb.create_sheet("ML_Leaderboard")
    ws_m.append(["Horizon", "Model", "Accuracy %", "Precision %", "Recall %", "F1 %", "ROC-AUC", "OOS N"])
    for h in horizons:
        lb = (result.get("horizons_data", {}).get(h, {}).get("ml") or {}).get("leaderboard") or []
        for r in lb:
            ws_m.append([h, r.get("model"), r.get("accuracy_pct"), r.get("precision_pct"), r.get("recall_pct"), r.get("f1_pct"), r.get("roc_auc"), r.get("n_oos")])

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def build_cheat_sheet_pdf() -> bytes:
    """One-page beginner-friendly Methodology Cheat Sheet PDF with viva/exam Q&A."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=1.2 * cm, rightMargin=1.2 * cm, topMargin=1.0 * cm, bottomMargin=1.0 * cm)
    styles = getSampleStyleSheet()
    title_s = ParagraphStyle("CST", parent=styles["Title"], textColor=NAVY, fontSize=14, spaceAfter=4)
    sub_s = ParagraphStyle("CSS", parent=styles["Normal"], textColor=SLATE, fontSize=7.5, spaceAfter=6)
    cell_s = ParagraphStyle("CSC", parent=styles["Normal"], fontSize=6.8, leading=8.6)
    hdr_s = ParagraphStyle("CSH", parent=styles["Normal"], fontSize=7.0, leading=8.5, textColor=colors.white)

    story: List[Any] = [
        Paragraph("BankQuant Terminal — One-Page Methodology Cheat Sheet", title_s),
        Paragraph("Plain-English summary of every quantitative model, assumptions, limitations, and top viva/exam Q&A. Educational use only.", sub_s),
    ]

    rows = [
        [Paragraph(f"<b>{h}</b>", hdr_s) for h in ["Model / Method", "What It Does (Simple)", "Why Chosen", "Key Assumption / Limitation"]],
        ["Markowitz MVO / Max Sharpe", "Finds weights maximizing return per unit of risk using mean & covariance.", "Textbook benchmark for diversification.", "Very sensitive to noisy historical mean returns."],
        ["HRP (Hierarchical Risk Parity)", "Clusters correlated banks into a tree and allocates inverse-variance across branches.", "Avoids unstable matrix inversion; great out-of-sample.", "Ignores expected returns (risk-based only)."],
        ["CVaR & Risk Parity", "CVaR minimizes average loss in the worst 5% tail; Risk Parity equalizes risk share.", "Captures banking tail crashes better than variance alone.", "Needs enough tail days to estimate reliably."],
        ["ARDL & Pesaran Bounds Test", "Regresses a bank on its lags + macro factors (rates, FX, index, oil) to split short vs long run.", "Works with mixed I(0) and I(1) series (unlike pure OLS/VAR).", "Cannot include I(2) variables; watch CUSUM/BG diagnostics."],
        ["VAR / VECM (Johansen)", "VAR tests Granger causality & shock impulse responses across banks; VECM adds cointegration.", "Captures bank-to-bank contagion & equilibrium.", "Sensitive to lag choice & structural breaks."],
        ["GARCH(1,1)", "Models time-varying volatility clustering (big shocks follow big shocks).", "Captures bank crisis turbulence better than flat std dev.", "Normal-error variant understates extreme fat tails."],
        ["HMM Regime Detector", "Unsupervised 3-state Markov model labelling Bull, Sideways, Bear regimes.", "Shows which environment strategies actually work in.", "Backward-looking; state switches lag slightly."],
        ["LogReg / RF / GB / SHAP", "Predicts next-day/week direction under TimeSeriesSplit CV; SHAP explains each prediction.", "Balances interpretability (LogReg) with non-linearity (RF/GB).", "Low daily SNR — always compare vs Naive Baseline."],
        ["Backtesting Engine", "Simulates rules with regional fees, slippage, SL/TP, and walk-forward OOS check.", "Strict t → t+1 execution proves zero look-ahead bias.", "No market impact or overnight gap fill modeling."],
    ]
    tbl_data = [[Paragraph(c, cell_s) if isinstance(c, str) else c for c in r] for r in rows]
    tbl = Table(tbl_data, colWidths=[3.3 * cm, 5.2 * cm, 4.6 * cm, 5.3 * cm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(tbl)
    story.append(Spacer(1, 0.35 * cm))
    story.append(Paragraph("<b>Likely Viva / Exam Questions & Short Answers</b>", ParagraphStyle("VH", parent=styles["Normal"], fontSize=9, textColor=BLUE, spaceAfter=4)))

    qa = [
        ("<b>Q1. Why use log returns instead of simple returns?</b>", "Log returns are time-additive (sum over days = period return) and closer to symmetric for statistical tests like ADF, VAR, and GARCH."),
        ("<b>Q2. How do you prove there is NO look-ahead bias in backtesting?</b>", "Signals use only data ≤ t and are shifted by 1 bar (`shift(1)`) to execute at t+1. Our pytest perturbs prices after day t and verifies equity up to day t is identical."),
        ("<b>Q3. Why TimeSeriesSplit instead of random K-Fold CV?</b>", "Random shuffling leaks future market regimes into training data, artificially inflating accuracy. TimeSeriesSplit always trains on the past and tests on the future."),
        ("<b>Q4. What does a negative Error Correction Term (ECT) mean in ARDL?</b>", "It confirms mean-reversion toward long-run equilibrium; e.g., ECT = -0.15 means 15% of any shock deviation corrects each day."),
        ("<b>Q5. Why does BankQuant distinguish local vs FX-adjusted returns?</b>", "Cross-region portfolios carry currency risk. Variance decomposes into Var(local) + Var(FX) + 2·Cov(local, FX)."),
        ("<b>Q6. Why are some bank ratios (GNPA, CET1, NIM) marked N/A?</b>", "Free equity feeds omit regulatory capital ratios. Rather than fabricating numbers, we display N/A and allow CSV upload / manual entry."),
        ("<b>Q7. Why can't public web apps stream true microsecond ticks?</b>", "Public APIs rate-limit to seconds and browsers render around 60 Hz; BankQuant throttles UI updates to ~250 ms and reports honest latency & DELAYED/CLOSED badges."),
    ]
    for q, a in qa:
        story.append(Paragraph(f"{q} {a}", ParagraphStyle("QA", parent=styles["Normal"], fontSize=7.2, leading=9.8, spaceAfter=3)))

    doc.build(story)
    return buf.getvalue()
