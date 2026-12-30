# Backtest of the 38 automotive long/short pairs

[Rank all pairs](shortlist.html) · [Ranking CSV](shortlist_ranking.csv) · [Calendar and fill checks](shortlist_runs.csv) · [Trade ledger](shortlist_trades.csv)

From January 2023 through December 24, 2026, **Ford–Autoliv led the 20% cutoff run with +41.97% net in four trades**. **WTI–Brent traded most frequently** with 16 completed trades and +5.27% net, falling to +0.39% at higher costs. **GM–Century Aluminum** earned +33.39% across 18 trades in the faster run and stayed positive across all three refit calendars at higher costs. Each percentage is a simulated cumulative return on an independently funded pair.

## Effect of the trading rules

All three runs use a trailing 252-common-session formation window, an exit at 0.5 standard deviations and a stop at 4. They share the same starting date.

| Rule | Rolling Engle–Granger p | Refit | Entry | Trades | Net positive | Net negative | No trades | Positive at higher costs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Baseline | <10% | 63 sessions | 2.0 | 65 | 9 | 17 | 12 | 8 |
| Relaxed | <20% | 63 sessions | 2.0 | 107 | 17 | 14 | 7 | 14 |
| Faster | <20% | 21 sessions | 1.5 | 226 | 13 | 21 | 4 | 10 |

Lowering the evidence requirement alone added 42 trades. Shortening refits and lowering the entry threshold together added another 119, with four fewer pairs profitable after base costs. The faster variant changes both settings at once.

## 20% cutoff leaders

| Net rank | Pair | Net | Trades | Frequency rank | Net at higher costs | Max drawdown |
|---:|---|---:|---:|---:|---:|---:|
| 1 | Ford / Autoliv | +41.97% | 4 | =6 | +39.83% | −4.36% |
| 2 | Ford / Platinum | +26.76% | 6 | 3 | +24.14% | −7.89% |
| 3 | Autoliv / Southern Copper | +19.25% | 4 | =6 | +16.92% | −9.41% |
| 4 | WTI / Nucor | +12.93% | 2 | =21 | +12.04% | −5.94% |
| 5 | GM / Century Aluminum | +10.46% | 8 | 2 | +6.64% | −27.77% |
| 10 | WTI / Brent | +5.27% | 16 | 1 | +0.39% | −3.74% |
| 11 | Volkswagen / Aptiv | +4.87% | 5 | =4 | +2.79% | −8.70% |
| 38 | Volkswagen / Denso | −17.88% | 5 | =4 | −19.46% | −21.53% |

- **Ford–Autoliv** won all four trades, averaging about one completed trade a year. Shifting the 63-session schedule reduced the base-cost result to +4.20% and +4.63%. The lowest return at higher costs was +2.93%.
- **Ford–Platinum** stayed above +7.55% at higher costs across the three schedules, with six or more trades on each. The faster rule produced 11 trades, but lost 3.43% at higher costs on its weakest schedule.
- **GM–Century Aluminum** traded 17–19 times across the faster calendars. Net ranged from +23.94% to +35.97%, with at least +16.40% at higher costs. Delaying fills by one additional common session gave +20.32% net on the main calendar. Nine of the 18 main-calendar trades closed in 2025. The baseline lost 9.99%.
- **WTI–Brent** was also the fastest pair in the faster run. It completed 26 trades, with +0.73% net at base costs and −6.82% at higher costs. WTI–gasoline lost 6.73% in the relaxed run and 8.19% in the faster run.
- **Steel** showed mixed performance. Hot-rolled coil–WTI produced +1.93% in two trades at 20% and −2.90% in two with faster rules. WTI–Nucor produced +12.93% but one of the two shifted schedules had zero trades. Autoliv–Steel Dynamics earned +7.95% on the main 20% schedule and lost money on a shifted schedule.
- **Volkswagen–Aptiv** lost 6.97% without its best trade in the relaxed run. Kia–Autoliv and NIO–Adient were also negative in the relaxed run and the faster run.

## Calculation and limits

- All 38 pairs are identified in the [market-map shortlist](map_long_short.csv). The original column order fixes the regression direction for this backtest. The two-direction shortlist test and the single-direction rolling trading test use different p-values. Rolling fits only use prices available before the trade window. The shortlist itself used both historical periods, including the 2023–2026 test period.
- The simulation uses daily shared dates without forward-filling. It fits USD log levels, requires a positive beta from 0.2 to 3 and a 2–60 session estimated half-life. It enters at the next common close with fixed, beta-weighted quantities, uses the existing spread exit/stop logic and closes by the end of each refit window. Stocks and funds use adjusted closes. Local listings are translated to USD. Futures use continuous prices. The April 2020 negative WTI price precedes the rolling windows used here.
- Initial gross exposure is 100% of each pair's capital, with idle capital earning zero. Base costs are 10 basis points per dollar of entry and exit turnover plus 2% annualized on marked short equities and funds. Higher costs use 25 basis points and 5%. Borrow, transaction costs and returns are applied separately to each pair. Futures roll execution, margin, actual borrow availability and trading spreads beyond the modeled costs are omitted. International closes may be asynchronous. [CME on futures rolls](https://www.cmegroup.com/education/courses/introduction-to-futures/understanding-futures-expiration-contract-roll) · [SEC on equity shorts](https://www.sec.gov/investor/pubs/regsho.htm)
- FX signals use local units per USD as in the screen. The ledger's `long_quote` and `short_quote` are spread directions. The `a_position` and `b_position` columns show the actual instrument or currency direction, and spot FX P&L uses the reciprocal USD value of the local currency. In a mixed pair both legs can be long or both short in USD terms. FX carry, forwards and funding spreads are omitted. [BIS on currency funding costs](https://www.bis.org/publ/arpdf/ar2025e3.htm)
- Net and frequency ranks are computed within each rule with ties sharing rank. Frequency counts completed trades. Calendar tests shift the refit schedule by one-third and two-thirds of a window. The extra-session fill check uses the main schedule. Calendar runs overlap, and all results are retrospective. The simulation uses market prices and does not measure company-specific procurement savings or risk reduction.

Reproduce from the project root with `OPENBLAS_NUM_THREADS=1 python scripts/run_shortlist.py --offline` using the existing market-map price cache.
