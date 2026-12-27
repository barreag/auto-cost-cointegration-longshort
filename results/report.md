# Results report — auto input-cost cointegration long/short

Download date: 2026-12-27 · Sample: 2015-01-01 .. 2026-12-28 · Walk-forward trade period: 2015-12-21 .. 2026-11-05 · Pairs tested (all layers): 30

## Universe verification (pipeline sample)

| series   | yfinance_ticker   | kind                          |   n_obs | first      | last       |   nonpositive_dropped |   missing_after_ffill5 |
|:---------|:------------------|:------------------------------|--------:|:-----------|:-----------|----------------------:|-----------------------:|
| HRC=F    | HRC=F             | commodity                     |    3001 | 2015-01-02 | 2026-12-24 |                     0 |                      1 |
| TIO=F    | TIO=F             | commodity                     |    3012 | 2015-01-02 | 2026-12-24 |                     0 |                      1 |
| ALI=F    | ALI=F             | commodity                     |    2976 | 2015-01-02 | 2026-12-24 |                     0 |                     25 |
| HG=F     | HG=F              | commodity                     |    3013 | 2015-01-02 | 2026-12-24 |                     0 |                      1 |
| PL=F     | PL=F              | commodity                     |    3011 | 2015-01-02 | 2026-12-24 |                     0 |                      1 |
| PA=F     | PA=F              | commodity                     |    3010 | 2015-01-02 | 2026-12-24 |                     0 |                      1 |
| CL=F     | CL=F              | commodity                     |    3012 | 2015-01-02 | 2026-12-24 |                     1 |                      2 |
| BZ=F     | BZ=F              | commodity                     |    3014 | 2015-01-02 | 2026-12-24 |                     0 |                      1 |
| NG=F     | NG=F              | commodity                     |    3014 | 2015-01-02 | 2026-12-24 |                     0 |                      1 |
| RB=F     | RB=F              | commodity                     |    3014 | 2015-01-02 | 2026-12-24 |                     0 |                      1 |
| HO=F     | HO=F              | commodity                     |    3014 | 2015-01-02 | 2026-12-24 |                     0 |                      1 |
| BRL      | BRL=X             | fx_normalised_foreign_per_usd |    3119 | 2015-01-01 | 2026-12-28 |                     0 |                      0 |
| MXN      | MXN=X             | fx_normalised_foreign_per_usd |    3121 | 2015-01-01 | 2026-12-27 |                     0 |                      0 |
| CAD      | CAD=X             | fx_normalised_foreign_per_usd |    3119 | 2015-01-01 | 2026-12-27 |                     0 |                      0 |
| KRW      | KRW=X             | fx_normalised_foreign_per_usd |    3119 | 2015-01-01 | 2026-12-27 |                     0 |                      0 |
| JPY      | JPY=X             | fx_normalised_foreign_per_usd |    3119 | 2015-01-01 | 2026-12-27 |                     0 |                      0 |
| CNY      | CNY=X             | fx_normalised_foreign_per_usd |    3118 | 2015-01-01 | 2026-12-27 |                     0 |                      0 |
| INR      | INR=X             | fx_normalised_foreign_per_usd |    3119 | 2015-01-01 | 2026-12-27 |                     0 |                      0 |
| EUR      | EURUSD=X          | fx_normalised_foreign_per_usd |    3119 | 2015-01-01 | 2026-12-27 |                     0 |                      0 |

## Screening (Engle-Granger on log prices; BH-FDR within layer)

