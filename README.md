# Long/short pairs in the automotive supply chain

This project tests whether long/short pairs across automakers, suppliers, commodities and currencies earn positive returns after trading costs. It tracks trading frequency and checks whether results persist across periods and refit schedules.

## Current focus — paper validation

**GM / Century Aluminum, WTI / Brent and WTI / RBOB gasoline** were the only three of 38 candidates profitable under higher costs on all three refit schedules with adaptive windows in 2025–2026. GM / Century Aluminum led with +60.08% net over 22 simulated trades on the main schedule. Each pair is evaluated independently. Both energy pairs share a WTI leg.

[Validation report](results/forward_validation.md) · [Frozen rules](results/forward_protocol.json) · [Pair status](results/forward_status.csv) · [Paper trade ledger](results/forward_trades.csv)

The initial December 30, 2026 snapshot contained two completed sessions after the research cutoff. Both preceded the rule freeze and neither produced an entry. The December 30 close is the first eligible prospective signal, with a fill possible at the next common close. **The initial snapshot contains no prospective trades.** Continuous futures prices omit actual contract rolls.

## Fixed versus adaptive windows

The [window tests](results/window_sensitivity.md) and [period comparison](results/period_comparison.md) led to a [regime study](results/regime_windows.md) and an [adaptive test across all 38 pairs](results/regime_shortlist.md). At each refit, the adaptive rule shortens the estimation and z-score windows when 21-session SPY volatility exceeds its prior 252-session 75th percentile.

Across 151 comparable pair-periods, adapting both windows produced 481 trades and 66 profitable pair-periods after base costs. Fixed long windows produced 471 trades and 60 profitable pair-periods. Under higher costs across all three schedules, fixed short windows passed more often than the adaptive rule (23 versus 19 of 148). Paper validation therefore keeps both fixed benchmarks.

## Original 57-pair study

Lear versus copper led this earlier study. It earned 47.44% cumulatively after modeled costs in 15 trades from January 2016 through December 24, 2026, about 3.6% annualized with idle cash earning zero. Only three trades occurred from 2023 onward. None of the 57 primary pairs passed all the validation checks.

[Interactive pair explorer](results/pairs.html) · [Every pair](results/pairs_scores.csv) · [Trade ledger](results/pairs_trades.csv) · [Calendar and fund checks](results/pairs_sensitivity.csv)

Download the HTML file and open it locally. Select a pair to inspect the monthly value of $100, long and short legs, entry and exit dates, drawdowns and net returns.

## Market intelligence and expanded universe

[Read the Lear copper exposure analysis](results/market_intelligence.md) · [Explore all 2,850 pairs](results/market_map.html) · [OEM × supplier heat maps](results/oem_suppliers.html) · [Print the maps](results/oem_suppliers.pdf)

The expanded study compares 76 instruments across six groups. Lear uses substantial copper, but price indices cover most purchases. Controlling for SPY, GM and Ford reduces daily Lear/copper return correlation to 0.061. No pair in the expanded screen survives a 5% global false discovery rate. Treat trading results below as historical simulations with time-varying relationships.

[Compare 5%, 10% and 20% cutoffs](results/map_thresholds.csv) · [38 long/short research candidates](results/map_long_short.csv) · [OEM and supplier repeats](results/oem_watchlist.csv)

Requiring positive slopes and the same regression direction in 2015–2022 and 2023–2026 gives 4, 9 and 38 candidates at the three pair-level cutoffs. Five OEM/supplier pairs qualify at 20%. Volkswagen/Aptiv also qualifies at 5%. These screens measure repeatability. The separate trading simulations below include costs.

## Backtest of all 38 shortlisted pairs

[Profitability and frequency rankings](results/shortlist.html) · [Backtest report](results/shortlist_backtest.md) · [Ranking CSV](results/shortlist_ranking.csv) · [Trade ledger](results/shortlist_trades.csv)

The 20% rolling cutoff produced 107 trades across the shortlist from 2023 through December 24, 2026. Ford/Autoliv led on simulated net return. WTI/Brent led on trade count. The faster variant generated 226 trades, with GM/Century Aluminum leading net performance. Reproduce using `OPENBLAS_NUM_THREADS=1 python scripts/run_shortlist.py --offline`.

## Four-candidate profitability and frequency study

[Read the comparison](results/tuning_report.md) or download the [interactive chart](results/tuning.html). The follow-up compares 48 combinations per pair using 2016–2022 for rule selection. From January 2023 through December 24, 2026, the selected Lear/copper futures rule produced six trades and +25.31% net versus three trades and +10.53% under the original rule. Five of the six trades occurred in 2026. Results for the other three pairs were mixed.

