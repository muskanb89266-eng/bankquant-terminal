# BankQuant Terminal — Global Banking Quantitative Platform

A production-quality, Bloomberg/Refinitiv-style web application for quantitative analysis of listed bank stocks from **any country and exchange** (India, US, UK, Eurozone, Switzerland, Japan, Hong Kong, China, Singapore, Australia, Canada, Brazil, South Africa, Middle East).

> **Disclaimer:** *For educational/research purposes only. Not investment advice. Data may be delayed or inaccurate.*

## Key Capabilities

- **Global / Multi-Region Engine**: Config-driven YAML region registry (`backend/app/config/regions.yaml`) covering 14 regions, exchange hours/timezones, holiday calendars, regional bank indices, risk-free rates, macro variables, and crisis windows. Automatically normalizes sub-unit quotes (`GBp`→`GBP`, `ZAc`→`ZAR`), aligns multi-exchange calendars (`inner` or `ffill`), and decomposes portfolio FX risk.
- **Persistent SQLite Cache**: Every downloaded OHLCV, FX, fundamental, quote, and news payload is cached locally with configurable TTL and explicit `cached at <timestamp>` display.
- **Pluggable Data Providers**: Zero-key `yfinance` primary adapter + ready adapters for Alpha Vantage, Twelve Data, Finnhub, Polygon (US), Angel One, and Zerodha Kite (India). Configure API keys in `.env` or the **Settings & Demo** tab.
- **9 Integrated Modules**:
  1. **Live Market** — WebSocket streaming (~250 ms UI throttle), honest `LIVE`/`DELAYED`/`MARKET CLOSED` badges, latency ms, candlestick + volume + SMA/EMA/Bollinger/RSI/MACD, multi-region watchlist.
  2. **Portfolio Optimization** — 8 methods (Max Sharpe, Min Variance, HRP, Risk Parity, Black-Litterman, CVaR, MVO, Equal Weight), efficient frontier + CML, Monte Carlo fan chart, FX risk breakdown, country/currency exposure.
  3. **ARDL Engine** — Auto-lag selection (AIC/BIC), ADF/KPSS stationarity checks, Pesaran bounds test, ECM, residual diagnostics (Breusch-Godfrey, Breusch-Pagan, Jarque-Bera, CUSUM), forecast with 95% CI, plain-English interpretation.
  4. **Algo Trading & Backtesting** — 8 strategies (SMA/EMA crossover, RSI mean-reversion, MACD, Bollinger breakout, Momentum, Pairs Trading, Walk-Forward ML Signal), strict `t → t+1` execution (**zero look-ahead bias**, verified by unit tests), regional fees/slippage, SL/TP, monthly heatmap, parameter optimization with IS/OOS overfitting alert.
  5. **ML & Econ Lab** — Logistic Regression, Decision Tree, Random Forest, Gradient Boosting (strictly `TimeSeriesSplit` CV), naive baseline, VAR (Granger causality & IRFs), VECM (Johansen test), GARCH(1,1) volatility forecast, SHAP explainability.
  6. **Regime & Stress** — 3-state HMM Bull/Sideways/Bear detector, historical crisis replays (2008 GFC, 2011 Euro, 2013 Taper, 2018 IL&FS India, 2020 COVID, 2023 SVB/CS, 2024 Yen unwind), custom rate/NPA/FX/market shocks, region-aware Fundamentals & Bank Health Score (CSV upload / manual entry), RSS+VADER News Sentiment, Model Confidence Meter with disagreement warning.
  7. **Multi-Scenario & Reports** — Async N-bank × multi-horizon runner with progress bar, side-by-side comparison matrix, downloadable **PDF Report**, **Excel workbook (.xlsx)**, and **One-Page Methodology Cheat Sheet PDF**.
  8. **Paper Trading & Alerts** — Virtual capital execution against live/cached quotes, P&L equity curve, automated alerts.
  9. **Settings & Demo** — Dark/light theme, color-blind-safe palette, Asian Red-Up/Green-Down convention, API key manager, cache stats/clear, JSON session save/load, offline Demo Mode snapshot.

## Quick Start

### Option A — Windows One-Command Launcher
```powershell
.\start.ps1
```
Opens FastAPI on `http://127.0.0.1:8000` and Vite React UI on `http://localhost:5173`.

### Option B — Manual Dev Mode
```powershell
# Backend
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# Frontend (new terminal)
cd frontend
npm run dev
```

### Option C — Docker Compose
```bash
cp .env.example .env
docker-compose up --build
```

### Option D — Streamlit App (Local & Streamlit Community Cloud)
```powershell
.\backend\.venv\Scripts\python.exe -m streamlit run streamlit_app.py
```
To deploy on **Streamlit Community Cloud**:
1. Push this repository to GitHub.
2. Go to https://share.streamlit.io → **New app**.
3. Select this repository, branch `main`, and main file path **`streamlit_app.py`**.
4. Click **Deploy** (dependencies load from root `requirements.txt` and theme from `.streamlit/config.toml`).

## Running Unit Tests
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```
Includes explicit mathematical proofs for:
- Portfolio weight constraints across all 8 optimizers
- **Strict NO look-ahead bias** in the backtesting engine (future perturbation invariance)
- ARDL cointegration bounds test & diagnostics
- FX conversion, `GBp→GBP` normalization & calendar alignment
- Region registry, global ticker resolution & SQLite TTL caching

## Documentation
- [Methodology](docs/METHODOLOGY.md)
- [One-Page Viva/Exam Cheat Sheet](docs/CHEAT_SHEET.md)