| layer             | group                    | y                | x     |   n_obs |   eg_pvalue |   eg_qvalue_bh_within_layer |   eg_p_bonferroni_within_layer |   adf_pvalue |   hedge_ratio_beta |   half_life_days |
|:------------------|:-------------------------|:-----------------|:------|--------:|------------:|----------------------------:|-------------------------------:|-------------:|-------------------:|-----------------:|
| 1_commodity_pairs | energy_petrochemical     | RB=F             | HO=F  |    3124 |      0.0000 |                      0.0004 |                         0.0004 |       0.0000 |             0.8114 |          39.3556 |
| 1_commodity_pairs | energy_petrochemical     | CL=F             | BZ=F  |    3123 |      0.0001 |                      0.0006 |                         0.0012 |       0.0000 |             1.0319 |          13.3664 |
| 1_commodity_pairs | energy_petrochemical     | CL=F             | HO=F  |    3123 |      0.0002 |                      0.0008 |                         0.0025 |       0.0000 |             0.7938 |          32.1849 |
| 1_commodity_pairs | energy_petrochemical     | CL=F             | RB=F  |    3123 |      0.0004 |                      0.0012 |                         0.0046 |       0.0001 |             0.9241 |          20.9511 |
| 1_commodity_pairs | energy_petrochemical     | BZ=F             | RB=F  |    3124 |      0.0050 |                      0.0129 |                         0.0646 |       0.0009 |             0.8813 |          31.1379 |
| 1_commodity_pairs | energy_petrochemical     | CL=F             | NG=F  |    3123 |      0.0060 |                      0.0129 |                         0.0775 |       0.0011 |             0.4791 |          74.3578 |
| 1_commodity_pairs | energy_petrochemical     | BZ=F             | HO=F  |    3124 |      0.0082 |                      0.0152 |                         0.1063 |       0.0016 |             0.7731 |          39.6399 |
| 1_commodity_pairs | energy_petrochemical     | NG=F             | RB=F  |    3124 |      0.0168 |                      0.0273 |                         0.2186 |       0.0037 |             0.5044 |          63.9556 |
| 1_commodity_pairs | energy_petrochemical     | NG=F             | HO=F  |    3124 |      0.0218 |                      0.0315 |                         0.2832 |       0.0050 |             0.4882 |          63.1289 |
| 1_commodity_pairs | energy_petrochemical     | BZ=F             | NG=F  |    3124 |      0.0266 |                      0.0345 |                         0.3454 |       0.0063 |             0.4543 |          92.3703 |
| 1_commodity_pairs | lightweighting_ev_metals | ALI=F            | HG=F  |    3100 |      0.0333 |                      0.0393 |                         0.4323 |       0.0083 |             0.6079 |          86.6105 |
| 1_commodity_pairs | steel_chain              | HRC=F            | TIO=F |    3124 |      0.1259 |                      0.1364 |                         1.0000 |       0.0418 |             0.7595 |         292.2278 |
| 1_commodity_pairs | catalyst_pgm             | PL=F             | PA=F  |    3124 |      0.5301 |                      0.5301 |                         1.0000 |       0.2884 |             0.0503 |         208.9396 |
| 2_fx_pairs        | production_geographies   | KRW              | JPY   |    3125 |      0.0221 |                      0.1989 |                         0.1989 |       0.0051 |             0.5906 |          67.0908 |
| 2_fx_pairs        | production_geographies   | EUR              | JPY   |    3125 |      0.0603 |                      0.2714 |                         0.5429 |       0.0167 |             0.1108 |         109.1605 |
| 2_fx_pairs        | production_geographies   | MXN              | CAD   |    3125 |      0.1141 |                      0.3424 |                         1.0000 |       0.0365 |             0.2596 |         151.3069 |
| 2_fx_pairs        | production_geographies   | EUR              | CAD   |    3125 |      0.1673 |                      0.3764 |                         1.0000 |       0.0591 |             0.4456 |         128.4350 |
| 2_fx_pairs        | production_geographies   | BRL              | CAD   |    3125 |      0.6714 |                      0.9759 |                         1.0000 |       0.4250 |             2.5060 |         311.4299 |
| 2_fx_pairs        | production_geographies   | BRL              | MXN   |    3125 |      0.8000 |                      0.9759 |                         1.0000 |       0.5845 |             0.9831 |         403.3895 |
| 2_fx_pairs        | production_geographies   | KRW              | CNY   |    3125 |      0.8003 |                      0.9759 |                         1.0000 |       0.5866 |             1.3735 |         239.3334 |
| 2_fx_pairs        | production_geographies   | INR              | CNY   |    3125 |      0.9745 |                      0.9759 |                         1.0000 |       0.9239 |             1.5341 |        1215.8358 |
| 2_fx_pairs        | production_geographies   | JPY              | CNY   |    3125 |      0.9759 |                      0.9759 |                         1.0000 |       0.9270 |             1.6271 |        1080.1762 |
| 3_basket_vs_fx    | cost_basket_vs_fx        | AUTO_COST_BASKET | BRL   |    3099 |      0.3080 |                      0.8643 |                         1.0000 |       0.1319 |             0.7423 |         223.2238 |
| 3_basket_vs_fx    | cost_basket_vs_fx        | AUTO_COST_BASKET | INR   |    3099 |      0.5206 |                      0.8643 |                         1.0000 |       0.2800 |             1.4137 |         295.6876 |
| 3_basket_vs_fx    | cost_basket_vs_fx        | AUTO_COST_BASKET | KRW   |    3099 |      0.5711 |                      0.8643 |                         1.0000 |       0.3241 |             1.2508 |         364.6297 |
| 3_basket_vs_fx    | cost_basket_vs_fx        | AUTO_COST_BASKET | JPY   |    3099 |      0.6962 |                      0.8643 |                         1.0000 |       0.4534 |             0.8033 |         445.7153 |
| 3_basket_vs_fx    | cost_basket_vs_fx        | AUTO_COST_BASKET | CAD   |    3099 |      0.7870 |                      0.8643 |                         1.0000 |       0.6384 |             0.2482 |         754.7300 |
| 3_basket_vs_fx    | cost_basket_vs_fx        | AUTO_COST_BASKET | MXN   |    3099 |      0.8116 |                      0.8643 |                         1.0000 |       0.6026 |             0.3945 |         664.8147 |
| 3_basket_vs_fx    | cost_basket_vs_fx        | AUTO_COST_BASKET | CNY   |    3099 |      0.8514 |                      0.8643 |                         1.0000 |       0.6632 |             0.7071 |         777.7740 |
| 3_basket_vs_fx    | cost_basket_vs_fx        | AUTO_COST_BASKET | EUR   |    3099 |      0.8643 |                      0.8643 |                         1.0000 |       0.6843 |            -0.5074 |         739.2622 |

