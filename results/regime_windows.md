# Regime-dependent windows for long/short trades

[Pair and period scores](regime_windows_scores.csv) · [All calendars](regime_windows_runs.csv) · [Refit decisions](regime_windows_refits.csv) · [Trade ledger](regime_windows_trades.csv)

The [full-shortlist follow-up](regime_shortlist.md) tests the same rules across all 38 pairs.

The pilot replays GM–Century Aluminum, Ford–Platinum, WTI–Brent and Ford–Autoliv across the same four historical periods, using three refit calendars. At each refit, the most recent available 21-session annualized SPY volatility is compared with the 75th percentile of its previous 252 observations. The percentile excludes the observation being classified. The selected windows stay in effect until the next refit.

| Setting | Typical volatility | High volatility |
|---|---|---|
| Fixed long | Long fit, 63-session daily z-score | Same |
| Fixed short | 126-session fit, 63-session daily z-score | Same |
| Adaptive fit | Long fit, 63-session daily z-score | 126-session fit, 63-session daily z-score |
| Adaptive z-score | Long fit, 63-session daily z-score | Long fit, 42-session daily z-score |
| Adaptive fit and z-score | Long fit, 63-session daily z-score | 126-session fit, 42-session daily z-score |

The long fit is 504 sessions for GM–Century Aluminum and 252 for the other pairs. The refit interval remains 21 sessions for GM–Century Aluminum and 63 for the others. The cointegration threshold, entry and exit levels, modeled execution and cost rules match the corresponding fixed-window benchmarks.

## Results

The table counts 16 pair-period combinations. Each period starts flat. Net returns compound trades within each pair and period.

| Setting | Trades | Positive after base costs | Positive after higher costs | Positive after higher costs on every calendar |
|---|---:|---:|---:|---:|
| Fixed long | 102 | 12 | 8 | 5 |
| Fixed short | 83 | 7 | 3 | 1 |
| Adaptive fit | 99 | 13 | 9 | 4 |
| Adaptive z-score | 106 | 11 | 8 | 5 |
| Adaptive fit and z-score | 107 | 14 | 11 | 4 |

Changing both windows beat the fixed long rule after base costs in seven comparisons, tied in six and lost in three. For GM–Century Aluminum it changed 2020–2022 from −33.76% to +8.25% in two trades on the main calendar. A shifted calendar still lost 6.15% at higher costs. The best result in that period for the main calendar came from adapting only the fit (+12.39%). For 2025–2026 changing both windows increased net from +41.49% on 24 trades to +60.08% on 22 trades. Net at higher costs was at least +16.82% across the three calendars, versus +7.62% under the fixed long rule.

Ford–Platinum and WTI–Brent improved on the main calendar in 2025–2026 when both windows changed. Ford–Platinum still lost at higher costs on a shifted calendar. WTI–Brent's worst-calendar result at higher costs fell from +4.77% to +3.66%. Ford–Autoliv's worst-calendar result fell from −3.31% to −5.46%. The fixed reference here uses a daily 63-session z-score, including where the earlier period report showed another reference.

SPY volatility is a broad market measure and can miss shocks confined to the individual instruments. The shortlist and the chosen window lengths use the historical project context. A forward replay would need to freeze the classification rule before collecting new observations. Two alternate WTI calendars touched the nonpositive April 2020 mark and were excluded under the existing simulation rule. A period counts as positive on every calendar only when all three runs are valid and positive after higher costs.

Reproduce with `OPENBLAS_NUM_THREADS=1 python scripts/run_regime_windows.py --offline`.