Run `OPENBLAS_NUM_THREADS=1 python scripts/run_tuning.py` to generate the comparison. It reuses the main price cache and downloads a separate pre-2015 sample. Add `--offline` after both caches are populated.

## What the backtests show

The original [mixed commodity and currency strategy](results/backtest_metrics.csv) lost 21.47% gross and 27.52% at 10 basis points of turnover cost across 122 trades. Expanding to [171 pairs](results/all_pairs_walkforward.csv) still lost 12.63% after costs. A positive [contribution](results/pair_contribution.csv) there is an unadjusted sum of a pair's trades at varying portfolio weights. It does not tell us what an independently funded pair earned.

The original 57-pair study tests each pair independently with no FX pairs. Of 57 pairs, 21 finished positive after modeled costs, 33 lost money and 3 never traded. There were 281 completed trades. Results are compounded returns on gross starting capital over almost 11 years. The following examples are selected to show the strongest leads and important counterexamples.

| Pair | Trades | Gross | Net | Higher costs | Net since 2023 (trades) |
|---|---:|---:|---:|---:|---:|
| Lear / copper | 15 | +52.5% | +47.4% | +40.1% | +10.5% (3) |
| Cleveland-Cliffs / hot-rolled coil | 5 | +24.7% | +23.4% | +21.4% | 0% (0) |
| Southern Copper / copper | 12 | +26.1% | +22.4% | +17.0% | +3.0% (1) |
| Lear / BorgWarner | 6 | +23.0% | +21.1% | +18.2% | +17.3% (4) |
| Magna / BorgWarner | 13 | +25.2% | +20.7% | +14.2% | +7.5% (2) |
| Hot-rolled coil / iron ore | 1 | +15.5% | +15.3% | +15.0% | +15.3% (1) |
| WTI / Brent | 27 | +9.2% | +3.5% | −4.5% | +4.6% (15) |
| Magna / hot-rolled coil | 5 | −32.1% | −33.1% | −34.7% | −17.1% (3) |

