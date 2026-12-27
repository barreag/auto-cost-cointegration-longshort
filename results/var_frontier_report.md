# VaR frontier report — collars, layered hedge, CVaR weights

Protocol: identical to CFO report — 45 non-overlapping quarters (2015-12-21 .. 2026-12-11), 252d formation, 63d horizon, walk-forward, no lookahead. Net cost change = basket log change - hedge payoff + cost paid; positive = overrun vs quarter-start. **Expected cost** (frontier x-axis) is ex ante: mean synthetic premium for collars, avg coverage x 25bps carry scenario for linear hedges. Realised mean and upside participation (mean net change in the 19 quarters the basket fell) are shown separately — they contain 45 quarters of drift luck.

**Noise warning:** VaR95 with 45 quarters is ~the 2nd-worst observation. Differences below ~1pp are noise; no policy below is crowned on a sub-1pp gap.

![VaR frontier](var_frontier.svg)

## Frontier table (main policies; collars at vol x1.2 scenario)

| Policy | Avg cov | Exp. cost/qtr | VaR95 | CVaR95 | SD | Worst | Mean net | Down-qtr mean | Efficient |
|---|---|---|---|---|---|---|---|---|---|
| unhedged | 0% | 0.00% | 14.6% | 18.7% | 8.6% | 24.7% | 1.7% | -5.7% | True |
| fixed_50% | 50% | 0.12% | 10.1% | 11.4% | 5.4% | 13.6% | 1.1% | -3.5% | True |
| vol_scaled_252d | 57% | 0.14% | 11.4% | 13.6% | 5.8% | 17.0% | 1.2% | -3.1% | False |
| collar_+5/-5 | 100% | 0.15% | 9.4% | 10.5% | 5.3% | 11.2% | 1.3% | -3.7% | True |
| vol_scaled_63d | 60% | 0.15% | 9.2% | 11.6% | 5.4% | 13.9% | 1.0% | -3.1% | True |
| collar_+10/-10 | 100% | 0.19% | 13.2% | 14.2% | 7.3% | 15.4% | 1.8% | -5.0% | False |
| fixed_100% | 100% | 0.25% | 5.8% | 6.9% | 3.5% | 8.4% | 0.4% | -1.3% | True |
| cvar_weights_lam0_cov100% | 100% | 0.25% | 6.7% | 8.5% | 4.2% | 11.0% | 0.4% | -1.7% | False |
| cvar_weights_lam0.5_cov100% | 100% | 0.25% | 6.4% | 7.6% | 3.8% | 9.7% | 0.4% | -1.5% | False |
| layered_100%_vs_quarter_start | 100% | 0.25% | 5.8% | 6.9% | 3.5% | 8.4% | 0.4% | -1.3% | True |
| protective_call_+10 | 100% | 0.77% | 13.8% | 15.5% | 8.0% | 17.2% | 2.1% | -5.1% | False |
| collar_+5/-10 | 100% | 1.11% | 10.5% | 11.7% | 6.3% | 12.3% | 1.7% | -4.1% | False |
| protective_call_+5 | 100% | 1.69% | 11.8% | 12.9% | 6.9% | 14.0% | 2.1% | -4.2% | False |

Efficient (no policy with both lower expected cost and lower VaR95): **unhedged, fixed_50%, collar_+5/-5, vol_scaled_63d, fixed_100%, layered_100%_vs_quarter_start**. Layered 100% sits exactly on fixed 100% vs quarter-start — see layered section. Frontier membership of collar_+5/-5 and vol_scaled_63d is within noise of each other and of fixed 50% (VaR gaps <1pp, expected-cost gaps ~0.02pp); the robust frontier points are unhedged -> fixed 50% -> fixed/layered 100%.

![Collar payoff shapes](var_frontier_collar_payoff.svg)

## 1. Options collars (synthetic premia — scenarios)

Underlying = basis-hedge portfolio return (the tradable proxy; the basket itself is not tradable — a basket-underlying bound is in the CSV). European, r=0, no skew, vol = trailing 252d realised hedge-portfolio vol x markup. **Premia are scenario prices, not market quotes.** Skew direction: commodity upside skew (supply shocks) would make the long call pricier and the short put cheaper than Black-Scholes — both legs against the collar buyer — so x1.2/x1.5 markups partially proxy that; a vol-risk-premium markup on both legs is not identical to skew.

