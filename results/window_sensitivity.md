# Cointegration and z-score lookback sensitivity

[Compare the windows](window_sensitivity.html) · [Results by window](window_sensitivity_summary.csv) · [Pair scores](window_sensitivity_scores.csv) · [All calendars](window_sensitivity_runs.csv) · [Main-calendar trades](window_sensitivity_trades.csv)

The [four-period follow-up](period_comparison.md) compares additional lookbacks and extends the replay back to 2017.

The test covers the same 38 pairs and daily prices from January 2023 through December 24, 2026. All 38 use the existing 63-common-session refit interval and a 2-standard-deviation entry. Six pairs from the earlier comparison also use the existing faster rule with 21-session refits and a 1.5-standard-deviation entry. Compare lookbacks within each rule.

## Results across all 38 pairs

The comparison holds the z-score window at 63 sessions and updates it daily. Only the cointegration lookback changes in the last three rows. The first row is the previous reference.

| Fit sessions | Z-score history | Trades | Convergence exits | Profitable pairs | Profitable at higher costs on all three calendars |
|---:|---|---:|---:|---:|---:|
| 252 | 252 at refit | 107 | 38 | 17 | 4 |
| 126 | 63 daily | 184 | 118 | 15 | 5 |
| 252 | 63 daily | 169 | 108 | 15 | 3 |
| 504 | 63 daily | 183 | 111 | 19 | 7 |

At a fixed 252-session cointegration lookback, switching to the shorter daily z-score gave 62 more trades. Two fewer pairs were profitable. That change affects the definition of convergence because a daily z-score uses a moving mean and volatility. The net results already count each strategy's actual fills.

## Pair-level sensitivity

| Pair | Refit sessions | Cointegration sessions | Z-score history | Trades | Net | Worst calendar at higher costs |
|---|---:|---:|---|---:|---:|---:|
| GM / Century Aluminum | 21 | 252 | 252 at refit | 18 | +33.39% | +16.40% |
| GM / Century Aluminum | 21 | 504 | 504 at refit | 24 | +66.36% | +37.08% |
| GM / Century Aluminum | 21 | 504 | 63 daily | 35 | +84.50% | +37.36% |
| Ford / Autoliv | 63 | 252 | 252 at refit | 4 | +41.97% | +2.93% |
| Ford / Autoliv | 63 | 504 | 504 at refit | 4 | −6.02% | −8.04% |
| Ford / Platinum | 63 | 252 | 126 daily | 10 | +26.80% | +7.61% |
| WTI / Brent | 63 | 252 | 126 daily | 17 | +7.87% | +2.57% |

**GM–Century Aluminum** was positive on all three calendars after higher costs for all 14 settings under the 63-session refit and eight of 14 under the faster refit. At 504 fit sessions and a daily 63-session z-score, the faster rule produced 29–35 trades across calendars. Main-calendar return at higher costs was +62.72%, maximum drawdown was 20.63%, and excluding the best trade left +59.91% at base costs. The largest trade again overlapped the October 2025 GM earnings release and Century smelter disruption. There were 12 trades closed in 2026 and most of the gains came earlier.

**Ford–Autoliv** was positive on the main 63-session calendar in seven of 14 settings and passed all stressed calendars in three. **Ford–Platinum** produced four more trades with a daily 126-session z-score at roughly the same main-calendar base return as the prior test. **WTI–Brent** improved after higher costs with the same daily window. Ford–Platinum and WTI–Brent each passed all stressed calendars in four of 14 settings under the 63-session refit.

## What changes

- **Cointegration lookback.** At each refit, estimate the hedge ratio and run the directional Engle–Granger test on the prior 126, 252 or 504 common observations. The fit stays in place until the next refit. The cutoff stays at 20%, and the previous hedge-ratio and half-life limits still apply. Eligible windows count periods that pass all three filters.
- **Z-score lookback.** Keep the estimated relationship fixed and vary the sample used to center and scale its residuals. The original version uses the entire fitting window. The alternatives use the prior 63 or 126 common observations. A fixed z-score baseline updates at each refit and uses prices through the final formation close. A daily baseline updates with the prior closes and excludes the signal close.
- **Execution.** Next common close fills, fixed trade quantities, exit near 0.5 standard deviations, a spread stop at 4 and scheduled closing at the end of the trading window. Base costs remain 10 basis points per unit of entry and exit turnover plus 2% annual equity or fund borrow. Higher costs are 25 basis points and 5% borrow.
- **Repeatability.** Each setting is tested on the main calendar and two shifted refit calendars. Shifted calendars reuse the same underlying price history. The earlier shortlist used this evaluation period, and comparing these windows adds another retrospective choice. Reported returns are cumulative for individually funded pairs.

Run from the repository root using the market-map price cache.

```sh
OPENBLAS_NUM_THREADS=1 python scripts/run_window_sensitivity.py --offline
```
