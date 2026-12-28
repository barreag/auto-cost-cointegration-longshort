# GARCH report — DCC hedge ratio, FHS conditional VaR, coverage scaling

Protocol: CFO quarterly calendar, 45 non-overlapping quarters (2015-12-21 .. 2026-12-11), 63d horizon, walk-forward, no lookahead. Carry = 0 (matches CFO headline table). Vol models: expanding formation; OLS comparator: trailing 252d (CFO protocol) plus expanding-window OLS control. Common-sample cut: formation >= 756 returns (n=36 quarters), comparators recomputed identically.

Dependency: GARCH/DCC implemented in-repo with scipy MLE; the `arch` package (awesome-quant candidate) was NOT added — recursions are short, stationarity is enforced by parameter transform, and tests cover simulated parameter recovery. Trade-off: we own optimizer robustness.

## Math in one page

- GARCH(1,1): r_t = mu + eps_t, eps_t = sigma_t z_t, sigma2_t = omega + alpha eps2_{t-1} + beta sigma2_{t-1}. Persistence alpha+beta near 1 = vol shocks decay slowly; 63d-ahead average variance mean-reverts from next-day variance toward omega/(1-alpha-beta) at rate (alpha+beta)^h.
- DCC(1,1) two-step: univariate GARCH per series -> standardized residuals z -> Q_t = (1-a-b)Qbar + a z_{t-1}z'_{t-1} + b Q_{t-1}, R_t = diag(Q_t)^-1/2 Q_t diag(Q_t)^-1/2, Sigma_t = D_t R_t D_t. Hedge weights at decision date: w = Sigma_legs^-1 cov(legs, basket) using next-day conditional Sigma. Estimation error compounds: 7 univariate fits + 2 DCC params + 21 correlations, early quarters on ~252 returns.
- FHS: resample standardized residuals iid (post-filter they are approximately iid; blocks would re-inject removed clustering), run the vol recursion pathwise 63d, read quantiles. Seed fixed; 20,000 paths.
- Coverage scaling: coverage = clip(0.5 * mean forecast vol seen so far / current forecast vol, 0.1, 1.0) — target calibrated on past+current forecasts only, average coverage ~50% by construction; judged vs equal-average-coverage fixed (the bar realized-vol scaling failed) and vs EWMA scaling head-to-head.

## Parameter estimates (expanding fits, across decision dates)

- Basket GARCH: alpha median 0.047, beta median 0.944, persistence median 0.989 (range 0.632..0.997).
- DCC: a median 0.009, b median 0.983 (correlation persistence a+b median 0.991). Small a = correlations move slowly; DCC weights then resemble a smoothed covariance, not a fast regime switch.

## 1. DCC hedge ratio vs OLS (full 45 quarters, carry 0)

| Policy | Mean | SD | VaR95 | CVaR95 | Worst | Turnover L1 | Eff. in | Eff. out |
|---|---|---|---|---|---|---|---|---|
| unhedged | 1.7% | 8.6% | 14.6% | 18.7% | 24.7% | n/a | n/a | n/a |
| ols252_cov50% | 1.0% | 5.4% | 10.0% | 11.3% | 13.5% | 0.153 | 0.825 | 0.788 |
| ols252_cov100% | 0.2% | 3.5% | 5.5% | 6.7% | 8.2% | 0.153 | 0.825 | 0.788 |
| ols_exp_cov100% | 0.3% | 3.4% | 5.7% | 6.3% | 6.7% | 0.013 | 0.818 | 0.803 |
| dcc_cov50% | 1.0% | 5.5% | 9.4% | 11.7% | 15.4% | 0.249 | 0.716 | 0.765 |
| dcc_cov100% | 0.3% | 3.7% | 6.0% | 6.3% | 6.4% | 0.249 | 0.716 | 0.765 |
| dcc_shrunk_cov50% | 1.0% | 5.5% | 9.4% | 11.4% | 14.4% | 0.161 | 0.798 | 0.792 |
| dcc_shrunk_cov100% | 0.3% | 3.5% | 5.5% | 6.3% | 7.3% | 0.161 | 0.798 | 0.792 |
| dcc_clipped_cov100% | 0.4% | 3.6% | 6.0% | 6.3% | 6.4% | 0.213 | 0.764 | 0.774 |

DCC cov100 VaR95 6.0% vs OLS-252 5.5% (+0.5pp); shrunk (lambda=0.5 toward OLS) 5.5%. Gaps under ~1pp on 45 quarters (VaR95 ~ 2nd-worst observation) are noise — no crowning. Raw DCC weights spiked once (ALI leg 1.81 in 2018-03, weight sum 2.44) when its conditional vol collapsed; shrinkage/clipping exist for exactly this estimation-error tail. Hedge effectiveness = 1 - var(net daily)/var(basket daily), in = formation 252d (in-sample for OLS-252), out = realised quarter daily returns.

