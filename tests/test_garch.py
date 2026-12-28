"""GARCH module tests: recursion, recovery, DCC bounds, FHS, no-lookahead."""
import numpy as np
import pandas as pd
import pytest

from auto_cost_coint.cfo import var_cvar
from auto_cost_coint.garch import (
    GarchConfig, clip_weights, dcc_hedge_weights, ewma_var, fhs_simulate,
    fit_dcc, fit_garch, garch_variances, kupiec_lr, qlike,
    run_garch_quarters,
)


def simulate_garch(n=4000, omega=0.02, alpha=0.08, beta=0.90, seed=7):
    """Returns in percent units internally, returned as decimals."""
    rng = np.random.default_rng(seed)
    s2 = np.empty(n)
    eps = np.empty(n)
    s2[0] = omega / (1 - alpha - beta)
    for t in range(n):
        eps[t] = np.sqrt(s2[t]) * rng.standard_normal()
        if t + 1 < n:
            s2[t + 1] = omega + alpha * eps[t] ** 2 + beta * s2[t]
    return eps / 100.0


def test_garch_recursion_known_values():
    eps = np.array([0.01, -0.02, 0.03])
    s2 = garch_variances(eps, omega=1e-6, alpha=0.1, beta=0.8,
                         init_var=4e-4)
    assert s2[0] == pytest.approx(4e-4)
    assert s2[1] == pytest.approx(1e-6 + 0.1 * 0.01 ** 2 + 0.8 * 4e-4)
    assert s2[2] == pytest.approx(1e-6 + 0.1 * 0.02 ** 2 + 0.8 * s2[1])


def test_garch_parameter_recovery():
    r = simulate_garch()
    fit = fit_garch(r)
    assert fit.alpha == pytest.approx(0.08, abs=0.04)
    assert fit.beta == pytest.approx(0.90, abs=0.06)
    assert fit.persistence < 1.0
    assert np.std(fit.std_resid) == pytest.approx(1.0, abs=0.05)


def test_dcc_correlation_psd_and_bounds():
    rng = np.random.default_rng(3)
    # Correlated standardized residuals, k=4
    a = rng.standard_normal((1500, 1))
    z = 0.6 * a + 0.8 * rng.standard_normal((1500, 4))
    z = z / z.std(axis=0)
    dcc = fit_dcc(z)
    assert 0 <= dcc.a and 0 <= dcc.b and dcc.a + dcc.b < 1.0
    r = dcc.r_next
    assert np.allclose(np.diag(r), 1.0)
    assert np.all(np.abs(r) <= 1.0 + 1e-9)
    assert np.min(np.linalg.eigvalsh(r)) > -1e-8     # PSD


def test_dcc_weights_and_clip():
    sigma = np.array([[4.0, 1.0, 0.5],
                      [1.0, 2.0, 0.2],
                      [0.5, 0.2, 1.0]])
    w = dcc_hedge_weights(sigma)
    assert np.allclose(sigma[1:, 1:] @ w, sigma[1:, 0])
    assert np.all(clip_weights(np.array([-2.0, 0.3, 5.0])) ==
                  np.array([-0.5, 0.3, 1.0]))


def test_fhs_reproducible_and_quantile_monotone():
    r = simulate_garch(n=2000, seed=11)
    fit = fit_garch(r)
    s1 = fhs_simulate(fit, r[-1] - fit.mu, n_paths=5000, seed=42)
    s2 = fhs_simulate(fit, r[-1] - fit.mu, n_paths=5000, seed=42)
    assert np.array_equal(s1, s2)
    var90, _ = var_cvar(s1, 0.90)
    var95, cvar95 = var_cvar(s1, 0.95)
    assert var90 < var95 < cvar95


def test_kupiec_and_qlike_and_ewma():
    lr, p = kupiec_lr(2, 45)          # near nominal 5%
    assert lr < 1.0 and p > 0.3
    lr2, p2 = kupiec_lr(15, 45)       # grossly under-covered buffer
    assert p2 < 0.001
    assert qlike(np.array([1.0, 1.0]), np.array([1.0, 1.0])) == pytest.approx(1.0)
    r = simulate_garch(n=500, seed=5)
    assert ewma_var(r) > 0


def test_no_lookahead_first_quarter():
    """Altering data after quarter 1 ends must not change its decisions."""
    rng = np.random.default_rng(9)
    n = 900
    idx = pd.bdate_range("2020-01-01", periods=n)
    legs = ["CL=F", "BZ=F", "HG=F", "ALI=F", "HRC=F", "PL=F"]
    cols = {}
    base = np.cumsum(rng.normal(0, 0.01, n))
    for i, leg in enumerate(legs):
        cols[leg] = 4.0 + 0.7 * base + np.cumsum(rng.normal(0, 0.006, n))
    cols["BRL"] = 1.6 + np.cumsum(rng.normal(0, 0.005, n))
    logp = pd.DataFrame(cols, index=idx)
    basket = pd.Series(4.0 + base, index=idx, name="AUTO_COST_BASKET")
    cfg = GarchConfig(fhs_paths=2000, monthly_calibration=False)
    q1 = run_garch_quarters(logp, basket, cfg)

    logp2 = logp.copy()
    basket2 = basket.copy()
    cut = 251 + 63 + 1                # after first quarter ends
    logp2.iloc[cut:] += 0.5
    basket2.iloc[cut:] += 0.5
    q2 = run_garch_quarters(logp2, basket2, cfg)

    decision_cols = [c for c in q1.columns
                     if c.startswith(("w_", "fc_", "coverage_", "fhs_",
                                      "garch_", "dcc_", "gauss_",
                                      "static_", "cond_"))]
    pd.testing.assert_series_equal(q1.iloc[0][decision_cols],
                                   q2.iloc[0][decision_cols],
                                   check_names=False)
