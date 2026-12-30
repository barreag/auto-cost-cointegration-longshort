# Lear, copper and the listed automotive supply chain

**Research note · December 30, 2026 · Prices through December 24**

[Interactive market map](market_map.html) · [OEM × supplier explorer](oem_suppliers.html) · [Four printable heat maps](oem_suppliers.pdf) · [Pair counts and leaders by market](map_groups.csv)

## Where copper matters to Lear

**Copper is a major physical input to Lear's electrical business. Contract terms cushion much of the price exposure.** The data support monitoring copper, customer production and reimbursement timing together. They do not establish a direct relationship between rising copper prices and falling Lear shares.

- **Purchasing scale.** In its [Q2 2025 earnings call, page 7](https://ir.lear.com/static-files/f4e15697-c21b-483d-9d06-1437c7c6c42e#page=7), management put annual copper purchases near 200 million pounds, roughly 90,700 metric tons. It described index and scrap recovery arrangements intended to offset about 90% of copper exposure. This volume estimate is dated and can change with production.
- **What Lear buys.** The [2025 Form 10-K, Raw Materials, Item 7A and Note 13](https://www.sec.gov/Archives/edgar/data/842162/000084216226000011/lear-20251231.htm) identifies copper, steel and leather as primary commodity risks. Most copper comes in wire and cable for harnesses. Copper also appears in connection and power distribution products. E-Systems generated $5.98bn of $23.26bn external sales, about 25.7%. Seating generated the remaining 74.3%. The segment sales mix is not a copper cost share.
- **Contract coverage.** The 10-K reported approximately 87% of purchases under price indices. The [October 3, 2026 Form 10-Q, Item 3](https://www.sec.gov/Archives/edgar/data/842162/000084216226000092/lear-20261003.htm) updated that share to about 88%. This percentage measures purchase coverage. The earlier 90% estimate includes scrap recovery and measures intended economic protection. The figures overlap and must not be added.
- **Timing.** On the [Q1 2026 call, page 13](https://ir.lear.com/static-files/4affb292-49de-4df4-a912-defbc9a08c7e#page=13), management described an inventory revaluation benefit that exceeded the quarter's negative copper price and recovery timing effects. Price resets can lag. A temporary increase in working capital or cost of sales can reverse later.

### An estimate of scale, not a disclosed copper bill

The [IMF's 2025 world copper benchmark via FRED](https://fred.stlouisfed.org/series/PCOPPUSDA) averaged $9,946.88 per metric ton, equivalent to about $4.51 per pound. Applying that benchmark to management's volume estimate gives about **$902 million of metal value**, roughly **4.1% of $21.75 billion consolidated cost of sales** in the 2025 10-K. The benchmark omits wire fabrication, contract basis, product mix and inventory timing. Lear does not break out a comparable audited copper expense in the cited disclosures.

A sustained $0.50/lb price increase at that volume implies $100m of incremental annual purchases before offsets. If the intended 90% recovery applied fully and immediately, the remaining annual effect would be about $10m before other changes. That illustration is not a profit forecast. The 88% index statistic alone cannot determine the effect on margins.

## What the stock data say

On the same 3,009 common return observations, the Lear/copper correlation falls from +0.226 to +0.087 after removing SPY and to +0.061 after also removing GM and Ford from both return series. A partial correlation of +0.061 corresponds to about 0.37% shared residual variation. In the daily regression controlling for all three, a 1% copper move was associated with a contemporaneous +0.061% Lear move, with a 95% HAC interval of +0.022% to +0.099%. These are associations. The controls can also absorb genuine common economic effects.

| Lear versus | Daily | Weekly | Daily after SPY, GM and Ford | Pair p | Pair p since 2023 |
|---|---:|---:|---:|---:|---:|
| Copper futures | .226 | .312 | .061 | .215 | 1.000 |
| CPER copper fund | .285 | .334 | .069 | .238 | .989 |

The full-history Lear level also failed the individual unit-root diagnostic for a conventional cointegration model. Treat the [earlier short-window profits](tuning_report.md) as conditional historical observations. They do not show that Lear and copper have a permanent equilibrium. Both Lear trades share much of the same economic exposure.

### Customer concentration is a stronger starting point for understanding the stock

The 2025 10-K lists five customers accounting for about 63% of sales in total, using rounded shares. The table pairs that specific year of customer disclosures with historical return associations. The broader heat map includes companies regardless of whether a contract is documented.

| Lear customer | 2025 sales share | Daily correlation, available history | Daily since 2023 | Pair p, available history |
|---|---:|---:|---:|---:|
| General Motors | 22% | .663 | .534 | .464 |
| Ford | 12% | .618 | .515 | .291 |
| Mercedes-Benz | 10% | .591 | .441 | .295 |
| Volkswagen | 10% | .509 | .414 | .092 |
| Stellantis | 9% | .569 | .496 | .609 |

GM/Lear remained at .481 after removing SPY. Track North American builds, platform launches, production stoppages, currency mix, E-Systems margins and copper recovery lags separately. A high customer correlation can reflect a shared auto cycle without giving a reliable spread trade.

## The broader market

The screen contains 26 vehicle manufacturers, 19 suppliers, 11 commodity futures, 10 FX rates, seven metals producers and three commodity funds. SPY is an additional control. This covers every unordered combination in the [defined universe](map_universe.csv), including OEM/OEM, supplier/supplier, commodity/commodity, FX/FX and all 15 cross-group combinations. It is a selected listed universe with available price histories, not a census of global manufacturers, private suppliers or delisted firms.

| Question | Result |
|---|---|
| Which OEM and supplier moved together most? | BMW/Continental, daily correlation .711. On dates with SPY, correlation was .711 in USD and .691 in local quotes. Pair p was .414. |
| Which led since 2023? | Subaru/Denso at .672 daily and .637 weekly. Pair p was .473. |
| Which had the lowest full-history OEM/supplier pair p? | Honda/Autoliv at .00121. In the period since 2023 it rose to .322. |
| Which OEM/supplier relationship repeated? | Volkswagen/Aptiv alone passed nominal pair p below .05 in both disjoint periods among 396 eligible pairs. The p-values were .039 and .018. Corresponding global q-values were .497 and .807. |
| Which other relationships deserve scrutiny? | GM/copper and GM/CPER also met the nominal test in both periods. They are related tests of the same metal. WTI/Brent correlated .898 but its pair p rose from .00030 over the full available record to .110 since 2023. EUR/SEK correlation was .766 with pair p .614. |

Across 2,850 pairs, 228 had pair p below .05 on available histories, including 20 OEM/supplier pairs. Since 2023 the counts were 157 and 26. **No pair cleared a 5% global false discovery rate or Bonferroni threshold in either panel.** The best full-history global q was .098. Of 2,485 pairs with enough observations in both disjoint periods, [19 repeated nominally](map_repeat.csv). Some changed slope sign or had weak unit-root diagnostics. Even independent uniform tests on 396 OEM/supplier pairs would produce roughly one double hit by chance at .05 × .05. Actual tests are dependent. Volkswagen/Aptiv is a research lead only.

The wider test family and use of common observed dates without forward fills differ from the [older 19-series study](all_pairs_report.md). Those earlier significance labels should not be transferred to this screen. No new net profitability or trading frequency claim is made from these heat maps.

## Relaxing the threshold for investigation

**Use 20% for discovery and keep the 5% results visible.** The [threshold comparison](map_thresholds.csv) distinguishes three questions. Does a pair pass in one period? Does the result repeat in a different period? Does the fitted spread give opposite positions in the two instruments?

The [109 repeated pairs](map_watchlist.csv) meet the 20% pair cutoff separately in 2015–2022 and 2023–December 24, 2026. The [38 long/short candidates](map_long_short.csv) also have positive fitted slopes in both periods and pass using one common regression direction. Of the 2,485 pairs with at least 500 common prices in each period, 396 combine an OEM with a supplier.

| Pair p cutoff | Repeat in both periods | Positive slopes in both | Also pass in the same direction | OEM × supplier within last column |
|---|---:|---:|---:|---:|
| 5% | 19 | 9 | 4 | 1 |
| 10% | 37 | 14 | 9 | 1 |
| 20% | 109 | 52 | 38 | 5 |

The last two columns require the same dependent variable in both periods. For each direction take the worse of the two p-values, then double the smaller of those two results and cap at one. This score, `same_direction_p`, is a screening rule. It does not provide a joint significance test. A positive slope permits a long leg and a short leg but says little about the stability of their sizes.

### The five OEM × supplier leads

| Pair | Daily correlation through 2022 | Daily correlation since 2023 | Same-direction cutoff needed | Recent slope / earlier slope, first symbol on second |
|---|---:|---:|---:|---:|
| Volkswagen / Aptiv | .534 | .374 | 4.93% | .80 |
| Kia / Autoliv | .155 | .071 | 12.71% | 1.05 |
| Ford / Autoliv | .602 | .495 | 17.45% | .68 |
| Volkswagen / Denso | .242 | .199 | 18.14% | .75 |
| NIO / Adient | .279 | .249 | 19.67% | .48 |

Volkswagen/Aptiv merits the first repeatability check. Ford/Autoliv has the highest recent daily correlation among these five, although its fitted slope fell by about a third. The [16 OEM/supplier repeats](oem_watchlist.csv) before checking slope and direction are close to the 15.84 expected under a simplified independent uniform null (396 × .20²). The two-direction correction, dependence between assets and integration properties limit that comparison. The count alone offers little evidence of an edge.

**Across the whole market**, WTI/gasoline, GM/copper futures, GM/CPER and Volkswagen/Aptiv meet the 5% same-direction rule with positive slopes. Both GM entries refer to copper. WTI/Brent enters at 10.97% and has daily correlations of .889 and .934 with a slope ratio of .94. Of the [original four](tuning_report.md), only WTI/Brent clears this 20% screen. Its earlier 18-trade simulation earned 5.66% after base costs and only 0.15% under the high-cost assumptions. The Lear pairs and Magna/BorgWarner fail the two-period rule. A rolling trading window can behave differently from these long periods.

**Multiple comparisons still matter.** At global q cutoffs of 5%, 10% and 20%, the full panel yields 0, 2 and 9 pairs. The recent panel yields 0, 0 and 1. The recent exception, Tesla/natural gas, has a unit-root warning on gas. No OEM/supplier combination passes even the 20% global cutoff in either panel. The heat maps let you highlight individual-period pair p or global q separately from the two-period counts above.

Before using a candidate, measure walk-forward net returns, completed trades, drawdown and sensitivity to borrow, slippage and roll costs. Both historical periods have informed selection. Reserve fresh observations for validation.

## Reading the results

- **Return correlation** measures contemporaneous co-movement of log changes. Daily pairs use shared dates before differencing, so holiday gaps can span several sessions. Weekly changes use each series' last available observation in the Friday-ending week. Asynchronous closes can depress daily correlations. Weekly results provide a cross-check.
- **Cointegration** asks whether a fitted combination of log levels appears stationary. Both directional Engle–Granger tests include a constant with AIC lag selection. Pair p is twice the smaller p-value, capped at one. It accounts for the two directions. Global q applies Benjamini–Hochberg to pair p-values across each panel. Bonferroni uses the same panel size. A lower p is stronger evidence against the null, not an estimate of trading success. The two main panels overlap and are not independent replications.
- **Diagnostics.** Each series is checked on its available history using ADF on levels and first differences. The I(1) flag requires level p ≥ .05 and difference p < .05. This is a warning screen, not proof of integration order. For a specific pair with different listing dates, retest on its exact common history. Negative slopes can imply a same-direction exposure rather than a conventional long/short trade.
- **Data scope.** Daily Yahoo Finance observations through December 24, 2026, starting in 2015 or at later inception. Stellantis and Lucid use post-combination histories. Domestic and overseas listings can span other reorganizations. Stocks and funds use adjusted closes with reported positive volume. Futures and FX use closes. Nonpositive prices, including the negative WTI observation, are omitted before logging. Continuous futures have roll discontinuities. Spot FX is expressed in local units per USD, with EUR inverted. Non-USD stocks are translated at same-date FX, which can create a mechanical relationship with that FX leg. The local-quote comparison keeps USD-listed ADRs in USD.
- **Additional controls.** OEM/supplier controls compare USD, original quote and SPY-residual correlation on the same dates. Lear regressions use common dates for both metal and controls, with HAC intervals using five daily or two weekly lags. The regression slopes are stock-return sensitivities, not manufacturing cost sensitivities.
- **Periods.** Full available histories use 980–3,118 shared prices depending on the market calendars. The 2023 onward panel provides a comparable recent window. The disjoint 2015–2022 check requires at least 500 common observations. All pair files report exact endpoints and counts.

## Data and reproducibility

[Full panel](map_history.csv) · [Since 2023](map_recent.csv) · [Through 2022](map_early.csv) · [OEM controls](map_oem_controls_history.csv) · [Recent OEM controls](map_oem_controls_recent.csv) · [Lear sensitivities](map_lear_history.csv) · [Recent sensitivities](map_lear_recent.csv) · [Unit roots](map_roots_history.csv) · [Recent unit roots](map_roots_recent.csv)

Run `OPENBLAS_NUM_THREADS=1 python scripts/run_market_map.py` from the repository root. Add `--offline` for a populated price cache. Run `python scripts/build_market_map.py` to regenerate the maps from the exported CSVs alone. Use `node tests/check_market_map.js` for the interactive control checks.