| Policy | Scenario | Mean premium/qtr | VaR95 | CVaR95 | SD | Down-qtr mean |
|---|---|---|---|---|---|---|
| collar_+5/-10 | vol x1 | 0.87% | 10.2% | 11.4% | 6.3% | -4.4% |
| collar_+5/-10 | vol x1.2 | 1.11% | 10.5% | 11.7% | 6.3% | -4.1% |
| collar_+5/-10 | vol x1.5 | 1.42% | 10.8% | 12.0% | 6.3% | -3.8% |
| collar_+10/-10 | vol x1 | 0.12% | 13.1% | 14.1% | 7.3% | -5.0% |
| collar_+10/-10 | vol x1.2 | 0.19% | 13.2% | 14.2% | 7.3% | -5.0% |
| collar_+10/-10 | vol x1.5 | 0.29% | 13.3% | 14.3% | 7.3% | -4.9% |
| collar_+5/-5 | vol x1 | 0.12% | 9.3% | 10.4% | 5.3% | -3.8% |
| collar_+5/-5 | vol x1.2 | 0.15% | 9.4% | 10.5% | 5.3% | -3.7% |
| collar_+5/-5 | vol x1.5 | 0.20% | 9.4% | 10.5% | 5.3% | -3.7% |
| protective_call_+5 | vol x1 | 1.19% | 11.0% | 12.2% | 6.9% | -4.7% |
| protective_call_+5 | vol x1.2 | 1.69% | 11.8% | 12.9% | 6.9% | -4.2% |
| protective_call_+5 | vol x1.5 | 2.48% | 13.1% | 14.1% | 7.0% | -3.5% |
| protective_call_+10 | vol x1 | 0.45% | 13.4% | 14.8% | 7.9% | -5.3% |
| protective_call_+10 | vol x1.2 | 0.77% | 13.8% | 15.5% | 8.0% | -5.1% |
| protective_call_+10 | vol x1.5 | 1.35% | 14.9% | 16.6% | 8.0% | -4.5% |
| collar_+10/-10_on_basket_bound | vol x1.2 | 0.23% | 9.9% | 10.0% | 6.3% | -4.5% |

collar_+10/-10 (x1.2): mean premium 0.19%/qtr, VaR95 13.2%, down-quarter mean -5.0%. Equal-expected-cost fixed coverage (76% at 25bps carry): VaR95 7.9%, down-quarter mean -2.3%. The collar's On VaR95 per expected-cost dollar the linear hedge wins by a wide margin; what the premium buys is downside participation (down-quarter mean), not tail reduction — the CFO retains the first strike-width of every cost increase, which is most of the VaR95 tail, plus basis risk on top.

collar_+5/-10 (x1.2): mean premium 1.11%/qtr, VaR95 10.5%, down-quarter mean -4.1%. Equal-expected-cost fixed coverage (100% at 25bps carry): VaR95 5.8%, down-quarter mean -1.3%. The collar's On VaR95 per expected-cost dollar the linear hedge wins by a wide margin; what the premium buys is downside participation (down-quarter mean), not tail reduction — the CFO retains the first strike-width of every cost increase, which is most of the VaR95 tail, plus basis risk on top.

## 2. Layered rolling hedge

Layers: 25% of target locked at each of the four decision dates ending at the delivery quarter's start. **Vs quarter-start, layered is mathematically identical to fixed at the same coverage** — the position held during the quarter is the same; earlier locks only move mark-to-market into prior quarters. Layering changes the *budget reference*, so it is judged against a budget set 4 quarters before delivery (subset n=41 quarters; fixed/unhedged on same subset):