Common-sample (n=36, formation >=756d): DCC cov100 VaR95 6.1% vs OLS-252 5.3% vs OLS-expanding 5.5% vs DCC-shrunk 5.1%.

## 2. FHS conditional VaR calibration (basket, full 45)

| Buffer | n | Exceed. | Rate | Kupiec p | Avg buffer | Buf low-vol | Buf high-vol |
|---|---|---|---|---|---|---|---|
| fhs_basket | 45 | 6.000 | 13.3% | 0.032 | 11.7% | 10.1% | 13.2% |
| fhs_basket_mu0 | 45 | 5.000 | 11.1% | 0.103 | 11.5% | 10.0% | 12.9% |
| gauss_garch_basket | 45 | 5.000 | 11.1% | 0.103 | 12.5% | 10.7% | 14.2% |
| gauss_ewma_basket | 45 | 6.000 | 13.3% | 0.032 | 12.2% | 9.8% | 14.5% |
| static_hist_basket | 45 | 4.000 | 8.9% | 0.278 | 16.6% | 15.5% | 17.6% |
| fhs_net50 | 45 | 5.000 | 11.1% | 0.103 | 7.4% | 6.7% | 8.0% |
| fhs_net100 | 45 | 3.000 | 6.7% | 0.625 | 5.5% | 5.3% | 5.7% |

Nominal exceedance 5% => ~2.25 expected in 45 quarters; FHS basket buffer was exceeded 6 times. Calibration inference at this n is weak (Kupiec test has low power; failing to reject is not proof of calibration). The conditional buffer's value is regime differentiation: compare avg buffer in high- vs low-vol halves above vs the static buffer, which by construction barely moves. Monthly-overlap supplement (dependent outcomes, descriptive only): FHS exceedance 15.0% over 133 monthly starts. Drift mu is fixed at formation mean — buffer levels inherit drift-estimation error (mu=0 sensitivity row: extrapolating 2015's negative formation drift shrank the first quarters' buffers badly). Exceedances concentrated in the low-forecast-vol half would mean the conditional buffer is thinnest exactly before calm-to-jump transitions — and that is what happened: 5 of 6 exceedances fell in the low-forecast-vol half. Conditional buffers differentiate regimes (avg 10.1% low-vol vs 13.2% high-vol) but are systematically too thin overall: avg buffer 11.7% vs static 16.6%, which was exceeded less often. A CFO using FHS buffers would need an explicit conservatism multiplier, calibrated out-of-sample.

## 3. Coverage scaling + vol-forecast scoreboard

| Policy | Avg cov | SD | VaR95 | CVaR95 | Worst |
|---|---|---|---|---|---|
| ols252_cov50% | 50.0% | 5.4% | 10.0% | 11.3% | 13.5% |
| garch_scaled | 49.8% | 5.7% | 10.2% | 12.1% | 13.0% |
| fixed_equal_avg_garch_scaled | 49.8% | 5.4% | 10.0% | 11.3% | 13.5% |
| ewma_scaled | 51.8% | 5.7% | 9.9% | 12.0% | 13.7% |
| fixed_equal_avg_ewma_scaled | 51.8% | 5.3% | 9.8% | 11.0% | 13.1% |

| Vol model | QLIKE | Vol corr | Mean fc vol | Mean realised vol |
|---|---|---|---|---|
| garch | 1.106 | 0.290 | 14.9% | 15.5% |
| ewma | 1.115 | 0.350 | 14.6% | 15.5% |
| rv63 | 1.159 | 0.266 | 15.5% | 15.5% |
| rv252 | 1.183 | 0.189 | 16.1% | 15.5% |

GARCH-scaled VaR95 10.2% vs equal-average fixed 10.0% (+0.1pp) vs EWMA-scaled 9.9%. QLIKE lower is better; vol corr is forecast vs realised next-quarter vol. This replicates/extends the parent prototype (37q, 756d rolling: GARCH QLIKE 1.213 vs EWMA 1.156) on the CFO calendar with expanding formation.

## Limitations

- 45 quarters: VaR95 ~ 2nd-worst obs; <1pp gaps are noise. Calibration: ~2 expected exceedances; Kupiec power is low.
- DCC estimation error: 7 series, early quarters ~252 formation returns; next-day conditional Sigma used for a 63d hedge (horizon-averaged covariance would differ).
- Gaussian GARCH innovations for estimation; FHS relaxes the distribution via residual resampling but keeps mu fixed at formation mean and assumes filtered residuals iid.
- yfinance continuous futures basis/roll caveats from README apply unchanged. Research only, not investment advice.

![Conditional vol and buffer](garch_conditional_vol.svg)
