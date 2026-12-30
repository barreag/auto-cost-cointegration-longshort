# Four long/short pairs | Can more trades earn more after costs?

[Compare the rules interactively](tuning.html) · [Later results](tuning_evaluation.csv) · [Trade ledger](tuning_trades.csv) · [Daily equity](tuning_equity.csv) · [Robustness checks](tuning_checks.csv) · [Training grid](tuning_training.csv)

**Lear versus copper futures is the strongest lead for paper trading.** The selected rule improved both net profit and completed trades on all three refit schedules. The improvement depends heavily on 2026. Lear versus the CPER copper fund merits a separate test of a simpler rule. Both have the same Lear exposure and related copper exposure, so their profits cannot be added as independent returns.

## Main comparison

January 2023 through December 24, 2026, on the original calendar. Figures are compounded returns over almost four years. Gross exposure starts at 100% of each pair's own capital. There is no interest on idle cash. High cost means 25 basis points per unit traded and 5% annual borrow for short stocks and funds. The base case uses 10 bp and 2%. Drawdown is measured from daily net equity peaks.

| Pair | Trades, original → selected | Net, original → selected | Selected high cost | Selected drawdown | Selected net excluding best trade |
|---|---:|---:|---:|---:|---:|
| LEA / HG copper | 3 → 6 | +10.53% → +25.31% | +22.61% | −4.51% | +14.46% |
| LEA / CPER | 4 → 9 | +16.16% → +13.18% | +9.40% | −5.20% | +3.75% |
| WTI / Brent | 15 → 18 | +4.59% → +5.66% | +0.15% | −3.47% | +2.32% |
| MGA / BWA | 2 → 0 | +7.54% → 0% | 0% | 0% | No trades |

**What changed.** The original settings were 252 trading sessions of history, a 63-session refit interval, entry at a spread deviation of 2, exit at 0.5 and an Engle–Granger p-value below 0.10. The 4-standard-deviation stop and next-common-close fills stayed fixed.

| Pair | History | Refit | Entry | Exit | p cutoff | Training median trades, original → selected | Training median net, original → selected |
|---|---:|---:|---:|---:|---:|---:|---:|
| LEA / HG | 252 | 63 | 1.5 | 0.5 | 0.20 | 11 → 21 | 25.31% → 40.24% |
| LEA / CPER | 252 | 21 | 1.5 | 0.5 | 0.20 | 9 → 28 | 15.20% → 52.01% |
| WTI / Brent | 252 | 21 | 2 | 0.5 | 0.10 | 13 → 19 | 0.42% → 6.39% |
| MGA / BWA | 126 | 63 | 2 | 1 | 0.10 | 10 → 15 | 0.43% → 6.58% |

## What drove the results

- **Lear / copper futures.** Entering at 1.5 instead of 2 with the original filter produced five trades and +23.24%. Relaxing the filter alone produced four trades and +13.09%. Together they yielded six trades and +25.31%. This accepts weaker statistical evidence for a relationship. Five trades won. Five entries clustered in July–October 2026 and there were none in 2024–2025. Time in the market rose from 8.3% to 14.7%. The result includes more exposure, with average net return per trade rising from 3.47% to 3.89%. The last trade closed at the sample boundary.
- **Lear / copper fund.** The selected monthly refit increased activity but six of nine trades ended at scheduled resets. An exploratory alternative changed only entry to 1.5 and kept the original quarterly refit and 0.10 cutoff. This gave five trades, +25.81% net and +22.94% under high costs. On the other two calendars the same alternative earned +2.21% and +14.35% with three and four trades. Its net return and count beat the corresponding original rules on all three calendars. This comparison was added after seeing the study results. Treat it as a new hypothesis.
- **WTI / Brent.** A 21-session refit added three trades. Eleven of 18 were scheduled liquidations, up from six of 15. The higher trade count partly reflects forced exits. The net improvement reversed on the other two calendars. On the primary calendar higher costs left only +0.15% before explicit contract rolls. The first three years of selected entries together lost 1.84% net. Earlier entry at 1.5 alone yielded +1.12% and lost 3.91% under high costs.
- **Magna / BorgWarner.** No windows qualified on the selected primary schedule. The simpler 1.5 entry produced three trades and +11.28%, but both shifted calendars produced zero trades. The data do not support relying on this pair for regular opportunities.

