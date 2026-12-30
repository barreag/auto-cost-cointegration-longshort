# All-pairs cointegration exploration — mathematical, EXPLORATORY

Sample: 2015-01-01 .. 2026-12-28 (cached yfinance closes, FX normalised foreign-per-USD, EUR inverted — same conventions as v1). 19 series, 171 unordered pairs, 342 directional Engle-Granger tests. **Nothing in this report promotes a pair to tradable**: it is an in-sample screen with a simulated null, designed to show what exhaustive testing does to evidence.

## Math primer: correlation is not cointegration

- **Correlation** measures co-movement of *changes* (daily returns). It says nothing about whether price *levels* can drift arbitrarily far apart.
- A series is **I(1)** if shocks are permanent (random-walk-like): the variance of its level grows with horizon. Two I(1) series are **cointegrated** iff a linear combination of them is **I(0)** (stationary): the spread's variance is bounded however far ahead you look. Equivalently (Granger representation), there is an **error-correction** mechanism pulling changes back toward the spread's mean.
- Hence high return correlation is **neither necessary nor sufficient**: correlated random walks co-move daily while their spread wanders without bound; a slowly error-correcting pair can be cointegrated with modest daily correlation.
- **Engle-Granger** regresses logY on logX and ADF-tests the residuals with MacKinnon p-values. It is **normalisation-asymmetric** (Y-on-X ≠ X-on-Y), so both directions are run and the family size is 342. The primary claim criterion is Bonferroni across 342; FDR q across the 171 min-p values is the exploratory companion and does not price the direction choice.
- **Variance ratio** (63d): Var(spread Δ63d)/(63·Var Δ1d). Random-walk spread ⇒ ≈1; stationary spread ⇒ falls toward 0.

![Correlation vs cointegration](all_pairs_corr_vs_coint.svg)

![Heatmap](all_pairs_heatmap.svg)

## Tier classification (explicit criteria)

**Tier A** — Bonferroni-342 p<0.05 AND FDR q<0.05 AND primary half-life 2–90d AND both directional betas in [0.2, 3] (degenerate-hedge guard) AND subsample persistence (min-p<0.10 in both halves; beta same sign, within ×2 across halves). **Tier B** — raw min-p<0.05, fails ≥1 Tier A criterion. **Tier C** — rest. Tiers grade statistical evidence, not tradability or net profitability.

| pair type       |   A |   B |   C |   All |
|:----------------|----:|----:|----:|------:|
| Commodity-FX    |   0 |  20 |  68 |    88 |
| Cross-commodity |   0 |  12 |  30 |    42 |
| FX-FX           |   0 |   7 |  21 |    28 |
| Within-chain    |   2 |   9 |   2 |    13 |
| All             |   2 |  48 | 121 |   171 |

## Top 15 pairs by min directional p

