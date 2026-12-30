# Fresh-data paper validation

Initial capture completed December 30, 2026 at 17:24 UTC, before the U.S. equity close. [Frozen protocol](forward_protocol.json) · [Current status](forward_status.csv) · [Accepted prices](forward_observations.csv) · [Quote reconciliation](forward_quote_audit.csv) · [Refits](forward_refits.csv) · [Completed paper trades](forward_trades.csv)

## Pairs in the test

These were the three pairs that stayed positive after higher costs across all three 2025–2026 refit calendars under the adaptive rule. Selection used the existing 38-pair study, before inspecting the new closes.

| Pair | Historical adaptive net | Historical trades | Worst calendar after higher costs |
|---|---:|---:|---:|
| GM / Century Aluminum | +60.08% | 22 | +16.82% |
| WTI / Brent | +12.88% | 11 | +3.66% |
| WTI / RBOB gasoline | +3.10% | 3 | +2.20% |

Each pair has three parallel paper rules. The fixed long rule uses 504 fit sessions for GM/Century Aluminum and 252 for the futures pairs. The fixed short rule uses 126 fit sessions. Both fixed rules use a 63-session daily z-score. The adaptive rule uses the same long fit and daily z-score in normal volatility, then changes to a 126-session fit and 42-session daily z-score in high volatility. The same SPY rule, trading thresholds, simulated next-close fills and two cost schedules remain frozen. Each rule starts with independent capital.

## Initial observations

The [Yahoo Finance daily quotes](forward_observations.csv) added two complete shared dates, December 28 and 29, for each pair and the SPY control. Nineteen overlapping observations per symbol agreed with the prior cache on the reconciled price scale. December 30 was still in progress and was excluded. [NYSE trading hours and holiday calendar](https://www.nyse.com/trade/hours-calendars)

The two new dates form a **bridge check** between the historical cutoff and rule freeze. No rule entered or completed a simulated trade. WTI/Brent with the fixed long window was the only eligible model and finished December 29 at a z-score of −1.20, inside the ±2.00 entry threshold. All three adaptive rules failed the initial rolling eligibility screen in the bridge.

The **prospective sample** starts with the December 30 close as the earliest signal, and December 31 as the earliest modeled fill. At this capture there were no completed prospective observations, fills or trades. The bridge belongs to a separate ledger segment.

## Replay and data handling

On each run, the script retrieves daily prices, ignores the current New York calendar day's bar and preserves the first accepted completed observation for each symbol and date. The stored raw responses and observation archive live under the ignored `data/forward_validation` directory. The report exposes accepted closes and the overlap audit. Adjusted stock and fund prices are reconciled to the archived price scale before appending. The replay uses common dates and stable refit intervals. An open position stays open at the data boundary, and its optional liquidation mark is separate from realized return. Idle paper capital earns zero.

Futures results use Yahoo continuous series for research comparability. They omit actual dated contract execution and rollover. ICE lists December 30 as the final trade date for February 2027 Brent, so marks around this date deserve particular scrutiny before interpreting the futures results as executable. The paper script submits no orders. [ICE Brent contract expiries](https://www.ice.com/products/219/Brent-Crude-Futures/expiry)

Run `OPENBLAS_NUM_THREADS=1 python scripts/run_forward_validation.py` from the project root to capture newly completed sessions and update the ledger. Pass `--offline` to replay the local observation archive.
