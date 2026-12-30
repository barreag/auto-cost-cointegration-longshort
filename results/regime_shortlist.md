# Adaptive trading windows across the 38-pair shortlist

[Compare rules by period](regime_shortlist.html) · [Aggregate results](regime_shortlist_summary.csv) · [Pair and period scores](regime_shortlist_scores.csv) · [Matched differences](regime_shortlist_deltas.csv) · [All calendars](regime_shortlist_runs.csv) · [Refit decisions](regime_shortlist_refits.csv) · [Trade ledger](regime_shortlist_trades.csv)

The [fresh-data paper validation](forward_validation.md) freezes three pairs and benchmarks each adaptive rule against its fixed windows.

## Results on the matched main calendar

Of 152 possible pair-periods, 151 are available for all five rules. NIO–Adient lacks the required prior history for 2017–2019.

| Rule | Completed trades | Profitable after base costs | Profitable after higher costs |
|---|---:|---:|---:|
| Fixed long | 471 | 60 | 51 |
| Fixed short | 432 | 60 | 52 |
| Adaptive fit | 460 | 65 | 56 |
| Adaptive z-score | 498 | 57 | 48 |
| Adaptive fit and z-score | 481 | 66 | 56 |

The two adaptive-fit rules produced five more profitable pair-periods at higher costs than the fixed long window. Shortening just the z-score increased trade count the most, with the fewest profitable pair-periods after higher costs. Compared with the fixed long rule, adapting both improved higher-cost net in 28 pair-periods, tied in 85 and reduced it in 38. Many of the small differences left the pair-period on the same side of zero. Median annualized return across all 151 pair-periods was 0% under all five rules, including inactive periods. Restricting to each rule's active pair-periods, median cumulative net was +1.29% for changing both windows, +1.17% for changing the fit, +1.09% for the fixed long fit and +0.19% for the fixed short fit. The active sets vary by rule.

| Period | Matched pairs | Fixed long trades | Adaptive both trades | Fixed long positive after higher costs | Adaptive both positive after higher costs |
|---|---:|---:|---:|---:|---:|
| 2017–2019 | 37 | 116 | 113 | 15 | 17 |
| 2020–2022 | 38 | 173 | 180 | 14 | 17 |
| 2023–2024 | 38 | 85 | 87 | 8 | 9 |
| 2025–2026 | 38 | 97 | 101 | 14 | 13 |

## Stricter calendar check

Three pairs have at least one 2020–2022 shifted replay that encountered the nonpositive WTI mark. The strict cohort has 148 pair-periods, each with valid results on all three calendars for all five rules. The fixed short window was positive after higher costs on every calendar in 23 pair-periods. The corresponding counts were 20 for adapting only the fit, 20 for adapting only the z-score, 19 for adapting both and 18 for the fixed long window.

In 2025–2026, **GM–Century Aluminum** earned +60.08% net on 22 trades using the adaptive fit and z-score, versus +41.49% on 24 under the fixed long rule. Its worst calendar at higher costs improved from +7.62% to +16.82%. **WTI–Brent** earned +12.88% on 11 trades versus +6.98% on seven, but its worst-calendar higher-cost result fell from +4.77% to +3.66%. **WTI–gasoline** earned +3.10% on three trades versus +1.09% on three, and its worst-calendar higher-cost return improved from −1.32% to +2.20%. Ford–Platinum improved markedly on the main calendar and still lost money after higher costs on a shifted calendar.

## Comparison

The replay covers 2017–2019, 2020–2022, 2023–2024 and 2025 through December 24, 2026. The 38 pairs are the existing market-map shortlist. Each pair starts flat in each period. Both fixed and adaptive rules use the same per-pair refit interval, entry and exit thresholds, eligibility tests, sizing and costs. GM–Century Aluminum retains the pilot's 21-session refit and 504-session long window. The other 37 pairs use 63-session refits and a 252-session long window.

At a refit, high volatility means the latest available 21-session SPY realized volatility exceeds the 75th percentile of its previous 252 observations. The label and lookbacks stay fixed until the next scheduled refit. Both variants of a daily z-score use only spread observations preceding the signal close.

| Rule | Typical volatility | High volatility |
|---|---|---|
| Fixed long | Long fit, 63-session z-score | Same |
| Fixed short | 126-session fit, 63-session z-score | Same |
| Adaptive fit | Long fit, 63-session z-score | 126-session fit, 63-session z-score |
| Adaptive z-score | Long fit, 63-session z-score | Long fit, 42-session z-score |
| Adaptive fit and z-score | Long fit, 63-session z-score | 126-session fit, 42-session z-score |

The main-calendar comparison holds the set of pair-periods constant across all five rules. A period without sufficient preceding history for the long fit is excluded for all rules. A replay that encounters a nonpositive mark during an active futures trade is flagged under the existing price model. The all-calendar comparison additionally requires valid results for every rule on all three calendars. A return of exactly zero does not count as profitable. Median net return describes a typical pair-period. Neither matched counts nor median returns are portfolio results.

FX returns use the reciprocal USD value of the local currency, without carry. Futures use continuous prices and exclude actual roll execution. Stock and fund borrow and modeled turnover charges use the prior project's rates. The shortlist and the regime rule were selected using historical project data. The comparison measures historical sensitivity.

Reproduce with `OPENBLAS_NUM_THREADS=1 python scripts/run_regime_shortlist.py --offline`. Use `--workers 1` for a sequential replay.
