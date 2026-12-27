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

## How to run

```bash
git clone <this-repo> && cd auto-cost-cointegration-longshort
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest -q          # 5 tests: synthetic cointegrated pair,
                                        # independent random walks, half-life,
                                        # BH-FDR, no-lookahead
.venv/bin/python scripts/run_pipeline.py   # downloads to gitignored data/,
                                           # writes results/*.csv, report.md, charts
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
- Procurement-signal framing: spread z-scores as should-cost timing
  indicators rather than trades, evaluated on forecast accuracy.
- CI (GitHub Actions) once workflow permissions are in place; the repo
  intentionally ships without `.github/workflows/` for now.

## Layout

```
src/auto_cost_coint/   universe · data · cointegration · basket · backtest · metrics
scripts/run_pipeline.py
tests/                 synthetic-pair + no-lookahead tests
results/               screening, metrics, trades, charts, report.md (derived only)
data/                  gitignored yfinance cache
```

MIT licensed.