## Johansen (exploratory only)

| variables                 |   n_obs |   rank_null_r<= |   trace_stat |   crit_90 |   crit_95 |   crit_99 | reject_95   |
|:--------------------------|--------:|----------------:|-------------:|----------:|----------:|----------:|:------------|
| HRC=F,ALI=F,HG=F,CL=F,BRL |    3099 |               0 |      76.9770 |   65.8202 |   69.8189 |   77.8202 | True        |
| HRC=F,ALI=F,HG=F,CL=F,BRL |    3099 |               1 |      45.4870 |   44.4929 |   47.8545 |   54.6815 | False       |
| HRC=F,ALI=F,HG=F,CL=F,BRL |    3099 |               2 |      18.8265 |   27.0669 |   29.7961 |   35.4628 | False       |
| HRC=F,ALI=F,HG=F,CL=F,BRL |    3099 |               3 |       9.3282 |   13.4294 |   15.4943 |   19.9349 | False       |
| HRC=F,ALI=F,HG=F,CL=F,BRL |    3099 |               4 |       1.8950 |    2.7055 |    3.8415 |    6.6349 | False       |

## Walk-forward backtest vs baselines

Expectancy, cumulative return and Sharpe must be read together.

| series                           |   n_days |   cumulative_return |   annualised_return |   annualised_volatility |   sharpe |   max_drawdown |   hit_rate_days |   expectancy_per_day |   avg_daily_turnover |   total_turnover |   n_trades |   expectancy_per_trade |   hit_rate_trades |
|:---------------------------------|---------:|--------------------:|--------------------:|------------------------:|---------:|---------------:|----------------:|---------------------:|---------------------:|-----------------:|-----------:|-----------------------:|------------------:|
| strategy_0bps                    |     2835 |             -0.2147 |             -0.0213 |                  0.0457 |  -0.4476 |        -0.3028 |          0.2384 |              -0.0001 |               0.0283 |          80.1382 |   122.0000 |                -0.0019 |            0.4590 |
| strategy_5bps                    |     2835 |             -0.2455 |             -0.0247 |                  0.0457 |  -0.5254 |        -0.3253 |          0.2363 |              -0.0001 |               0.0283 |          80.1382 |   122.0000 |                -0.0022 |            0.4508 |
| strategy_10bps                   |     2835 |             -0.2752 |             -0.0282 |                  0.0457 |  -0.6030 |        -0.3470 |          0.2349 |              -0.0001 |               0.0283 |          80.1382 |   122.0000 |                -0.0026 |            0.4180 |
| strategy_25bps                   |     2835 |             -0.3574 |             -0.0385 |                  0.0459 |  -0.8331 |        -0.4082 |          0.2282 |              -0.0002 |               0.0283 |          80.1382 |   122.0000 |                -0.0036 |            0.3934 |
| long_only_commodity_basket_gross |     2835 |              3.7896 |              0.1494 |                  0.1974 |   0.8044 |        -0.3975 |          0.5273 |               0.0006 |             nan      |         nan      |   nan      |               nan      |          nan      |
| no_trade                         |     2835 |              0.0000 |              0.0000 |                  0.0000 |   0.0000 |         0.0000 |          0.0000 |               0.0000 |             nan      |         nan      |   nan      |               nan      |          nan      |

Trades: 122 · Windows: 45 · Windows with >=1 selected pair: 41

![Equity curve](equity_curve.svg)

![Top pair spread](top_pair_spread.svg)

See README Limitations before drawing any conclusion. Research only, not investment advice.
