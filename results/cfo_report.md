# CFO cost-risk report — quarterly budget horizon, VaR95

Decision quarters: 45 non-overlapping (2015-12-21 .. 2026-12-11), 252d formation, 63d horizon, walk-forward, no lookahead. Net cost change = basket log change - coverage x hedge log change + coverage x carry. Positive = cost overrun. VaR95 = 95th percentile of quarterly net cost change.

**VaR95 uncertainty warning:** with 45 quarters, VaR95 is roughly the 2nd-worst observation. Treat pp differences of 1-2pp as noise; the monthly-start overlapping table below is a robustness check, not independent evidence (overlapping quarters share 42 of 63 days).

## Headline policies — realistic 6-leg basis hedge, carry = 0

| Policy | Avg coverage | Mean | SD | VaR95 | CVaR95 | Worst qtr |
|---|---|---|---|---|---|---|
| Unhedged | 0% | 1.7% | 8.6% | 14.6% | 18.7% | 24.7% |
| Fixed 50% | 50% | 1.0% | 5.4% | 10.0% | 11.3% | 13.5% |
| Fixed 100% | 100% | 0.2% | 3.5% | 5.5% | 6.7% | 8.2% |
| Fixed = dynamic avg coverage | 39% | 1.1% | 6.1% | 11.1% | 12.8% | 15.8% |
| Dynamic tiers (base) | 39% | 1.0% | 6.5% | 11.2% | 14.4% | 19.1% |

Dynamic base vs equal-average-coverage fixed: VaR95 11.2% vs 11.1% (+0.1pp), SD 6.5% vs 6.1%. Vs unhedged VaR95 14.6%: dynamic reduces VaR95 by 3.4pp, of which the equal-coverage fixed policy already delivers 3.5pp — the difference is the value (or cost) of timing coverage with the z signal.

![VaR by policy](cfo_var_by_policy.svg)

## Perfect-hedge upper bound (hedge = basket itself, carry = 0)

| Policy | Avg coverage | SD | VaR95 | CVaR95 |
|---|---|---|---|---|
| fixed_50 | 50% | 4.3% | 7.3% | 9.3% |
| fixed_100 | 100% | 0.0% | 0.0% | 0.0% |
| dynamic_base | 39% | 5.8% | 9.8% | 13.2% |

The gap between this table and the basis-hedge table is basis risk: the part of basket variance the 6 liquid legs cannot offset.

## Carry sensitivity (VaR95; roll/contango/financing scenarios)

Carry is unknown from yfinance continuous prices; these are labelled scenarios, not estimates. Carry = coverage x bps of notional per quarter.

| Policy | 0 bps | 25 bps | 50 bps | 100 bps |
|---|---|---|---|---|
| dynamic_base | 11.2% | 11.2% | 11.3% | 11.4% |
| fixed_100 | 5.5% | 5.8% | 6.0% | 6.5% |
| fixed_equal_avg_dynamic_base | 11.1% | 11.2% | 11.3% | 11.5% |

## Threshold sensitivity (basis hedge, carry = 0)

| variant              | tiers_z_to_coverage                              |   avg_coverage |     sd |   var95 |   cvar95 |   worst_quarter |   equal_avg_fixed_var95 |   var95_vs_equal_avg_pp |   var95_vs_equal_avg_pct |   sd_vs_equal_avg_pp |
|:---------------------|:-------------------------------------------------|---------------:|-------:|--------:|---------:|----------------:|------------------------:|------------------------:|-------------------------:|---------------------:|
| dynamic_base         | z<=-2:100%; z<=-1:75%; z<=0:50%; z>0:25%         |         0.3944 | 0.0649 |  0.1118 |   0.1435 |          0.1907 |                  0.1111 |                  0.0008 |                   0.6955 |               0.0043 |
| dynamic_aggressive   | z<=-2:100%; z<=-1:100%; z<=0:75%; z>0:50%        |         0.6333 | 0.0513 |  0.0935 |   0.1112 |          0.1345 |                  0.0864 |                  0.0071 |                   8.2118 |               0.0040 |
| dynamic_conservative | z<=-2:75%; z<=-1:50%; z<=0:25%; z>0:0%           |         0.1444 | 0.0805 |  0.1318 |   0.1763 |          0.2468 |                  0.1333 |                 -0.0015 |                  -1.1035 |               0.0042 |
| dynamic_shifted_z    | z<=-1.5:100%; z<=-0.5:75%; z<=0.5:50%; z>0.5:25% |         0.4556 | 0.0630 |  0.1118 |   0.1435 |          0.1907 |                  0.1050 |                  0.0068 |                   6.5075 |               0.0061 |
| dynamic_energy_z     | z<=-2:100%; z<=-1:75%; z<=0:50%; z>0:25%         |         0.4111 | 0.0618 |  0.1073 |   0.1435 |          0.1907 |                  0.1096 |                 -0.0023 |                  -2.1163 |               0.0023 |

