# BankQuant Terminal — One-Page Methodology Cheat Sheet

A PDF version is also downloadable directly inside the app (**Multi-Scenario → Cheat Sheet PDF**).

| Model | What It Does (Simple) | Why Chosen | Assumptions / Limitations |
|---|---|---|---|
| **Markowitz MVO / Max Sharpe** | Finds weights maximizing return per unit of risk. | Standard textbook benchmark. | Sensitive to noisy mean estimates on short horizons. |
| **HRP** | Clusters correlated banks & allocates inverse-variance across tree branches. | Avoids unstable covariance inversion; robust OOS. | Ignores expected returns (risk-only). |
| **CVaR & Risk Parity** | CVaR limits worst 5% tail loss; Risk Parity equalizes risk contributions. | Captures banking crash tails better than variance. | Needs sufficient tail observations. |
| **ARDL & Bounds Test** | Separates short-run & long-run macro effects on a bank stock. | Handles mixed `I(0)` and `I(1)` series. | No `I(2)` variables allowed; check BG/CUSUM diagnostics. |
| **VAR / VECM (Johansen)** | Models cross-bank lead/lag shocks & equilibrium cointegration. | Reveals contagion & bank-index dynamics. | Lag-sensitive; assumes linear structure. |
| **GARCH(1,1)** | Captures volatility clustering over time. | Crisis volatility persists longer than flat σ implies. | Normal errors understate extreme fat tails. |
| **HMM Regime Detector** | Labels Bull, Sideways, and Bear market states. | Contextualizes strategy & risk performance. | Backward-looking unsupervised state estimates. |
| **LogReg / RF / GB + SHAP** | Predicts next-day/week direction chronologically; SHAP explains drivers. | Combines linear baseline with non-linear trees. | Low daily SNR — always compare to Naive Baseline. |
| **Backtesting** | Tests trading rules with fees, slippage, SL/TP, walk-forward. | Strict `t → t+1` execution prevents look-ahead bias. | Ignores intraday liquidity impact and gap fills. |

## Top Viva / Exam Q&A
1. **Why log returns?** Time-additive and better behaved for ADF, VAR, and GARCH.
2. **How do you guarantee no look-ahead bias?** Signals at close `t` execute at `t+1` via `shift(1)`. Proven by unit tests perturbing future bars.
3. **Why TimeSeriesSplit instead of K-Fold?** Random shuffling leaks future regimes into training sets.
4. **What does a negative ECT mean in ARDL?** Deviations revert toward long-run equilibrium (`-0.20` = ~20% correction/day).
5. **Why FX-adjusted vs local returns?** Separates bank stock alpha from currency risk via variance decomposition.
6. **Why mark missing ratios `N/A`?** Public feeds omit regulatory ratios (CET1/GNPA); honesty beats invented numbers.
