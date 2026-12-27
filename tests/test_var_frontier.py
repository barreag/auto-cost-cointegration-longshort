import math

import numpy as np
import pandas as pd

from auto_cost_coint.var_frontier import (
    bs_price, collar_payoff, collar_premium, cvar_weights,
    frontier_efficient, layered_locked_level, run_frontier_quarters,
    shrink_weights, vol_scaled_coverage,
)


def test_bs_price_known_values_and_parity():
    # ATM, S=K=100, T=1, vol=20%, r=0: call = 7.9656 (textbook value)
    call = bs_price(100, 100, 1.0, 0.20, "call")
    put = bs_price(100, 100, 1.0, 0.20, "put")
    assert abs(call - 7.9656) < 1e-3
    assert abs(call - put) < 1e-10          # put-call parity, r=0, S=K
    # Deep ITM call ~ intrinsic; higher vol -> higher premium
    assert bs_price(100, 50, 0.25, 0.20, "call") > 49.9
    assert bs_price(1, 1.05, 0.25, 0.30, "call") > \
        bs_price(1, 1.05, 0.25, 0.10, "call")


def test_collar_payoff_caps_and_floors():
    # Between strikes: zero payoff (CFO absorbs first +10% / keeps -10%)
    assert collar_payoff(0.05, 0.10, 0.10) == 0.0
    assert collar_payoff(-0.05, 0.10, 0.10) == 0.0
    # Above call strike: pays excess; below put strike: short put loses
    assert abs(collar_payoff(math.log1p(0.20), 0.10, 0.10)
               - (math.log1p(0.20) - math.log1p(0.10))) < 1e-12
    assert collar_payoff(math.log1p(-0.20), 0.10, 0.10) < 0
    # Protective call: no downside give-back
    assert collar_payoff(-0.30, 0.10, None) == 0.0
    # Financing leg reduces premium
    assert collar_premium(0.17, 0.10, 0.10) < collar_premium(0.17, 0.10, None)
    assert collar_premium(0.17, 0.05, 0.10) > collar_premium(0.17, 0.10, 0.10)


def test_layered_locked_level_averaging():
    assert layered_locked_level([1.0, 2.0, 3.0, 4.0]) == 2.5
    # Averaging 4 locks dampens a single-date spike vs locking all at spike
    assert layered_locked_level([0.0, 0.0, 0.0, 0.4]) == 0.1


def test_cvar_weights_constraints_and_shrinkage():
    rng = np.random.default_rng(7)
    n, k = 252, 6
    X = rng.normal(0, 0.01, (n, k))
    y = X @ np.array([0.5, 0.3, 0.1, 0.05, 0.0, 0.0]) \
        + rng.normal(0, 0.002, n)
    w = cvar_weights(y, X)
    assert (w >= -1e-9).all()
    assert w.sum() <= 1.2 + 1e-9
    # Recovers positive weight on the true hedge legs
    assert w[0] > 0.2 and w[1] > 0.1
    w_ols = np.full(k, 0.1)
    assert np.allclose(shrink_weights(w, w_ols, 1.0), w_ols)
    assert np.allclose(shrink_weights(w, w_ols, 0.0), w)
    assert np.allclose(shrink_weights(w, w_ols, 0.5), 0.5 * w + 0.5 * w_ols)


def test_vol_scaled_coverage_bounds():
    assert vol_scaled_coverage(0.085, 0.085) == 1.0
    assert vol_scaled_coverage(0.17, 0.085) == 0.5
    assert vol_scaled_coverage(0.34, 0.085) == 0.25
    assert vol_scaled_coverage(2.0, 0.085) == 0.1     # floor
    assert vol_scaled_coverage(0.01, 0.085) == 1.0    # cap


def test_frontier_efficient_dominance():
    m = pd.DataFrame({
        "expected_cost_per_quarter": [0.0, 0.001, 0.002, 0.002],
        "var95": [0.15, 0.10, 0.11, 0.08],
    })
    eff = frontier_efficient(m)
    assert eff.tolist() == [True, True, False, True]


def _synthetic(n=1400, seed=4):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2020-01-01", periods=n)
    basket = pd.Series(np.cumsum(rng.normal(0, 0.01, n)) + 5.0, index=idx)
    logp = pd.DataFrame(index=idx)
    for leg in ["CL=F", "BZ=F", "HG=F", "ALI=F", "HRC=F", "PL=F"]:
        logp[leg] = basket + np.cumsum(rng.normal(0, 0.003, n))
    logp["BRL"] = np.cumsum(rng.normal(0, 0.005, n)) + 1.6
    return logp, basket


def test_frontier_no_lookahead_future_shock():
    logp, basket = _synthetic()
    base = run_frontier_quarters(logp, basket)
    cut_date = base["decision_date"].iloc[3]
    shocked_logp, shocked_basket = logp.copy(), basket.copy()
    cut_pos = shocked_logp.index.get_loc(cut_date)
    mask = np.arange(len(shocked_logp)) > cut_pos + 140
    shocked_logp.loc[mask] += 3.0
    shocked_basket.loc[mask] += 3.0
    alt = run_frontier_quarters(shocked_logp, shocked_basket)
    cols = ["decision_date", "hedge_vol_252_ann", "coverage_vol_scaled_63",
            "hedge_weight_sum_cvar", "premium_collar_+10/-10_x1.2"]
    pd.testing.assert_frame_equal(
        base.loc[base["decision_date"] <= cut_date, cols].reset_index(drop=True),
        alt.loc[alt["decision_date"] <= cut_date, cols].reset_index(drop=True))