## Schedule and execution checks

Each shifted schedule starts with a shorter first window. Then it refits at its regular interval. For 63-session rules the offsets are 21 and 42 sessions. For 21-session rules they are 7 and 14. The table shows **selected** net returns. The last two columns independently alter execution or sizing on the primary calendar.

| Pair | Primary | Shift ⅓ | Shift ⅔ | One more session to fill | Equal dollar legs |
|---|---:|---:|---:|---:|---:|
| LEA / HG | +25.31% | +5.24% | +13.98% | +16.84% | +21.36% |
| LEA / CPER | +13.18% | +18.65% | +2.03% | +8.73% | +14.82% |
| WTI / Brent | +5.66% | +5.57% | +8.57% | +2.11% | +6.30% |
| MGA / BWA | 0% | +2.54% | +4.13% | 0% | 0% |

A separate historical check used 2010–2014 observations with a 252-session warmup and positive reported volume on both legs. The selected Lear/HG rule earned +12.60% in 13 trades versus the original +5.85% in eight, with a −12.85% drawdown. The selected oil and supplier-peer rules lost 0.49% and 4.52%, respectively. CPER's shorter, thinly traded early record yielded no trades. This is an earlier-period sensitivity test using later-selected parameters. It is not a forward validation.

## Selection, limitations and implementation

1. The 48 configurations cross history of 126 or 252 sessions, refits every 21 or 63, entry of 1.5, 1.75 or 2, exit of 0.5 or 1, and p cutoff of 0.10 or 0.20. Each pair is screened in the original regression direction. Each fit sees only preceding observations. Positions close at window boundaries and never cross the 2023 split.
2. For 2016–2022 only, take the median across three schedules separately for each measure. Require at least eight median trades, more trades and higher net return than the original medians, and positive median high-cost return. Among qualifying rules maximize median high-cost return, breaking ties by median net. Fall back to the original if none qualify. These thresholds are research choices.
3. Freeze the selected settings before scoring 2023 onward. The four pairs themselves were selected in earlier research that saw this period. The later observations are separate for parameter choice but are not an untouched validation sample. Changes to individual settings, old data and shifted schedules are diagnostics. They share price histories and are not independent experiments.
4. The default hedge uses the fitted log-price coefficient to size the two legs. It allows directional exposure. The equal-dollar check fixes both legs at 50% and retains the same signals. The delayed check moves entry and signal-driven exit one extra common session, clips exits at the scheduled liquidation and skips fills with no holding period. The ledger reports common trading sessions held in the days field.
5. Stock and fund prices are adjusted closes from Yahoo Finance. Continuous futures closes omit actual expiry and roll execution, margin and financing. Fixed borrow scenarios do not establish availability. See [CME on expiration and rolls](https://www.cmegroup.com/education/courses/introduction-to-futures/understanding-futures-expiration-contract-roll.hideSubnav.educationIframe.html?hideAddThisExt=y&hideFooter=y&hideHeader=y&hideRightRail=y) and [the SEC on short sales](https://www.investor.gov/introduction-investing/general-resources/news-alerts/alerts-bulletins/investor-bulletins-51).

For a prospective check, freeze the selected LEA/HG rule and the entry-only LEA/CPER alternative. Record the bid, ask, borrowing quote and dated contract at each signal. Track time in the market, non-overlapping opportunities, net return and drawdown against the originals. Do not count simultaneous Lear signals as diversified trades. The software does not submit orders.

Run `OPENBLAS_NUM_THREADS=1 python scripts/run_tuning.py` from the repository root after installing the project. Add `--offline` for previously cached data. Use `--output` to direct generated CSV and HTML files to another folder. This report describes the December 2026 snapshot. Returns in CSVs are decimals. The ledger and equity files cover the primary schedule. The [selection engine](../src/auto_cost_coint/tuning.py) uses the existing [trade and signal rules](../src/auto_cost_coint/pairs.py).
