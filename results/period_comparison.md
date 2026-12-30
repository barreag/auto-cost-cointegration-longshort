# Long/short results across four calendar periods

[Profitability and frequency chart](period_comparison.html) · [Pair scores](period_comparison_scores.csv) · [Comparable cohort](period_comparison_summary.csv) · [All calendars](period_comparison_runs.csv) · [Trade ledger](period_comparison_trades.csv)

## Fixed-setting results

Each cell shows cumulative net return and completed trades at base costs.

| Pair and fixed rule | 2017–2019 | 2020–2022 | 2023–2024 | 2025–2026 |
|---|---:|---:|---:|---:|
| GM / Century Aluminum · 504 fit, 63 daily z-score, 21 refit | 0.00% / 0 | −33.76% / 2 | +24.19% / 10 | +41.49% / 24 |
| Ford / Platinum · 252 fit, 126 daily z-score, 63 refit | +1.12% / 2 | −15.80% / 2 | +8.89% / 2 | +14.95% / 8 |
| WTI / Brent · 252 fit, 126 daily z-score, 63 refit | −2.99% / 2 | +0.02% / 11 | −0.07% / 8 | +7.78% / 8 |
| Ford / Autoliv · 252 fit and z-score, 63 refit | −11.25% / 2 | −3.18% / 1 | +27.92% / 2 | +11.01% / 2 |

GM–Century Aluminum averaged 5.0 completed trades per year in 2023–2024 and 12.1 in 2025–2026. After higher modeled costs it still earned 19.79% and 29.76% in those two periods. It lost 34.41% under those costs in 2020–2022. Ford–Platinum moved from roughly one to four trades per year between the two recent periods, with net return at higher costs rising from 8.23% to 11.48%. WTI–Brent had eight trades in each recent period and only 2025–2026 was profitable at higher costs.

## What the nearby windows changed

Ten of the 38 pairs had valid main-calendar tests for every period and every setting with 63-session refits. For these ten, reducing the daily z-score history from 63 to 42 sessions at a fixed 252-session fit increased trades in all four periods, from 104 to 136 in total. It improved the higher-cost profitable pair count in none of the periods. In 2020–2022 that count fell from five to three.

With a daily 63-session z-score, the 189-session fit produced six higher-cost winners in each of 2017–2019 and 2020–2022, versus four and five under the 252-session fit. In 2025–2026 it produced two versus four. The 378-session fit produced seven higher-cost winners in 2025–2026, but just two in 2020–2022. Its latter result came with 41 trades, versus 29 for the 252-session fit.

For GM–Century Aluminum with faster refits and a daily 63-session z-score, the 2020–2022 main-calendar result went from 0.00% with a 189-session fit and −0.88% with a 252-session fit to −26.71% with 378 sessions and −33.76% with 504. The shorter 126-session fit earned +8.50% on four trades, but the worst shifted calendar lost 10.70% at higher costs.

At a 252-session fit and a daily 63-session z-score, Ford–Autoliv and WTI–Brent each had positive base-cost net in all four periods on the main calendar. Ford–Autoliv lost 1.02% after higher costs in 2025–2026 and lost money on a shifted calendar in every period after higher costs. WTI–Brent lost after higher costs in the first three periods.

## Method

Each period starts with one unit of capital and no open positions. The first fit uses prices preceding the period. All open trades close by the final session in the period. This restarts refit schedules at the four boundaries, so the period returns can differ from slicing a single continuous backtest. Net and higher-cost returns compound completed trade returns. Trade counts per year and annualized returns use the actual length of each period.

The replay uses the same 38 pairs, a 20% rolling cointegration cutoff, fixed hedge-ratio sizing, and existing costs and execution rules. All pairs are tested with 63-session refits. Six pairs from the earlier analysis are also tested with 21-session refits. Each window setting uses three refit calendars. The chart uses four settings taken from the preceding comparison and holds each setting fixed across periods.

- To vary the **cointegration fit**, compare 126, 189, 252, 378 and 504 sessions with a 63-session daily z-score.
- To vary the **z-score history**, compare 42, 63 and 84 sessions with the fit held at either 252 or 504 sessions. The original 252-session z-score updated at refit and the 126-session daily z-score with the 252-session fit are additional reference settings.
- Score rows with insufficient preceding history or an active trade touching a nonpositive price are flagged and excluded from comparable aggregates. The negative April 2020 WTI close remains in the history as a signed mark. The log fit omits it, and the simulator refuses to price active trades across it. Continuous futures omit actual contract rolls, as in prior studies.
- Aggregate rows use a fixed cohort of pairs that have valid main-calendar results for every period and every tested lookback in that strategy. This holds the group constant, including the earlier periods where some listings lack a long fit window. Pair-level rows include all valid tests.

The 38-pair shortlist and the previously highlighted configurations used historical outcomes through December 2026. The four periods and shifted calendars reuse historical observations. The 5,808 scheduled runs contain 315 insufficient-history cases and 27 cases with an active trade touching a nonpositive mark. The 6,938 main-calendar trades reconcile to the pair-level returns.

Reproduce from the repository root with the existing market-map price cache.

```sh
OPENBLAS_NUM_THREADS=1 python scripts/run_period_comparison.py --offline
```