**Supplier versus commodity.** [Lear's E-Systems business](https://www.sec.gov/Archives/edgar/data/842162/000084216226000011/lear-20251231.htm) supplies electrical distribution systems. This motivates testing copper. Lear's other businesses, pass-through agreements and stock-market exposure can all move its share price independently. In the test, 11 trades were long Lear and short copper, while four went the other way. Eleven of 15 trades made money. The largest daily peak-to-trough loss was 8.49%. Removing the best trade still left +35.1% cumulatively.

For example, on July 11, 2023 the spread was 2.12 standard deviations above its fitted mean. The simulated position entered July 12 with 80.6% of gross exposure short Lear and 19.4% long copper. It exited September 21 with +9.57% gross and +9.08% net. The remaining two later trades returned +1.43% and −0.10%. That concentration limits confidence in the later performance. The final window starting October 9, 2026 did not qualify for this pair. The study gives no live entry signal.

**Commodity versus commodity.** WTI/Brent had the most trades, but lost money under higher costs. Four of 13 commodity pairs finished positive. Steel/iron ore had one trade, and Cleveland-Cliffs/coil produced no trades after 2022. Neither shows repeated recent profitability. A spread that returns to its mean can still lose money if it moves too little to cover entry and exit costs.

## Robustness and selection for the original 57 pairs

Require positive early net return with at least 10 trades through 2022, positive later net return with at least five trades, positive full-sample return at higher costs and a positive result after dropping the best trade. These are research filters, not statistical guarantees. Four pairs passed the early screen. None had five later trades. With 57 comparisons, a top ranking by itself is weak evidence. The same sample was already explored and the list of surviving companies was chosen retrospectively.

Shift the 63-session refit calendar by 21 and 42 common sessions, using a shortened first window in each period. All three schedules cover the same evaluation span. The columns below show cumulative net returns.

| Pair | Original | +21 sessions | +42 sessions |
|---|---:|---:|---:|
| Lear / copper | +47.4% | +26.7% | +17.6% |
| Lear / CPER, follow-up | +29.7% | +53.9% | +16.2% |
| Southern Copper / copper | +22.4% | −9.9% | −4.9% |
| Magna / BorgWarner | +20.7% | −1.0% | +0.4% |
| WTI / Brent | +3.5% | +13.9% | +10.1% |

The [United States Copper Index Fund](https://www.uscfinvestments.com/cper) gives a second way to test the copper leg. Lear/CPER remained positive at higher costs on all three schedules, with only one to four later trades per schedule. It was added after seeing the futures result and uses overlapping dates. It is a sensitivity check, not independent confirmation. See the [fund trades](results/pairs_fund_trades.csv). The best use of this result is to paper-track both implementations prospectively with actual bid/ask prices, short availability and dated copper contracts.

## Rules and accounting for the original 57 pairs

1. Use daily Yahoo Finance USD closes from 2015 through December 24, 2026. Stocks and funds use adjusted closes. Commodity futures use continuous closes. Each pair uses dates on which both have observations, without forward filling. Nonpositive prices do not enter the log regression. An active trade with such a price stops the run for review.
2. For each 63-session window, use the previous 252 common sessions to fit log(Y) = intercept + beta × log(X) + spread. Require Engle–Granger p below 0.10, beta between 0.2 and 3 and estimated half-life of 2 to 60 sessions. The first leg is fixed in advance. Selection repeats each window using past observations only. The per-window p-value is a trading filter without multiplicity adjustment.
3. If the spread is 2 to under 4 standard deviations high, short Y and buy X. If low, reverse the legs. Size Y at 1/(1+beta) and X at beta/(1+beta) of gross exposure. This controls gross size but does not guarantee dollar or market neutrality.
4. Fill at the next common close. Keep quantities fixed over the trade. Exit on reaching or crossing the 0.5 band toward the mean or hitting a 4-standard-deviation stop, also at the next close. After an extreme reading, require a move back inside 2 before re-entry within that window. Close remaining positions on the scheduled final close. Restart the calendar in January 2023 with no trade crossing the split.
5. Compound closed trades and mark open positions daily. Net deducts 10 bp per dollar of turnover on entry and exit, plus 2% annualized on the marked short equity or fund leg by calendar day. The higher-cost case uses 25 bp and 5%. Adjusted closes incorporate distributions. Idle capital earns zero. The tests assume fractional positions and exclude financing, taxes, margin calls, changing availability of shorts and actual futures rolls. Daily closes across markets need not be synchronous. See [short sale mechanics](https://www.investor.gov/introduction-investing/investing-basics/how-stock-markets-work/stock-purchases-and-sales-long-and) and [CME contract rolls](https://www.cmegroup.com/education/courses/introduction-to-futures/understanding-futures-expiration-contract-roll.hideSubnav.educationIframe.html?hideAddThisExt=y&hideFooter=y&hideHeader=y&hideRightRail=y).

The [window log](results/pairs_windows.csv) gives fitted parameters and eligibility. [Monthly equity](results/pairs_monthly.csv) starts from a unit of capital per pair. The [original statistical screen](results/all_pairs_report.md) remains available separately. The original strategy used different calendars, position sizing, stop handling and execution assumptions.

## Original universe

- 11 commodity futures cover steel, iron ore, aluminum, copper, platinum, palladium, crude oil, refined products and natural gas.
- Supplier peers use Magna (MGA), Lear (LEA), BorgWarner (BWA), Autoliv (ALV), Aptiv (APTV), Goodyear (GT) and Gentex (GNTX). Ten additional tests match selected suppliers to relevant inputs.
- Seven materials producers (NUE, STLD, CLF, AA, CENX, FCX, SCCO) are tested against sector peers and related commodities. USO/BNO is an oil fund comparison. The two CPER checks sit outside the 57 primary pairs.

## Reproduce the research

Run from the repository root with Python 3.10 or newer.

```sh
python -m pip install -e '.[dev]'
OPENBLAS_NUM_THREADS=1 python scripts/run_pairs.py
python -m pytest -q
```

The first run downloads the dated snapshot to the ignored data/pairs cache. Use `--offline` for cached runs and `--output` for alternate output directories. Yahoo can revise histories. The [strategy](src/auto_cost_coint/pairs.py) and [runner](scripts/run_pairs.py) are separate from the historical portfolio scripts. This is exploratory research. No orders are submitted.

For the expanded universe, populate the historical cache before running the adaptive study or refreshing paper validation.

```sh
export OPENBLAS_NUM_THREADS=1
python scripts/run_market_map.py
python scripts/run_regime_shortlist.py --offline
python scripts/run_forward_validation.py
```

The last command fetches quotes and updates the CSV files. Add `--offline` to replay a previous local capture. Git ignores the historical cache and local observations in `data/forward_validation/`. The [accepted prices](results/forward_observations.csv) document the published snapshot. Refreshes are manual.
