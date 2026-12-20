export interface ExplanationEntry {
  title: string;
  whatItDoes: string;
  whyUseIt: string;
  howToRead: string;
  limitations: string;
}

export const EXPLANATIONS: Record<string, ExplanationEntry> = {
  live_market: {
    title: 'Live Market & Technical Indicators',
    whatItDoes: 'Streams near-real-time quotes via WebSocket (with honest DELAYED/MARKET CLOSED badges) alongside candlestick OHLCV charts and classic indicators: SMA/EMA, Bollinger Bands, RSI(14), and MACD.',
    whyUseIt: 'Gives immediate price, liquidity, and momentum context for any listed bank globally in its native currency and locale.',
    howToRead: 'RSI > 70 suggests overbought conditions, < 30 suggests oversold. MACD crossing above its signal line hints at bullish momentum. Bollinger Band squeezes precede volatility expansions.',
    limitations: 'Public free feeds (Yahoo Finance) are delayed 1–15 minutes depending on exchange. True tick-by-tick microsecond feeds require broker API keys configured in Settings.',
  },
  portfolio: {
    title: 'Portfolio Optimization Engine',
    whatItDoes: 'Constructs optimal allocations across your selected banks using 8 quantitative frameworks: Mean-Variance, Min Variance, Max Sharpe, Risk Parity, Hierarchical Risk Parity (HRP), Black-Litterman, CVaR (Expected Shortfall), and Equal Weight.',
    whyUseIt: 'Different objectives balance return, volatility, tail risk, and concentration differently. Comparing them over short (1Y) vs long (5Y) horizons reveals stability.',
    howToRead: 'Sharpe measures excess return per unit of total volatility; Sortino penalizes only downside volatility. VaR/CVaR (95/99%) capture tail-loss risk. FX Breakdown shows how much portfolio variance comes from currency swings vs bank stocks.',
    limitations: 'Sample means and covariances are noisy on short horizons (like 1M–6M). Historical optimal weights do not guarantee future performance.',
  },
  ardl: {
    title: 'ARDL (Autoregressive Distributed Lag) & Bounds Test',
    whatItDoes: 'Models how a bank’s price/return responds to its own past values and macro factors (bank index, policy rates, FX, crude oil, volatility index) in both the short run and long run.',
    whyUseIt: 'Pesaran’s Bounds Test checks for a genuine long-run cointegrating relationship even when variables are a mix of stationary I(0) and integrated I(1).',
    howToRead: 'If the F-statistic exceeds the I(1) upper bound, a long-run relationship exists. The Error Correction Term (ECT) should be negative (between -1 and 0) — it measures how fast deviations revert toward equilibrium each period.',
    limitations: 'Variables must not be I(2). Diagnostics (Breusch-Godfrey autocorrelation, Breusch-Pagan heteroskedasticity, Jarque-Bera normality, CUSUM stability) flag violations.',
  },
  backtest: {
    title: 'Algorithmic Trading & Backtesting Engine',
    whatItDoes: 'Simulates rule-based strategies (SMA/EMA crossover, RSI mean-reversion, MACD, Bollinger breakout, Momentum, Cointegration Pairs Trading, ML Signal) with regional transaction costs, slippage, stop-loss, and take-profit.',
    whyUseIt: 'Tests whether a trading idea would have outperformed Buy-and-Hold after realistic costs.',
    howToRead: 'Strictly NO look-ahead bias: signals computed at close of day t are executed at day t+1. Profit Factor > 1.2 and Calmar > 0.5 generally indicate healthier risk-adjusted profiles. Walk-forward validation guards against overfitting.',
    limitations: 'Backtests cannot fully model liquidity impact, earnings gaps, or regime shifts. Parameter optimization on in-sample data always looks better than out-of-sample results.',
  },
  ml_lab: {
    title: 'Machine Learning, VAR, VECM & GARCH Lab',
    whatItDoes: 'Trains time-series cross-validated models (Logistic Regression, Decision Tree, Random Forest, Gradient Boosting) to forecast next-day/week direction or return, plus econometric models: VAR (Granger causality & IRFs), VECM (Johansen cointegration), and GARCH(1,1) volatility forecasts.',
    whyUseIt: 'Combines technical indicators, momentum, calendar effects, and optional fundamentals/sentiment under strict chronological TimeSeriesSplit validation (never random shuffle).',
    howToRead: 'Compare every ML model against the Naive Baseline (always predicting majority class) and Buy-and-Hold. Small ROC-AUC lifts (0.52–0.58) can be meaningful in noisy daily equity returns.',
    limitations: 'Daily bank stock returns have a very low signal-to-noise ratio. High in-sample accuracy usually signals overfitting.',
  },
  regime_stress: {
    title: 'Regime Detection, SHAP, Fundamentals, Sentiment & Stress Tests',
    whatItDoes: 'Uses a 3-state Hidden Markov Model (Bull/Bear/Sideways) to classify market regimes, SHAP values to explain ML predictions, historical crisis replays + custom rate/NPA/FX shocks, region-aware banking fundamentals (Health Score), RSS+VADER news sentiment, and a combined Signal Confidence Meter.',
    whyUseIt: 'Gives holistic risk context that pure price-return models miss (credit quality, capital buffers, crisis drawdowns, and news flow).',
    howToRead: 'High disagreement in the Confidence Meter warns that technicals, ML, and ARDL conflict. Bank Health Score blends available CET1/CAR, NIM, asset quality (GNPA/NPL), ROE, and valuation — missing fields stay N/A.',
    limitations: 'HMM labels are unsupervised and backward-looking. Stress shocks are linearized factor approximations, not full balance-sheet simulations.',
  },
  scenario_report: {
    title: 'Multi-Scenario Comparison & Report Generator',
    whatItDoes: 'Runs Portfolio Optimization, ARDL, Algorithmic Backtesting, and ML across N banks and multiple horizons simultaneously as an async job, then produces a downloadable PDF report and Excel/CSV workbook.',
    whyUseIt: 'Reveals how optimal weights, strategy edge, and macro sensitivities change between short-term (1Y) and long-term (5Y) regimes.',
    howToRead: 'Check weight turnover across horizons and ARDL coefficient sign stability. Export the PDF for executive briefings or viva/research presentations.',
    limitations: 'Heavy multi-horizon runs may take 15–60 seconds depending on cache warmth and number of banks.',
  },
  paper_alerts: {
    title: 'Paper Trading & Alerts',
    whatItDoes: 'Lets you practice strategies with virtual capital against live/latest bank quotes and set automated price, signal, or regime-change alerts.',
    whyUseIt: 'Tracks live forward performance without risking real money.',
    howToRead: 'Unrealized P&L updates in base currency whenever quotes refresh.',
    limitations: 'Fills assume mid/last quoted price with no market impact.',
  },
};
