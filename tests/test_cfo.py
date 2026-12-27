import numpy as np
import pandas as pd

from auto_cost_coint.cfo import (
    CfoConfig, TIER_VARIANTS, coverage_from_z, net_cost_change,
    run_cfo_quarters, var_cvar,
)


def test_coverage_tier_mapping_boundaries():
    tiers = TIER_VARIANTS["dynamic_base"]
    assert coverage_from_z(-3.0, tiers) == 1.00
    assert coverage_from_z(-2.0, tiers) == 1.00   # inclusive cheap bound
    assert coverage_from_z(-1.5, tiers) == 0.75
    assert coverage_from_z(-1.0, tiers) == 0.75
    assert coverage_from_z(-0.1, tiers) == 0.50
    assert coverage_from_z(0.0, tiers) == 0.50
    assert coverage_from_z(0.1, tiers) == 0.25
    assert coverage_from_z(5.0, TIER_VARIANTS["dynamic_conservative"]) == 0.00


def test_net_cost_sign_convention_hedge_offsets_increase():
    # Basket up 10%, hedge up 10%, full coverage -> net cost change 0.
    assert net_cost_change(0.10, 0.10, 1.0) == 0.0
    # Half coverage halves the overrun; carry adds to cost.
    assert abs(net_cost_change(0.10, 0.10, 0.5) - 0.05) < 1e-12
    assert abs(net_cost_change(0.10, 0.10, 1.0, carry=0.01) - 0.01) < 1e-12
    # Prices fall: unhedged cost falls, hedged gives back the gain.
    assert net_cost_change(-0.10, -0.10, 1.0) == 0.0
    assert net_cost_change(-0.10, -0.10, 0.0) == -0.10


def test_var_cvar_known_array():
    x = np.arange(1, 101, dtype=float) / 100.0     # 0.01 .. 1.00
    var, cvar = var_cvar(x, 0.95)
    assert abs(var - 0.9505) < 1e-9                # linear interpolation
    assert abs(cvar - np.mean([0.96, 0.97, 0.98, 0.99, 1.00])) < 1e-9
    assert cvar > var


def _synthetic(n=900, seed=4):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2020-01-01", periods=n)
    basket = pd.Series(np.cumsum(rng.normal(0, 0.01, n)) + 5.0, index=idx)
    logp = pd.DataFrame(index=idx)
    for leg in ["CL=F", "BZ=F", "HG=F", "ALI=F", "HRC=F", "PL=F",
                "NG=F", "RB=F", "HO=F"]:
        logp[leg] = basket + np.cumsum(rng.normal(0, 0.003, n))
    logp["BRL"] = np.cumsum(rng.normal(0, 0.005, n)) + 1.6
    return logp, basket


def test_cfo_no_lookahead_future_shock():
    logp, basket = _synthetic()
    cfg = CfoConfig()
    base = run_cfo_quarters(logp, basket, cfg)
    cut_date = base["decision_date"].iloc[3]
    shocked_logp, shocked_basket = logp.copy(), basket.copy()
    cut_pos = shocked_logp.index.get_loc(cut_date)
    mask = np.arange(len(shocked_logp)) > cut_pos + 140
    shocked_logp.loc[mask] += 3.0
    shocked_basket.loc[mask] += 3.0
    alt = run_cfo_quarters(shocked_logp, shocked_basket, cfg)
    cols = ["decision_date", "z_basket", "coverage_dynamic_base",
            "forecast_basket_change_ec", "hedge_weight_sum"]
    pd.testing.assert_frame_equal(
        base.loc[base["decision_date"] <= cut_date, cols].reset_index(drop=True),
        alt.loc[alt["decision_date"] <= cut_date, cols].reset_index(drop=True))