**Multiple-testing warning:** variants were specified before running, but choosing the ex-post best row would still be data-mining on ~44 quarters. The base tiers are the policy; this table shows sensitivity, not a leaderboard.

## Budget forecast: random walk vs error-correction

| forecast                             |   n_quarters |    mae |   rmse |   bias_mean_error |   error_var95 |   error_cvar95 |   worst_overrun |
|:-------------------------------------|-------------:|-------:|-------:|------------------:|--------------:|---------------:|----------------:|
| unhedged_random_walk_budget          |           37 | 0.0636 | 0.0874 |            0.0085 |        0.1527 |         0.2051 |          0.2468 |
| unhedged_error_correction_budget     |           37 | 0.0728 | 0.0941 |           -0.0225 |        0.1258 |         0.1853 |          0.2359 |
| dynamic_base_random_walk_budget      |           37 | 0.0468 | 0.0660 |            0.0040 |        0.1101 |         0.1586 |          0.1907 |
| dynamic_base_error_correction_budget |           37 | 0.0543 | 0.0709 |           -0.0175 |        0.0952 |         0.1431 |          0.1808 |

Error = realised - forecast (positive = overrun vs budget). EC forecast: expanding regression of quarterly change on decision-date z, past quarters only.

## BRL plant view (cost in BRL = USD basket + BRL depreciation)

| policy                         |   n_quarters |   mean_net_cost_change |   sd_net_cost_change |   var95 |   cvar95 |   worst_quarter |   avg_coverage |
|:-------------------------------|-------------:|-----------------------:|---------------------:|--------:|---------:|----------------:|---------------:|
| unhedged_brl                   |           45 |                 0.0255 |               0.0805 |  0.1710 |   0.2039 |          0.2527 |         0.0000 |
| fixed_100_commodity_only       |           45 |                 0.0102 |               0.0637 |  0.1226 |   0.1479 |          0.1843 |         1.0000 |
| dynamic_base_commodity_only    |           45 |                 0.0184 |               0.0707 |  0.1311 |   0.1606 |          0.1965 |         0.3944 |
| dynamic_base_commodity_plus_fx |           45 |                 0.0164 |               0.0616 |  0.1163 |   0.1516 |          0.1951 |         0.3944 |
| fixed_100_commodity_plus_fx    |           45 |                 0.0019 |               0.0347 |  0.0552 |   0.0665 |          0.0818 |         1.0000 |

## Robustness: monthly-start overlapping quarters (basis, carry=0)

n = 133 overlapping quarters. Unhedged VaR95 17.9%, dynamic base 11.7%, equal-avg fixed 11.7%. Overlap caveat above applies.

## Limitations

- yfinance continuous front-month prices: roll gaps and unknown back-adjustment; carry/margin/financing not observable, hence scenario grid.
- Basket is illustrative chain-balanced, not an OEM BOM; hedge weights are unconstrained OLS min-variance on formation data.
- Coverage is set once per quarter; no intra-quarter rebalancing, no supplier-contract frictions, no hedge-accounting test.
- ~44 quarters: VaR95/CVaR95 are tail order statistics with wide uncertainty. Research only, not investment or hedging advice.