| y     | x     | pair_type       |   eg_p_yx |   eg_p_xy |   eg_q_fdr_171_minp |   eg_p_bonferroni_342 |   beta_yx |   beta_xy |   half_life_primary_days |   return_corr |   eg_p_min_first_half |   eg_p_min_second_half |   johansen_reject_rank0_95 | tier   |
|:------|:------|:----------------|----------:|----------:|--------------------:|----------------------:|----------:|----------:|-------------------------:|--------------:|----------------------:|-----------------------:|---------------------------:|:-------|
| RB=F  | HO=F  | within_chain    | 2.919e-05 | 0.0004388 |            0.004992 |              0.009984 |    0.8114 |    1.066  |                    39.36 |       0.6605  |             0.00116   |               0.04348  |                          1 | A      |
| CL=F  | BZ=F  | within_chain    | 9.589e-05 | 0.0002132 |            0.008198 |              0.03279  |    1.032  |    0.9496 |                    13.37 |       0.8976  |             0.001081  |               0.0126   |                          1 | A      |
| CL=F  | HO=F  | within_chain    | 0.0001916 | 0.002058  |            0.01092  |              0.06552  |    0.7938 |    1.118  |                    32.18 |       0.7397  |             9.479e-05 |               0.1575   |                          1 | B      |
| CL=F  | RB=F  | within_chain    | 0.0003553 | 0.0003321 |            0.01362  |              0.1136   |    0.9241 |    0.9892 |                    21.56 |       0.7014  |             0.006217  |               0.003371 |                          1 | B      |
| CAD   | JPY   | fx_fx           | 0.0004289 | 0.1743    |            0.01362  |              0.1467   |    0.17   |    2.267  |                    59.74 |       0.1823  |             0.01047   |               0.003714 |                          1 | B      |
| ALI=F | RB=F  | cross_commodity | 0.007171  | 0.000478  |            0.01362  |              0.1635   |    0.5149 |    1.155  |                    60.45 |       0.1722  |             0.005995  |               0.1498   |                          1 | B      |
| ALI=F | CL=F  | cross_commodity | 0.02249   | 0.001458  |            0.03319  |              0.4986   |    0.5399 |    1.129  |                    48.69 |       0.1805  |             0.002541  |               0.1375   |                          1 | B      |
| CAD   | INR   | fx_fx           | 0.001553  | 0.2855    |            0.03319  |              0.531    |    0.2252 |    1.941  |                    62.53 |       0.2681  |             0.006398  |               0.07845  |                          1 | B      |
| BZ=F  | RB=F  | within_chain    | 0.004971  | 0.002032  |            0.0386   |              0.6949   |    0.8813 |    1.025  |                    30.7  |       0.7251  |             0.01695   |               0.01401  |                          1 | B      |
| HRC=F | CL=F  | cross_commodity | 0.0271    | 0.003764  |            0.05961  |              1        |    0.8304 |    0.5408 |                    66.98 |       0.0171  |             0.01777   |               0.09917  |                          1 | B      |
| CAD   | KRW   | fx_fx           | 0.003835  | 0.1513    |            0.05961  |              1        |    0.3087 |    1.748  |                    60.77 |       0.4695  |             0.0009949 |               0.2773   |                          1 | B      |
| CL=F  | NG=F  | within_chain    | 0.005959  | 0.009903  |            0.08491  |              1        |    0.4791 |    0.5719 |                    74.36 |       0.08446 |             0.003677  |               0.08048  |                          1 | B      |
| NG=F  | RB=F  | within_chain    | 0.01682   | 0.007703  |            0.09325  |              1        |    0.5044 |    0.4537 |                    97.32 |       0.09316 |             0.004119  |               0.07251  |                          1 | B      |
| HRC=F | ALI=F | cross_commodity | 0.008006  | 0.11      |            0.09325  |              1        |    1.362  |    0.4256 |                   143.8  |       0.04049 |             0.4293    |               0.2191   |                          0 | B      |
| BZ=F  | HO=F  | within_chain    | 0.00818   | 0.02759   |            0.09325  |              1        |    0.7731 |    1.182  |                    39.64 |       0.789   |             0.001196  |               0.1583   |                          1 | B      |

Johansen (symmetric, top-20 by min-p) is in the CSV: 19/20 reject rank 0 at 95%. Johansen agreeing with EG is weaker evidence than it looks — both test the same sample's low-frequency comovement, and 6/20 also reject rank ≤1, i.e. the bivariate system looks closer to stationary than a clean one-cointegrating-vector story; treat as a consistency check, not confirmation.

## Null calibration: what pure mining finds

50 replications of 19 independent driftless random walks (matched length and per-series volatility), identical screen. There is no cointegration in the null by construction — every discovery is false.

| statistic              |   null_p05 |   null_median |   null_p95 |   observed |
|:-----------------------|-----------:|--------------:|-----------:|-----------:|
| n_pairs_minp_lt_005    |          3 |            11 |      28.55 |         50 |
| n_directional_p_lt_005 |          4 |            14 |      31.55 |         66 |
| n_fdr_q_lt_005         |          0 |             0 |       0    |          9 |
| n_bonferroni342_lt_005 |          0 |             0 |       0    |          2 |

Observed min p = 2.92e-05; null median min p = 0.00388 (5th pct 0.000498). Observed counts (50 raw, 9 FDR, 2 Bonferroni) sit far above the null medians (11 / 0 / 0) and above the null 95th percentiles for raw/FDR — the universe contains real structure (energy chain + common industrial/FX factors), it is not pure noise. But the null also shows the mining baseline is large: ~11 raw 'discoveries' and occasionally FDR survivors (max 7 in one null rep) appear from nothing, and 2/50 null reps produced a Bonferroni survivor. Judge every count against these distributions, not against zero.

## Positive control: can the screen find real cointegration?

