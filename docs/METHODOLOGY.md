# BankQuant Terminal — Quantitative Methodology

## 1. Data Normalization & Multi-Region Alignment
- **Adjusted Prices & Log Returns**: All models operate on split/dividend-adjusted daily closing prices and continuously compounded log returns:
  `r_t = ln(P_t / P_{t-1})`
- **Sub-Unit Normalization**: Exchanges quoting in sub-units (`GBp`/`GBX` on LSE, `ZAc` on JSE) are divided by `100` prior to FX conversion.
- **FX Conversion**: For base currency `B` and local currency `L`, `V_B(t) = V_L(t) * S_{L→B}(t)`. Total log return decomposes exactly as:
  `r_total = r_local + r_fx`, so `Var(r_port) = Var(r_local) + Var(r_fx) + 2 Cov(r_local, r_fx)`.
- **Calendar Alignment**: User selects `inner` (strict common trading days) or `ffill` (carry last close across exchange holidays). Every result reports exact observation count `n` and alignment warnings.

## 2. Stationarity Pre-Checks
Before any econometric or time-series modeling, BankQuant executes:
- **ADF (Augmented Dickey-Fuller)**: `H0` = unit root (non-stationary). Reject if `p < 0.05`.
- **KPSS**: `H0` = stationary. Reject if `p < 0.05`.

## 3. Portfolio Optimization (8 Frameworks)
1. **Equal Weight (1/N)**: Unoptimized diversification baseline.
2. **Minimum Variance**: `min w^T Σ w` subject to `Σ w_i = 1` and box/country constraints.
3. **Maximum Sharpe**: `max (w^T μ - r_f) / sqrt(w^T Σ w)`.
4. **Mean-Variance Utility (MVO)**: `max w^T μ - (λ/2) w^T Σ w`.
5. **Risk Parity**: Equalizes marginal risk contributions `RC_i = w_i (Σw)_i / σ_p`.
6. **Hierarchical Risk Parity (HRP)**: Single-linkage clustering on correlation distance `d = sqrt(0.5*(1 - ρ))`, quasi-diagonalization, recursive inverse-variance bisection.
7. **Black-Litterman**: Blends equilibrium implied returns `Π = δ Σ w_mkt + r_f` with optional analyst views `(P, Q)`.
8. **CVaR (95%)**: Minimizes empirical Expected Shortfall (mean tail loss beyond the 95% VaR quantile).

## 4. ARDL & Pesaran Bounds Test
Fits `ARDL(p, q)` selecting `(p, q)` by minimizing AIC or BIC:
- Conditional ECM Wald F-test compares against Pesaran, Shin & Smith (2001) Case III critical bounds `[I(0), I(1)]`.
- Long-run multipliers: `θ_j = (Σ β_{j,l}) / (1 - Σ φ_i)`.
- Error Correction Term (ECT): Negative significant coefficient confirms speed of reversion to long-run equilibrium.
- Residual diagnostics: Breusch-Godfrey (serial correlation), Breusch-Pagan (heteroskedasticity), Jarque-Bera (normality), CUSUM (parameter stability).

## 5. Algorithmic Backtesting (Zero Look-Ahead Bias)
- **Execution rule**: Signal `s_t` uses strictly data `≤ t`, then is shifted by 1 bar (`shift(1)`) to execute at bar `t+1`.
- **Costs**: Deducts `turnover * (tx_cost_bps + slippage_bps) / 10000` on every rebalance.
- **Validation**: Walk-forward 70% in-sample / 30% out-of-sample split; parameter grid optimization explicitly flags `IS Sharpe - OOS Sharpe > 0.7` as overfitting risk.

## 6. ML Lab, Econometrics, Regime & Explainability
- **Cross-Validation**: Strictly chronological `TimeSeriesSplit` (never random shuffle).
- **Baselines**: Every leaderboard includes a Naive majority-class baseline and Buy-and-Hold period return.
- **VAR / VECM**: Lag selection by AIC, Granger F-tests, orthogonalized Impulse Response Functions, Johansen trace test for cointegration rank.
- **GARCH(1,1)**: `σ²_t = ω + α ε²_{t-1} + β σ²_{t-1}` for conditional volatility forecasting.
- **HMM Regime Detector**: 3-state Gaussian Hidden Markov Model on `[return, 10d vol]` ordered into Bear / Sideways / Bull.
- **SHAP**: `TreeExplainer` attributions on the Random Forest classifier explaining the latest UP/DOWN prediction.

## 7. Banking Fundamentals, Sentiment & Stress Testing
- Missing bank-specific ratios (`GNPA`, `NNPA`, `CASA`, `CAR`, `CET1`, `NPL`, `NCO`, `Efficiency Ratio`) are displayed as `N/A` and never fabricated. Users may override manually or upload CSV.
- Bank Health Score (0–100) linearly rescales weights across **available** metrics only.
- Stress testing combines genuine historical crisis window replays with illustrative linearized shocks (`rate bps`, `NPA bps`, `FX %`, `market %`).
