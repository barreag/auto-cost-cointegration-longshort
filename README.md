# Auto Input-Cost Cointegration — Long/Short Research

Does cointegration between the commodities that drive vehicle input costs —
and the FX rates of the geographies that build the cars — support a
long/short strategy? This repo tests that question with a strict
walk-forward protocol, baselines, and transaction-cost sensitivity, using
only free [yfinance](https://github.com/ranaroussi/yfinance) daily prices.

**Short answer (2015–2026 sample, details below): cointegration is real in
the energy chain, weak-to-absent elsewhere, and the naive walk-forward
long/short strategy built on it loses money gross of costs.** That negative
result is the finding; the repo is structured so you can see exactly where
it comes from and test better ideas against the same honest harness.

> Research only. Not investment advice. Past (simulated) performance does
> not predict future results. See [Limitations](#limitations) before
> believing any number here.

## Executive summary — in easy words

*This section explains the whole project in plain language. Technical
details, formulas and evidence are in the sections and reports below.*

### The idea, in one analogy

Think of two dogs on a leash, walking in the same direction. Each dog can
wander left or right, but the leash limits how far apart they can get.
**Cointegration** is that leash: two prices that wander on their own, but
whose *difference* keeps coming back to a normal range.

That is stronger than **correlation**. Correlation only says "they often
move in the same direction on the same day". Two prices can be highly
correlated and still drift apart forever — no leash. Cointegration says
there is a leash. A leash needs a real-world reason: for example, gasoline
and heating oil are both made from crude oil in a refinery, so their
prices cannot separate too much for too long. Arbitrage pulls them back.

### What we asked

1. Which auto-industry input costs (steel, aluminum, copper, platinum,
   oil products, and the currencies of car-producing countries) are
   actually tied together by a leash?
2. Can we trade that — buy the cheap one, sell the expensive one, wait
   for the leash to pull them back?
3. If you are a CFO who *buys* these inputs, can any of this make your
   quarterly cost more predictable? We measure that with **VaR95**: "in a
   bad quarter (the worst 5%), how much could costs jump?" Lower is
   calmer. Unhedged, the answer here was about **+14.6% in a bad
   quarter**.

### What we found

- **Only two leashes are real.** Out of all 171 possible pairs, only
  WTI/Brent crude oil and gasoline/heating oil pass every test. Both are
  inside the oil/refining family. Steel vs iron ore, platinum vs
  palladium, oil vs currencies, aluminum vs iron ore: **no leash**,
  even though intuition says there should be one. They share the same
  economic weather, but nothing forces their prices back together.
- **Trading the leash lost money.** The long/short strategy lost about
  **21.5% before costs** in honest out-of-sample testing. Finding a
  leash is not the same as making money from it: the spreads are small,
  they break, and costs eat the rest.
- **Hedging works. Timing the hedge does not.** If a CFO simply locks in
  a fixed share of next quarter's input costs every quarter, bad-quarter
  cost jumps shrink a lot: VaR95 **14.6% → 10.0%** at 50% coverage,
  **→ 5.5%** at 100% coverage. But every "smart timing" rule we tried —
  hedge more when prices look cheap, hedge more when volatility is high
  (including GARCH volatility forecasts) — did **no better** than just
  keeping coverage fixed. Knowing prices look cheap, or that markets are
  nervous, does not tell you costs will rise next quarter.
- **Fancy methods did not beat simple ones.** Options collars (insurance
  that caps cost spikes) mostly buy you the right to benefit when costs
  *fall*; they cut the bad tail less than plain fixed coverage for the
  same expected cost. Optimizing hedge weights for the tail overfit the
  past. GARCH/DCC dynamic weights only tied simple weights.
- **One structural idea did help: spread the decision over time.** If
  the budget is annual, locking in 25% of coverage each quarter over
  four quarters (a "layered ladder") cut annual-budget VaR95 from
  **38.8% to 27.6%**, because the budget price becomes an average of
  four decision dates instead of a bet on one date.

### The conclusion

**Structure beats prediction.** What reliably reduces cost risk is
*how much* you hedge, *with which instruments*, and *over what budget
rhythm* — not *when* you hedge. Cointegration is still useful, but as a
**diagnostic map**, not a trading or timing signal: it tells you which
instruments are truly anchored to your exposure (the oil/refining legs)
and which relationships are illusions (steel/iron ore as a pair).

### What a CFO should do with this

- Pick a fixed coverage level from risk tolerance: bad-quarter jump
  ≤ ~10% → about 50% coverage; ≤ ~6% → near 100%.
- If the budget is set a year ahead, layer the coverage in quarterly
  steps instead of locking everything on one date.
- Hedge with liquid instruments that track the basket (oil, copper,
  aluminum, steel, platinum legs), simple weights are fine.
- Buy options collars only if keeping the benefit of falling costs is
  explicitly worth the premium.
- Do not spend on timing signals for coverage; three families of them
  failed the same fair test here.

### For agents reading this repo

- `conclusion`: structure (coverage level, instruments, layered budget
  rhythm) reduces VaR; prediction/timing rules do not beat fixed
  coverage at equal average coverage or equal expected cost.
- `cointegrated_pairs_tier_a`: RB=F/HO=F, CL=F/BZ=F only (of 171 pairs).
- `quarterly_var95`: unhedged 14.6%, fixed-50 10.0%, fixed-100 5.5%
  (45 quarters, walk-forward, zero carry scenario).
- `annual_budget_var95`: layered-100 27.6% vs fixed-100 38.8%.
- `failed_rules`: z-tier timing, error-correction forecast, realized-vol
  scaling, GARCH-vol scaling, CVaR-optimized weights, all-pairs mining.
- `evidence`: `results/report.md`, `results/cfo_report.md`,
  `results/all_pairs_report.md`, `results/var_frontier_report.md`,
  `results/garch_report.md`. Numbers are relative policy comparisons on
  an illustrative basket with yfinance continuous futures — not tradable
  prices, not a real bill of materials, not investment advice.

## Why auto input costs?

Vehicle should-cost is dominated by a handful of traded inputs: body steel,
aluminum and copper (lightweighting, wiring, EV motors), platinum/palladium
(catalysts), and the energy/petrochemical chain (plastics, resins, synthetic
rubber, plant energy, logistics fuel). Layered on top is FX: the same basket
bought for a plant in Brazil, Mexico, Korea or Europe costs very different
amounts in local currency. If two inputs are cointegrated, their spread is
mean-reverting — useful both as a trading signal *and* as a procurement
signal (when is steel expensive relative to iron ore? when is the imported
basket expensive in BRL terms?).

```mermaid
flowchart LR
    subgraph Chains["Cost chains (yfinance futures)"]
        S["Steel chain<br/>HRC=F · TIO=F"] --> B
        L["Lightweighting / EV<br/>ALI=F · HG=F"] --> B
        P["Catalyst PGM<br/>PL=F · PA=F"] --> B
        E["Energy / petrochemical<br/>CL · BZ · NG · RB · HO"] --> B
    end
    B["Auto input-cost basket<br/>(chain-balanced, 25% each)"]
    FX["Production-geography FX<br/>BRL MXN CAD KRW JPY CNY INR EUR"]
    S --> L1["Layer 1: commodity pairs"]
    L --> L1
    P --> L1
    E --> L1
    FX --> L2["Layer 2: FX pairs"]
    B --> L3["Layer 3: basket vs FX<br/>(+ exploratory Johansen)"]
    L1 --> WF["Walk-forward backtest<br/>252d formation / 63d trade"]
    L2 --> WF
    WF --> R["vs no-trade & long-only baselines<br/>0/5/10/25 bps cost sensitivity"]
```

## Universe

Every ticker was verified against yfinance on 2026-12-27. The pipeline
sample starts 2015-01-01 (aluminum history starts 2014-05-06; a common start
keeps pairs comparable). Full verification: `results/universe_verification.csv`.

| Chain | Ticker | Series | Vehicle-cost proxy |
|---|---|---|---|
| Steel | `HRC=F` | Hot-rolled coil (CME) | Body / structural steel |
| Steel | `TIO=F` | Iron ore 62% Fe | Steel raw-material input |
| Lightweighting/EV | `ALI=F` | Aluminum | Body, wheels, housings |
| Lightweighting/EV | `HG=F` | Copper | Wiring harness, EV motors, charging |
| Catalyst PGM | `PL=F` | Platinum | Catalytic converters |
| Catalyst PGM | `PA=F` | Palladium | Catalytic converters (gasoline) |
| Energy/petrochem | `CL=F` / `BZ=F` | WTI / Brent crude | Plastics, resins, synthetic rubber |
| Energy/petrochem | `NG=F` | Natural gas | Plant energy, chemicals feedstock |
| Energy/petrochem | `RB=F` | RBOB gasoline | Refined-product (crack) leg |
| Energy/petrochem | `HO=F` | Heating oil | Diesel / logistics-fuel proxy |
| FX | `BRL=X MXN=X CAD=X KRW=X JPY=X CNY=X INR=X EURUSD=X` | Production-geography FX | Imported-parts cost in local currency |

**FX sign convention.** All FX series are normalised to *foreign currency
per 1 USD* before logging. `BRL=X` etc. already quote that way (≈5 = 5 BRL
per USD; up = USD stronger). `EURUSD=X` quotes USD per EUR, so it is
inverted. After normalisation, for every FX series: **log-price up =
foreign currency depreciated vs USD**.

**Known gaps (documented, not silently proxied):**

- **Coking coal** — no verified yfinance futures ticker (`HCC=F` returned no
  data). The steel chain is HRC + iron ore only.
- **Rubber** — no verified yfinance ticker (`RU=F`, `RSS=F` returned no
  data). Synthetic rubber is oil-linked, so the energy chain is the stated
  proxy for tires; natural rubber is not modelled.
- **Battery metals** (lithium/nickel/cobalt/graphite) — no clean yfinance
  futures. `LIT` (lithium ETF, verified 2010-07-23…2026-12-24) is Tier-2
  only and is kept **out** of the core screen/backtest; ETFs are never
  silently mixed into the commodity core.

## Method

**Three analysis layers, kept separate:**

1. **Commodity–commodity pairs** within cost chains (13 pairs): steel/iron
   ore, Al/Cu, Pt/Pd, and all energy-chain combinations (WTI/Brent,
   crude/products crack-style, oil/natgas).
2. **FX–FX pairs** among production geographies (9 curated pairs, e.g.
   BRL/MXN, MXN/CAD, KRW/JPY — curated, not all 28 combinations, as a
   multiple-testing control).
3. **Basket vs FX**: a chain-balanced auto input-cost basket (each chain
   25%; per-ticker weights in `results/basket_weights.csv`; illustrative,
   **not** any OEM's actual BOM) tested against each FX rate — the
   "imported-input cost in local currency" question — plus an exploratory
   Johansen test on (HRC, ALI, HG, CL, BRL).

**Screening:** Engle–Granger (`statsmodels.coint`) on log prices, ADF on the
spread, OLS hedge ratio β, OU half-life. Raw p-values are reported with
Benjamini–Hochberg FDR q-values and Bonferroni within each layer, plus the
number of pairs tested — with 30 tests total, a few p < 0.05 are expected by
chance alone.

**Walk-forward backtest (commodity + FX pairs; the basket is analysis-only,
not a tradable leg):**

- Formation 252 trading days → select pairs (EG p < 0.10, 0.2 ≤ β ≤ 3 as a
  degenerate-hedge guard, half-life 2–60 days; max 5 pairs, lowest p first,
  equal capital, inactive capital in cash) → trade the next 63 days → roll.
- α, β, spread mean/std come **only** from formation data. Signal z at *t*
  earns returns from *t+1* (execution lag). Enter |z| ≥ 2, exit |z| ≤ 0.5,
  stop |z| ≥ 4 (after a stop, re-entry is blocked until |z| < 2), forced
  flat at window end.
- Pair weights gross-normalised; portfolio gross exposure ≤ 1.
- Costs: 0/5/10/25 bps × turnover. Baselines over the identical period:
  no-trade (zero) and equal-weight long-only commodity basket (gross).
- A no-lookahead unit test perturbs all future prices and asserts past
  weights/returns are unchanged.

## Results (downloaded 2026-12-27; sample 2015-01-01…2026-12-28 as returned by Yahoo)

Full tables: [`results/report.md`](results/report.md) and `results/*.csv`.

### Screening — where cointegration actually is

| Layer | Pairs tested | Headline |
|---|---|---|
| 1. Commodity | 13 | Energy chain strongly cointegrated: RB/HO p=0.00003, CL/BZ p=0.00010, CL/HO p=0.00019, CL/RB p=0.00036 (all survive FDR); ALI/HG p=0.033 (q=0.039, half-life 87d — slow). **HRC/TIO p=0.126 and PL/PA p=0.530: the two most "textbook" auto pairs are NOT cointegrated in this sample.** |
| 2. FX | 9 | Nothing survives multiple-testing correction. Best raw: KRW/JPY p=0.022 → q=0.199. BRL/MXN p=0.800. |
| 3. Basket vs FX | 8 | Nothing close: best basket/BRL p=0.308, all q=0.864. The USD cost basket and FX do not share a stable long-run anchor here. |
| Johansen (exploratory) | — | Trace test rejects rank 0 at 95% (76.98 > 69.82) but not rank ≤ 1 (45.49 < 47.85): at most one cointegrating vector among steel/Al/Cu/oil/BRL. Exploratory only — variable choice was ours. |

![Top screened pair](results/top_pair_spread.svg)

### Walk-forward backtest — expectancy, cumulative return and Sharpe together

Trade period 2015-12-21…2026-11-05 (2,835 days, 45 windows, 41 with ≥1
selected pair, 122 trades):

| Series | Cumulative | Ann. return | Vol | Sharpe | Max DD | Expectancy/trade | Expectancy/day | Hit rate (trades) |
|---|---|---|---|---|---|---|---|---|
| Strategy 0 bps | **−21.5%** | −2.1% | 4.6% | **−0.45** | −30.3% | **−0.19%** | −0.008% | 45.9% |
| Strategy 5 bps | −24.6% | −2.5% | 4.6% | −0.53 | −32.5% | −0.22% | −0.009% | 45.1% |
| Strategy 10 bps | −27.5% | −2.8% | 4.6% | −0.60 | −34.7% | −0.26% | −0.011% | 41.8% |
| Strategy 25 bps | −35.7% | −3.9% | 4.6% | −0.83 | −40.8% | −0.36% | −0.015% | 39.3% |
| Long-only commodity basket (gross) | +379.0% | +14.9% | 19.7% | +0.80 | −39.8% | — | +0.063% | — |
| No-trade | 0% | 0% | 0% | — | 0% | — | 0% | — |

![Equity curve vs baselines](results/equity_curve.svg)

**Honest verdict.** The strategy loses money *before* costs, so this is not
a transaction-cost story: formation-window cointegration (p < 0.10) does not
persist reliably enough into the next 63 days for z-score mean reversion to
pay. Per-pair attribution (`results/pair_contribution.csv`) shows the
classic pattern — the genuinely cointegrated CL/BZ pair made money (31
trades, +6.3% cumulative contribution, 71% hit rate) while natgas pairs
(NG/HO, NG/RB: −9.3% and −6.5%) and crack spreads that broke in 2021–22
wiped it out. Meanwhile the long-only basket's +379% is mostly commodity
beta over a bull decade at 19.7% vol and −39.8% drawdown — a different risk
animal, not evidence the pairs strategy "should" have worked. No skill is
demonstrated by this specification; anyone iterating from here should treat
beating *zero, gross of costs, out of sample* as the first bar.

## CFO view: quarterly cost VaR95, not trading profit

Reframed 2026-12-27: a CFO does not need the pairs trade to make money;
they need to **predict next-quarter input cost and shrink the variance /
VaR95 of the cost change versus budget**. A market-neutral overlay cannot
do that (v1 overlay correlation with the basket ≈ 0; adding it *raised*
quarterly cost VaR). What hedges cost risk is being long the exposure —
futures or fixed-price supplier contracts. Cointegration's role shrinks to
coverage timing, hedge-instrument (basis) choice, and forecast anchoring.

**Protocol.** Quarterly decision points (252d formation, 63d horizon,
walk-forward, no lookahead; 45 non-overlapping quarters,
2015-12-21…2026-12-11). Net cost change = basket log change
− coverage × hedge log change + coverage × carry. Hedge instruments:
(a) the basket itself (perfect-hedge upper bound) and (b) a realistic
basis hedge — min-variance weights on 6 liquid legs (CL, BZ, HG, ALI, HRC,
PL) re-estimated each quarter on formation data only. Dynamic coverage
tiers from the basket z-score vs its formation window (z < 0 = cheap vs
recent anchor): z ≤ −2 → 100%, −2 < z ≤ −1 → 75%, −1 < z ≤ 0 → 50%,
z > 0 → 25%. Full detail: [`results/cfo_report.md`](results/cfo_report.md).

**Thresholds, trader → CFO:** selection p < 0.10 becomes FDR-surviving
only before a signal may drive coverage; half-life must fit inside the
budget horizon, not 2–60d by habit; symmetric z enter/exit/stop becomes
one-sided coverage tiers (cheap → lock more, expensive → stay floating,
never short your own cost) with the "stop" as a budget-breach escalation
trigger; max-pairs/equal-capital becomes coverage caps, liquidity and
carry; the bps cost grid becomes roll/contango/financing carry scenarios
(0/25/50/100 bps per quarter — unobservable from yfinance, labelled as
scenarios).

| Policy (basis hedge, carry = 0) | Avg coverage | Mean | SD | VaR95 | CVaR95 | Worst qtr |
|---|---|---|---|---|---|---|
| Unhedged | 0% | +1.7% | 8.6% | 14.6% | 18.7% | 24.7% |
| Fixed 50% | 50% | +1.0% | 5.4% | 10.0% | 11.3% | 13.5% |
| Fixed 100% | 100% | +0.2% | 3.5% | 5.5% | 6.7% | 8.2% |
| Fixed = dynamic avg coverage | 39% | +1.1% | 6.1% | 11.1% | 12.8% | 15.8% |
| Dynamic tiers (base) | 39% | +1.0% | 6.5% | 11.2% | 14.4% | 19.1% |

![VaR by policy](results/cfo_var_by_policy.svg)

**Honest verdict.** Hedging works; timing it with this z signal does not
(yet). Dynamic tiers cut VaR95 by 3.4pp vs unhedged, but a fixed policy at
the *same average coverage* cuts 3.5pp — dynamic is +0.1pp *worse* on
VaR95, worse on SD (6.5% vs 6.1%) and CVaR95 (14.4% vs 12.8%). Threshold
variants (aggressive/conservative/shifted-z/energy-z) show the same pattern
and are reported as sensitivity, not a leaderboard. The error-correction
budget forecast also fails to beat a random-walk (zero-change) budget on
accuracy (MAE 7.3% vs 6.4% unhedged); its lower overrun VaR95 (12.6% vs
15.3%) is bought by budgeting ~2.3pp higher on average (bias), i.e.
padding, not prediction. Basis risk is material: fixed-100% VaR95 is 5.5%
with the 6-leg hedge vs 0% for the perfect hedge. In BRL terms (Brazil
plant), unhedged quarterly VaR95 is 17.1% (vs 14.6% USD); dynamic
commodity+FX coverage brings it to 11.6%, vs 13.1% for commodity-only.
Caveat: 45 quarters make VaR95 roughly the 2nd-worst observation —
1–2pp differences are noise; monthly-start overlapping quarters
(unhedged 17.9%, dynamic 11.7%, equal-coverage fixed 11.7%) agree that
timing adds nothing measurable.

## VaR frontier: collars, layered hedge, CVaR weights

Chosen 2026-12-27 after timing signals failed: test payoff-*shape*
strategies on the same CFO protocol (45 quarters, 252/63, walk-forward).
Expected cost (frontier x-axis) is ex ante — mean synthetic premium for
collars, coverage × 25bps carry scenario for linear hedges; realised mean
and downside participation (mean net change in the 19 down quarters) are
reported separately. Full detail:
[`results/var_frontier_report.md`](results/var_frontier_report.md).

![VaR frontier](results/var_frontier.svg)

| Policy | Exp. cost/qtr | VaR95 | CVaR95 | SD | Down-qtr mean |
|---|---|---|---|---|---|
| Unhedged | 0.00% | 14.6% | 18.7% | 8.6% | −5.7% |
| Fixed 50% | 0.13% | 10.1% | 11.4% | 5.4% | −3.5% |
| Collar +5%/−5% (vol ×1.2) | 0.15% | 9.4% | 10.5% | 5.3% | −3.7% |
| Vol-scaled 63d (avg cov 60%) | 0.15% | 9.2% | 11.6% | 5.4% | −3.1% |
| Fixed / layered 100% | 0.25% | 5.8% | 6.9% | 3.5% | −1.3% |
| CVaR weights λ=0.5, cov 100% | 0.25% | 6.4% | 7.6% | 3.8% | −1.5% |
| Collar +10%/−10% (vol ×1.2) | 0.19% | 13.2% | 14.2% | 7.3% | −5.0% |
| Collar +5%/−10% (vol ×1.2) | 1.11% | 10.5% | 11.7% | 6.3% | −4.1% |

**Verdicts.** (1) *Collars:* synthetic Black-Scholes premia (scenarios,
never market prices; European, no skew — commodity upside skew would
price against the buyer). Wide collars barely move VaR95: the CFO retains
the first strike-width of every increase, which is most of the tail, plus
basis risk. Equal-expected-cost fixed coverage beats collar +10/−10 on
VaR95 7.9% vs 13.2%; what the premium buys is downside participation
(−5.0% vs −2.3% down-quarter mean), not tail reduction. Only the tight
+5/−5 collar reaches the frontier, within noise of fixed 50%/vol-scaled.
Protective calls are dominated. (2) *Layered ladder* (25% locked at each
of four decision dates ending at quarter start): vs quarter-start it is
mathematically identical to fixed — same position during the quarter.
Vs a budget set 4 quarters before delivery (n=41 subset) it cuts VaR95
materially (layered 100% 27.6% vs fixed 100% 38.8%, unhedged 38.3%),
because four locks average the budget-to-delivery path a single
quarter-start lock leaves exposed; mean gaps contain rising-sample drift,
not expected saving. (3) *CVaR weights* (Rockafellar–Uryasev LP,
w ≥ 0, Σw ≤ 1.2, shrinkage λ toward OLS): worse than OLS at both λ
(VaR95 6.7%/6.4% vs 5.8%) — tail-optimising ~13 formation tail
observations overfits, as warned. *Vol-scaled coverage* also fails the
equal-average-coverage bar (63d: 9.2% vs 9.0%; 252d: 11.4% vs 9.3%).
Robust frontier: unhedged → fixed 50% → fixed/layered 100%, with
layering's value showing up against annual budgets, not quarterly VaR.

## GARCH: DCC hedge ratio, FHS conditional VaR, coverage scaling

Chosen 2026-12-27: after direction/level prediction failed repeatedly,
test conditional-*volatility* models on the same CFO calendar (45
quarters, 63d horizon, walk-forward; vol models expanding formation,
OLS comparator trailing 252d; common-sample n=36 with formation ≥756d).
GARCH(1,1)/DCC(1,1) implemented in-repo with scipy MLE — the `arch`
package (awesome-quant candidate) was **not** added; stationarity is
enforced by parameter transform and tests include simulated parameter
recovery. Full detail: [`results/garch_report.md`](results/garch_report.md).

![Conditional vol and FHS buffer](results/garch_conditional_vol.svg)

| Policy (cov 100%, carry 0) | SD | VaR95 | CVaR95 | Worst | Turnover L1 |
|---|---|---|---|---|---|
| OLS-252 weights | 3.5% | 5.5% | 6.7% | 8.2% | 0.153 |
| DCC weights raw | 3.7% | 6.0% | 6.3% | 6.4% | 0.249 |
| DCC shrunk λ=0.5 → OLS | 3.5% | 5.5% | 6.3% | 7.3% | 0.161 |
| OLS-expanding (control) | 3.4% | 5.7% | 6.3% | 6.7% | 0.013 |

**Verdicts.** (1) *DCC hedge ratio:* basket GARCH α≈0.047, β≈0.944
(persistence 0.989); DCC a≈0.009, b≈0.983 — correlations move slowly, so
DCC is a smoothed covariance, not a regime switch. Raw DCC VaR95 is
*worse* than OLS (+0.5pp, within noise) with 60% more turnover and one
weight spike (ALI leg 1.81, 2018-03); shrunk DCC matches OLS VaR95 with
better CVaR95/worst-quarter, and edges OLS on the common sample
(5.1% vs 5.3%) — all <1pp, i.e. noise on 45 quarters. No crowning.
(2) *FHS conditional VaR:* buffer differentiates regimes (avg 10.1%
low-vol vs 13.2% high-vol) but is systematically too thin — exceeded
6/45 quarters (13.3% vs 5% nominal, Kupiec p=0.032; 15.0% on 133
monthly-overlap starts), 5 of 6 exceedances in the low-forecast-vol
half: thinnest exactly before calm-to-jump transitions. Static
historical buffer (avg 16.6%) was exceeded 4/45. FHS would need an
explicit conservatism multiplier. Net-of-hedge FHS buffers calibrate
better (cov100: 3/45). (3) *GARCH coverage scaling* fails the
equal-average bar like realized-vol scaling and z-timing before it
(VaR95 10.2% vs 10.0% equal-avg fixed; EWMA-scaled 9.9% vs 9.8%),
despite GARCH winning QLIKE narrowly (1.106 vs EWMA 1.115; EWMA vol
correlation higher, 0.35 vs 0.29). Vol forecasting works; converting it
into coverage timing still does not beat fixed coverage.


## All-pairs exploration (mathematical, exploratory)

Requested 2026-12-27: test **all** potential pairs from the 19 series —
171 unordered pairs, 342 directional Engle-Granger tests — exploring the
mathematical concept beyond correlation. **Correlation is not
cointegration:** correlation is co-movement of *changes*; cointegration is
a stationary linear combination of I(1) *levels* (bounded spread variance,
error-correction). High return correlation is neither necessary nor
sufficient. EG is normalisation-asymmetric, so both directions are run;
the claim criterion is Bonferroni across 342, with FDR q across the 171
min-p values as the exploratory companion. Full detail, math primer, null
calibration and charts: [`results/all_pairs_report.md`](results/all_pairs_report.md).

![Correlation vs cointegration](results/all_pairs_corr_vs_coint.svg)

![All-pairs heatmap](results/all_pairs_heatmap.svg)

**Tiers** (explicit criteria in the report; evidence grade, not
tradability): Tier A = Bonferroni + FDR surviving, half-life 2–90d, sane
betas both directions, subsample persistence. Tier B = raw min-p < 0.05
only. Tier C = rest.

| Pair type | A | B | C | Total |
|---|---|---|---|---|
| Within-chain | 2 | 9 | 2 | 13 |
| Cross-commodity | 0 | 12 | 30 | 42 |
| Commodity-FX | 0 | 20 | 68 | 88 |
| FX-FX | 0 | 7 | 21 | 28 |
| **All** | **2** | **48** | **121** | **171** |

Tier A is exactly two pairs, both within the energy chain: **RB=F/HO=F**
(p = 2.9e-05 / 4.4e-04 both directions, half-life 39d) and **CL=F/BZ=F**
(p = 9.6e-05 / 2.1e-04, half-life 13d). No cross-basket pair survives.
Johansen (symmetric cross-check, top-20) rejects rank 0 for 19/20 — a
consistency check on the same sample, not confirmation.

**Null calibration** (50 reps, 19 independent random walks, matched
length/vol, identical screen): median 11 raw p<0.05 pairs, 0 FDR and 0
Bonferroni survivors — but max 7 FDR and 2/50 reps with a Bonferroni
survivor, purely from mining. Observed (50 raw / 9 FDR / 2 Bonferroni) is
far above the null, so real structure exists; it is just concentrated
where v1 already found it. Positive control (5 injected cointegrated
pairs/rep): detection 5.00/5 raw, 4.98/5 Bonferroni, alongside mean 33.5
raw false flags (0.96 Bonferroni, clustered around single
stationary-looking series).

**Walk-forward mining check** (same v1 engine/rules, candidate set only
changes): all-171 loses less than v1 curated (−4.1% vs −21.5% gross;
−12.6% vs −27.5% at 10 bps) because selecting ~4.7 vs ~2.7 pairs/window
diversifies concentrated losses — expectancy (−0.012%/trade gross) and
Sharpe (−0.05 gross) remain negative. Mining more pairs did not find an
edge. **No pair is promoted to tradable on this in-sample screen.**

## How to run

```bash
git clone <this-repo> && cd auto-cost-cointegration-longshort
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest -q          # 29 tests: synthetic cointegrated pair,
                                        # independent random walks, half-life,
                                        # BH-FDR, no-lookahead (v1 + CFO +
                                        # all-pairs + VaR frontier + GARCH)
.venv/bin/python scripts/run_pipeline.py   # downloads to gitignored data/,
                                           # writes results/*.csv, report.md, charts
.venv/bin/python scripts/run_cfo.py        # CFO quarterly VaR95 evaluation,
                                           # writes results/cfo_*
.venv/bin/python scripts/run_var_frontier.py  # collars / layered / CVaR
                                           # weights VaR frontier,
                                           # writes results/var_frontier_*
.venv/bin/python scripts/run_garch.py       # DCC hedge ratio / FHS VaR /
                                           # coverage scaling, writes
                                           # results/garch_*
.venv/bin/python scripts/run_all_pairs.py  # EXPLORATORY all-171-pairs screen,
                                           # null sim + walk-forward (~4 min),
                                           # writes results/all_pairs_*
```

Options: `--start 2015-01-01 --end 2026-12-28` (defaults shown). Raw Yahoo
data is cached under `data/` and never committed.

## Limitations

- **yfinance continuous front-month futures are not tradable instruments.**
  Roll gaps, unknown back-adjustment, and contract switches are baked into
  the series. The April-2020 negative WTI print (−37.63 on 2020-04-20) is
  handled explicitly (masked, never forward-filled across), but subtler
  roll effects remain everywhere.
- **Futures margin, roll costs, financing, and borrow are not modelled.**
  FX legs (spot) and futures legs have different real tradability/costs; the
  0–25 bps grid is a sensitivity device, not a claim about achievable fills.
- **Multiple testing / data mining.** 30 screened relationships plus a
  walk-forward that re-screens every quarter. FDR/Bonferroni are reported,
  but the universe, chains, thresholds (p<0.10, z=2/0.5/4, 252/63) are
  researcher choices; other choices would give other numbers.
- **Survivorship/liquidity.** Tickers that exist on Yahoo today, front-month
  liquidity assumed; HRC and TIO are far less liquid than CL/HG in reality.
- **Calendar alignment** forward-fills up to 5 days for holiday mismatch;
  stale prices on filled days slightly inflate observation counts.
- **The basket is illustrative**, chain-balanced by construction — not a
  vehicle BOM, not GM's or any OEM's cost structure.
- Past simulated performance does not predict future results. Research
  only, not investment advice.

## Roadmap

- Johansen baskets as tradable multivariate spreads (with rank-selection
  discipline), Kalman-filter dynamic hedge ratios.
- Contract-level futures data with explicit roll modelling; margin-aware
  position sizing; volatility-targeted pair weights.
- CFO framing v2: coverage timing signals that beat equal-coverage fixed
  (v1 z-tiers do not), intra-quarter rebalancing, hedge-accounting
  effectiveness, plant-currency baskets beyond BRL.
- CI (GitHub Actions) once workflow permissions are in place; the repo
  intentionally ships without `.github/workflows/` for now.

## Layout

```
src/auto_cost_coint/   universe · data · cointegration · basket · backtest · metrics · cfo · all_pairs · var_frontier · garch
scripts/run_pipeline.py · run_cfo.py · run_all_pairs.py · run_var_frontier.py · run_garch.py
tests/                 synthetic-pair + CFO + all-pairs + VaR-frontier + GARCH tests
results/               screening, metrics, trades, charts, report.md, cfo_*, all_pairs_*, var_frontier_*, garch_* (derived only)
data/                  gitignored yfinance cache
```

MIT licensed.