50 reps, 5 injected cointegrated pairs per rep (y = 0.8x + AR(1) spread, φ=0.97, half-life ≈23d), 14 independent series. Mean detection: raw p<0.05 5.00/5, Bonferroni-342 4.98/5; mean false flags alongside: raw 33.5, Bonferroni 0.96. The screen has power for strong, fast error correction; raw-p flagging drowns it in false positives; Bonferroni mostly controls them but not perfectly (mean 0.96 false survivors/rep, clustered: false flags concentrate around single series whose realised path looks stationary-ish, contaminating every pair containing it — dependence across pairs sharing a leg, visible in the null count variance too).

## Correlation exhibit takeaway

7 pairs have daily return correlation > 0.5; 6 of them have raw min-p<0.05 and 2 are Tier A. Conversely several raw-significant pairs have return correlation below 0.2 (see scatter: CAD/JPY, ALI/RB) — exactly the region where trend-matching artifacts live, which is why Tier A also requires sane betas and subsample persistence. Level correlation is near-useless here (I(1) levels correlate spuriously); it is in the CSV only to make that visible.

## Walk-forward: mining cost out-of-sample

Same v1 engine and rules (252d formation, p<0.10, beta/half-life guards, max 5 pairs, z 2/0.5/4, t+1 execution); only the candidate set changes. All-171 direction is fixed by universe order (a stated limitation; both-direction mining would be worse). Expectancy is gross, reported with cumulative return and Sharpe together.

| candidate_set     |   n_candidates |   cost_bps |   cumulative_return |   sharpe |   max_drawdown |   n_trades |   expectancy_per_trade |   hit_rate_trades |   avg_pairs_selected_per_window |
|:------------------|---------------:|-----------:|--------------------:|---------:|---------------:|-----------:|-----------------------:|------------------:|--------------------------------:|
| v1_curated_22     |             22 |          0 |            -0.2147  | -0.4476  |        -0.3028 |        122 |             -0.001884  |            0.459  |                           2.689 |
| v1_curated_22     |             22 |         10 |            -0.2752  | -0.603   |        -0.347  |        nan |            nan         |          nan      |                           2.689 |
| all_171_unordered |            171 |          0 |            -0.04095 | -0.04802 |        -0.1788 |        227 |             -0.0001207 |            0.5066 |                           4.689 |
| all_171_unordered |            171 |         10 |            -0.1263  | -0.2111  |        -0.2193 |        nan |            nan         |          nan      |                           4.689 |

## Cross-check vs the earlier quick screen

Parent quick screen (one direction, EUR not inverted): ALI/TIO p=0.46, CL/BRL p=0.031 q=0.21, CAD/JPY + CAD/INR FDR-surviving with degenerate betas. With proper EUR normalisation and both directions: ALI/TIO p=0.480/0.640, q=0.51, Tier C — confirmed nothing. CL/BRL p=0.033/0.288, q=0.12, half-life 105d, Tier B; worse, its primary beta is +0.56 full-sample but negative in both halves (-0.57, -1.25) — a level-shift artifact, not an anchor. CAD/JPY p=0.00043/0.174, q=0.014 but beta 0.17 (degenerate), beta sign flips across halves, Bonferroni p=0.15, Tier B. CAD/INR p=0.0016/0.285, q=0.033, beta 0.225, Tier B on Bonferroni (0.53) and direction asymmetry alone. Qualitative conclusions stand; exact p/q differ because family and direction handling differ — which is the point of this exercise.

All-171 loses less than v1 curated (-4.1% vs -21.5% gross; -12.6% vs -27.5% at 10 bps) — but read that correctly: it selects ~4.7 pairs/window instead of 2.7, so diversification dilutes the concentrated natgas losses that sank v1. Expectancy is still negative (-0.012%/trade gross), Sharpe still negative (-0.05 gross, -0.21 at 10 bps), hit rate 50.7%. Mining more pairs made the loss smaller and more diversified; it did not find an edge, and the gross expectancy is the number that says so.

## Honest verdict

Exhaustive testing does not reveal a hidden cross-basket structure: Tier A contains only within-energy-chain pairs, and the cross-commodity / commodity-FX / FX-FX raw-significant counts are of the order the null simulation produces by mining. Cointegration in this universe remains what v1 found — a refining-arbitrage phenomenon in the energy complex — and correlation, level or return, is not a shortcut to finding more of it.