| Policy (vs annual budget) | n | Mean | SD | VaR95 | CVaR95 | Worst |
|---|---|---|---|---|---|---|
| unhedged_vs_annual_budget | 41 | 8.4% | 20.8% | 38.3% | 50.3% | 62.0% |
| fixed_50%_vs_annual_budget | 41 | 8.0% | 19.5% | 37.7% | 48.7% | 62.4% |
| layered_50%_vs_annual_budget | 41 | 6.8% | 16.9% | 34.3% | 40.7% | 52.6% |
| fixed_100%_vs_annual_budget | 41 | 7.5% | 18.9% | 38.8% | 47.7% | 62.7% |
| layered_100%_vs_annual_budget | 41 | 5.1% | 14.1% | 27.6% | 34.9% | 43.2% |

Locked-price dispersion: SD of (quarter-start hedge level - average lock level) = 7.4% vs SD of (quarter-start - annual-budget level) = 16.2% for a single decision-date lock measured against the budget date. Layering averages entry timing; it does not reduce quarter-ahead VaR vs quarter-start. Vs an annual budget it cuts SD/VaR95 materially in this sample because four locks average the budget-to-delivery price path a single quarter-start lock leaves fully exposed (fixed 100% vs annual budget is no better than unhedged on VaR95: it hedges only the delivery quarter, not the year of drift before it). Mean gaps vs annual budget contain rising-sample drift (earlier locks were cheaper ex post) and are not an expected saving; subset-n and noise warnings apply.

## 3. CVaR-optimized weights + vol-scaled coverage

**Overfit warning (loud):** CVaR95 weights minimise the tail of 252 formation days — ~13 tail observations for 6 weights. Constraints w>=0, sum<=1.2; shrinkage lambda toward OLS predeclared (0 / 0.5; lambda=1 is OLS = fixed).

| Policy | VaR95 | CVaR95 | SD | Worst | Mean net |
|---|---|---|---|---|---|
| cvar_weights_lam0_cov100% | 6.7% | 8.5% | 4.2% | 11.0% | 0.4% |
| cvar_weights_lam0_cov50% | 10.9% | 12.5% | 5.8% | 14.9% | 1.1% |
| cvar_weights_lam0.5_cov100% | 6.4% | 7.6% | 3.8% | 9.7% | 0.4% |
| cvar_weights_lam0.5_cov50% | 10.5% | 11.9% | 5.6% | 14.2% | 1.1% |
- CVaR weights lambda=0 vs OLS fixed 100%: VaR95 6.7% vs 5.8% (+0.9pp), CVaR95 8.5% vs 6.9%, SD 4.2% vs 3.5%.
- CVaR weights lambda=0.5 vs OLS fixed 100%: VaR95 6.4% vs 5.8% (+0.6pp), CVaR95 7.6% vs 6.9%, SD 3.8% vs 3.5%.

Vol-scaled coverage: coverage = clip(8.5% / forecast basket vol, 10%, 100%), target predeclared, forecast trailing 63d/252d realised vol. Judged vs equal-average-coverage fixed — the bar z-tiers failed:

- Vol-scaled 63d: avg coverage 60%, VaR95 9.2% vs equal-avg fixed 9.0% (+0.2pp), SD 5.4% vs 4.9%, CVaR95 11.6% vs 9.9%.
- Vol-scaled 252d: avg coverage 57%, VaR95 11.4% vs equal-avg fixed 9.3% (+2.1pp), SD 5.8% vs 5.1%, CVaR95 13.6% vs 10.4%.

## Limitations

- Synthetic option premia: Black-Scholes, European, r=0, no skew/smile, vol = trailing realised x markup scenarios. Real OTC collar quotes would differ, plausibly against the buyer (upside commodity skew).
- Collar payoff is on the basis-hedge portfolio log change; basis risk vs the physical basket remains, as with futures.
- Carry (25bps/qtr) is a scenario, unobservable from yfinance; frontier x-positions of linear policies scale with it. At carry=0 linear hedges have zero expected cost and the frontier collapses to fixed-100% — the collar case then rests only on downside participation.
- Layered annual-budget comparison uses a subset (n=41) and a 4-quarter budget reference; not comparable to quarter-start VaR95 levels.
- CVaR weights: ~13 tail obs in formation; walk-forward evaluation is honest but tail-optimisation may still be fitting formation noise.
- 45 quarters: VaR95/CVaR95 are tail order statistics. Research only, not hedging advice.
