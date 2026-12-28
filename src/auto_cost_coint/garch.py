"""GARCH module: DCC hedge ratio, FHS conditional VaR, coverage scaling.

Augusto chose (2026-12-27): "Build GARCH module: DCC hedge ratio + FHS
VaR + coverage scaling". Motivation: every failed strategy so far tried
to predict direction/level (z-tiers, error-correction forecasts, pair
mining); volatility genuinely clusters, so conditional-volatility models
attack a different object — the *width* of the cost distribution and the
*time-varying covariance* behind the basis hedge.

Dependency decision: GARCH(1,1)/DCC(1,1) are implemented here with scipy
MLE (the `arch` package flagged from wilsonfreitas/awesome-quant is NOT
added). Rationale: the recursions are short, the two-step DCC estimator
is standard, and in-repo code keeps every numerical choice auditable and
the test suite network-free. The cost is that we own the optimizer
robustness; parameter transforms below enforce stationarity by
construction and tests include simulated parameter recovery.

Protocol: identical quarterly decision calendar to cfo.py (45
non-overlapping quarters, 63d horizon, walk-forward, no lookahead).
Volatility models use EXPANDING formation (all daily returns up to the
decision date; GARCH on 252d is poorly identified), while the OLS
comparator keeps the CFO 252d formation. Because that confounds
"better model" with "more data", an expanding-window OLS variant and a
common-sample cut (formation >= 756d, comparators recomputed on the
identical quarters) are reported alongside.

Sign conventions as in cfo.py: positive net cost change = overrun,
VaR95 = 95th percentile of quarterly net cost change.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.signal import lfilter
from scipy.special import expit
from scipy.stats import chi2, norm

from .cfo import CfoConfig, _min_variance_weights, var_cvar

TRADING_DAYS = 252
EWMA_LAMBDA = 0.94               # RiskMetrics decay
DCC_CLIP = (-0.5, 1.0)           # predeclared per-leg weight clip (robustness)
DCC_SHRINKAGE = 0.5              # lambda toward OLS-252 weights
COVERAGE_BOUNDS = (0.1, 1.0)
COMMON_MIN_FORMATION = 756       # common-sample cut: >=3y formation returns


@dataclass
class GarchConfig:
    cfo: CfoConfig = field(default_factory=CfoConfig)
    fhs_paths: int = 20_000
    seed: int = 20261227
    monthly_calibration: bool = True


# ------------------------------------------------------------------ GARCH
@dataclass
class GarchFit:
    mu: float
    omega: float
    alpha: float
    beta: float
    variances: np.ndarray        # conditional variance per formation obs
    std_resid: np.ndarray        # (r - mu) / sigma
    loglik: float

    @property
    def persistence(self) -> float:
        return self.alpha + self.beta

    @property
    def uncond_var(self) -> float:
        return self.omega / max(1.0 - self.persistence, 1e-9)

    def next_var(self, last_eps: float) -> float:
        return float(self.omega + self.alpha * last_eps ** 2
                     + self.beta * self.variances[-1])

    def avg_var_forecast(self, last_eps: float, horizon: int = 63) -> float:
        """Mean daily conditional variance over the next `horizon` days."""
        pers = self.persistence
        unc = self.uncond_var
        nxt = self.next_var(last_eps)
        if pers >= 0.9999:
            return float(nxt)
        return float(unc + (nxt - unc)
                     * (1 - pers ** horizon) / (horizon * (1 - pers)))


def garch_variances(eps: np.ndarray, omega: float, alpha: float,
                    beta: float, init_var: float) -> np.ndarray:
    """sigma2_t = omega + alpha*eps^2_{t-1} + beta*sigma2_{t-1}.

    sigma2_0 = init_var. Linear recursion evaluated with lfilter:
    sigma2 = u + beta * lag(sigma2), u_0 = init_var,
    u_t = omega + alpha*eps^2_{t-1} for t >= 1.
    """
    eps = np.asarray(eps, dtype=float)
    u = np.empty(len(eps))
    u[0] = init_var
    if len(eps) > 1:
        u[1:] = omega + alpha * eps[:-1] ** 2
    return lfilter([1.0], [1.0, -beta], u)


def _unpack(p: np.ndarray) -> tuple[float, float, float]:
    """Transformed params -> (omega, alpha, beta), stationarity enforced.

    Returns are scaled x100 inside the optimizer, so omega is in
    (%^2) units there. persistence = 0.999*sigmoid(u_p) < 1 always.
    """
    log_omega, u_pers, u_share = p
    pers = 0.999 * expit(u_pers)
    share = expit(u_share)
    alpha = pers * share
    beta = pers - alpha
    return math.exp(np.clip(log_omega, -30, 30)), alpha, beta


def fit_garch(returns: np.ndarray) -> GarchFit:
    """Gaussian GARCH(1,1) MLE. mu fixed at formation mean (not profiled).

    Fixing mu at the sample mean is standard two-step practice and keeps
    the optimizer 3-dimensional; drift uncertainty is a stated limitation
    for the FHS buffer.
    """
    r = np.asarray(returns, dtype=float)
    r = r[np.isfinite(r)]
    mu = float(r.mean())
    x = (r - mu) * 100.0                      # percent units
    var0 = float(x.var())
    if var0 <= 0:
        raise ValueError("degenerate return series")

    def nll(p: np.ndarray) -> float:
        omega, alpha, beta = _unpack(p)
        s2 = garch_variances(x, omega, alpha, beta, var0)
        if np.any(s2 <= 0) or not np.all(np.isfinite(s2)):
            return 1e12
        return float(0.5 * np.sum(np.log(s2) + x ** 2 / s2))

    # init: alpha=.05, beta=.93, omega = var*(1-.98)
    pers0, share0 = 0.98, 0.05 / 0.98
    p0 = np.array([math.log(var0 * (1 - pers0)),
                   math.log(pers0 / 0.999 / (1 - pers0 / 0.999)),
                   math.log(share0 / (1 - share0))])
    res = minimize(nll, p0, method="BFGS")
    omega_pct, alpha, beta = _unpack(res.x)
    s2_pct = garch_variances(x, omega_pct, alpha, beta, var0)
    variances = s2_pct / 10_000.0
    eps = r - mu
    return GarchFit(mu=mu, omega=omega_pct / 10_000.0, alpha=float(alpha),
                    beta=float(beta), variances=variances,
                    std_resid=eps / np.sqrt(variances),
                    loglik=float(-res.fun))


def ewma_var(returns: np.ndarray, lam: float = EWMA_LAMBDA) -> float:
    """RiskMetrics EWMA variance forecast (flat term structure)."""
    r = np.asarray(returns, dtype=float)
    r = r[np.isfinite(r)]
    eps2 = (r - r.mean()) ** 2
    u = np.empty(len(eps2))
    u[0] = eps2.var() if len(eps2) > 1 else eps2[0]
    if len(eps2) > 1:
        u[1:] = (1 - lam) * eps2[:-1]
    s2 = lfilter([1.0], [1.0, -lam], u)
    return float(lam * s2[-1] + (1 - lam) * eps2[-1])


# -------------------------------------------------------------------- DCC
@dataclass
class DccFit:
    a: float
    b: float
    qbar: np.ndarray             # unconditional correlation target
    r_next: np.ndarray           # forecast correlation matrix, t+1


def _dcc_q_path(z: np.ndarray, a: float, b: float,
                qbar: np.ndarray) -> np.ndarray:
    """Q_t recursion for all t. z: (T, k) standardized residuals."""
    T, k = z.shape
    outer = z[:, :, None] * z[:, None, :]
    u = np.empty((T, k, k))
    u[0] = qbar
    if T > 1:
        u[1:] = (1 - a - b) * qbar + a * outer[:-1]
    return lfilter([1.0], [1.0, -b], u, axis=0)


def _q_to_r(q: np.ndarray) -> np.ndarray:
    d = np.sqrt(np.diagonal(q, axis1=-2, axis2=-1))
    return q / (d[:, :, None] * d[:, None, :])


def fit_dcc(z: np.ndarray) -> DccFit:
    """Two-step DCC(1,1): correlation targeting + Gaussian QMLE for (a, b)."""
    z = np.asarray(z, dtype=float)
    T, k = z.shape
    qbar = np.corrcoef(z, rowvar=False)
    zz = np.sum(z ** 2, axis=1)

    def nll(p: np.ndarray) -> float:
        pers = 0.999 * expit(p[0])
        share = expit(p[1])
        a, b = pers * share, pers * (1 - share)
        r = _q_to_r(_dcc_q_path(z, a, b, qbar))
        try:
            chol = np.linalg.cholesky(r)
        except np.linalg.LinAlgError:
            return 1e12
        # z' R^-1 z via triangular solves, batched
        sol = np.linalg.solve(chol, z[:, :, None])[:, :, 0]
        quad = np.sum(sol ** 2, axis=1)
        logdet = 2.0 * np.sum(np.log(np.diagonal(chol, axis1=-2, axis2=-1)),
                              axis=1)
        return float(0.5 * np.sum(logdet + quad - zz))

    pers0, share0 = 0.97, 0.02 / 0.97
    p0 = np.array([math.log(pers0 / 0.999 / (1 - pers0 / 0.999)),
                   math.log(share0 / (1 - share0))])
    res = minimize(nll, p0, method="BFGS")
    pers = 0.999 * expit(res.x[0])
    share = expit(res.x[1])
    a, b = float(pers * share), float(pers * (1 - share))
    q_path = _dcc_q_path(z, a, b, qbar)
    q_next = ((1 - a - b) * qbar + a * np.outer(z[-1], z[-1])
              + b * q_path[-1])
    d = np.sqrt(np.diag(q_next))
    r_next = q_next / np.outer(d, d)
    return DccFit(a=a, b=b, qbar=qbar, r_next=r_next)


def dcc_hedge_weights(sigma: np.ndarray) -> np.ndarray:
    """Min-variance weights w = Sigma_legs^-1 cov(legs, basket).

    sigma: (k+1, k+1) conditional covariance, basket first, then legs.
    """
    cov = sigma[1:, 0]
    return np.linalg.solve(sigma[1:, 1:], cov)


def clip_weights(w: np.ndarray, lo: float = DCC_CLIP[0],
                 hi: float = DCC_CLIP[1]) -> np.ndarray:
    return np.clip(np.asarray(w, dtype=float), lo, hi)


# -------------------------------------------------------------------- FHS
def fhs_simulate(fit: GarchFit, last_eps: float, horizon: int = 63,
                 n_paths: int = 20_000, seed: int = 20261227) -> np.ndarray:
    """Filtered historical simulation of the horizon log change.

    Standardized residuals are resampled iid (block resampling was
    considered; after GARCH filtering the residuals are approximately
    iid by construction, and blocks would re-inject the vol clustering
    the filter removed — iid is the textbook FHS choice). Vol recursion
    runs pathwise. Returns simulated horizon sums (log points).
    """
    rng = np.random.default_rng(seed)
    pool = fit.std_resid[np.isfinite(fit.std_resid)]
    s2 = np.full(n_paths, fit.next_var(last_eps))
    total = np.zeros(n_paths)
    for _ in range(horizon):
        z = rng.choice(pool, size=n_paths, replace=True)
        eps = np.sqrt(s2) * z
        total += fit.mu + eps
        s2 = fit.omega + fit.alpha * eps ** 2 + fit.beta * s2
    return total


def gaussian_var(mu_daily: float, avg_daily_var: float, horizon: int = 63,
                 q: float = 0.95) -> float:
    """Gaussian horizon VaR_q given mean daily var over the horizon."""
    return float(horizon * mu_daily
                 + norm.ppf(q) * math.sqrt(horizon * avg_daily_var))


def kupiec_lr(exceedances: int, n: int, p: float = 0.05) -> tuple[float, float]:
    """Kupiec unconditional-coverage LR statistic and chi2(1) p-value."""
    x = exceedances
    if n == 0:
        return float("nan"), float("nan")
    ll_null = (n - x) * math.log(1 - p) + (x * math.log(p) if x else 0.0)
    phat = x / n
    ll_alt = ((n - x) * math.log(1 - phat) if x < n else 0.0) \
        + (x * math.log(phat) if x else 0.0)
    lr = float(-2.0 * (ll_null - ll_alt))
    return lr, float(chi2.sf(lr, 1))


def qlike(forecast_var: np.ndarray, realised_var: np.ndarray) -> float:
    f = np.asarray(forecast_var, dtype=float)
    r = np.asarray(realised_var, dtype=float)
    ok = np.isfinite(f) & np.isfinite(r) & (f > 0)
    return float(np.mean(np.log(f[ok]) + r[ok] / f[ok]))


# ------------------------------------------------------------- quarter engine
def _frame(logp: pd.DataFrame, basket: pd.Series,
           legs: list[str]) -> pd.DataFrame:
    frame = pd.DataFrame({"basket": basket})
    for leg in legs:
        frame[leg] = logp[leg]
    frame["BRL"] = logp["BRL"]
    return frame.dropna()


def _hedge_effectiveness(basket_ret: np.ndarray, leg_ret: np.ndarray,
                         w: np.ndarray) -> float:
    """1 - var(net daily)/var(basket daily). Can be negative."""
    net = basket_ret - leg_ret @ w
    vb = np.var(basket_ret, ddof=1)
    return float(1.0 - np.var(net, ddof=1) / vb) if vb > 0 else np.nan


def run_garch_quarters(logp: pd.DataFrame, basket: pd.Series,
                       cfg: GarchConfig | None = None) -> pd.DataFrame:
    """One row per quarterly decision point; same calendar as cfo.py.

    All formation quantities use returns with date <= decision date
    (expanding window for vol models, trailing 252d for the OLS
    comparator, matching the CFO protocol).
    """
    cfg = cfg or GarchConfig()
    cfo_cfg = cfg.cfo
    legs = cfo_cfg.legs
    frame = _frame(logp, basket, legs)
    rets = frame[["basket"] + legs].diff()
    basket_ret = rets["basket"]
    leg_ret = rets[legs]

    rows = []
    n = len(frame)
    t = cfo_cfg.formation - 1
    garch_vol_history: list[float] = []
    ewma_vol_history: list[float] = []
    while t + cfo_cfg.horizon < n:
        end = t + cfo_cfg.horizon
        # Expanding formation returns: return rows 1..t (known at t).
        form_exp = rets.iloc[1:t + 1]
        form_252 = rets.iloc[t - cfo_cfg.formation + 2:t + 1]
        basket_change = float(frame["basket"].iloc[end]
                              - frame["basket"].iloc[t])
        leg_changes = (frame[legs].iloc[end] - frame[legs].iloc[t]).values
        quarter_rets = rets.iloc[t + 1:end + 1]

        # --- OLS comparators (252d = CFO protocol; expanding = control)
        w_ols = _min_variance_weights(basket_ret.iloc[t - 251:t + 1],
                                      leg_ret.iloc[t - 251:t + 1])
        w_ols_exp = _min_variance_weights(form_exp["basket"],
                                          form_exp[legs])

        # --- Univariate GARCH per series (expanding) + DCC
        fits = [fit_garch(form_exp[c].values) for c in ["basket"] + legs]
        z = np.column_stack([f.std_resid for f in fits])
        dcc = fit_dcc(z)
        last_eps = np.array([form_exp[c].values[-1] - f.mu
                             for c, f in zip(["basket"] + legs, fits)])
        cond_sd = np.sqrt([f.next_var(e) for f, e in zip(fits, last_eps)])
        sigma = dcc.r_next * np.outer(cond_sd, cond_sd)
        w_dcc = dcc_hedge_weights(sigma)
        w_dcc_shrunk = (1 - DCC_SHRINKAGE) * w_dcc + DCC_SHRINKAGE * w_ols
        w_dcc_clipped = clip_weights(w_dcc)

        # --- Vol forecasts (basket, 63d-ahead average daily variance)
        bfit = fits[0]
        bret = form_exp["basket"].values
        garch_avg_var = bfit.avg_var_forecast(last_eps[0], cfo_cfg.horizon)
        ewma_v = ewma_var(bret)
        rv63 = float(np.var(bret[-63:]))
        rv252 = float(np.var(bret[-252:]))
        realised_var = float(np.var(quarter_rets["basket"].values))
        garch_vol_ann = math.sqrt(garch_avg_var * TRADING_DAYS)
        ewma_vol_ann = math.sqrt(ewma_v * TRADING_DAYS)

        # Coverage scaling: target = 0.5 * mean forecast vol seen so far
        # (including current, known at decision) -> avg coverage ~50%.
        garch_vol_history.append(garch_vol_ann)
        ewma_vol_history.append(ewma_vol_ann)
        cov_garch = float(np.clip(
            0.5 * np.mean(garch_vol_history) / garch_vol_ann,
            *COVERAGE_BOUNDS))
        cov_ewma = float(np.clip(
            0.5 * np.mean(ewma_vol_history) / ewma_vol_ann,
            *COVERAGE_BOUNDS))

        # --- FHS buffers: basket + net at fixed 50/100 (OLS weights)
        sims = fhs_simulate(bfit, last_eps[0], cfo_cfg.horizon,
                            cfg.fhs_paths, cfg.seed)
        fhs_var95, fhs_cvar95 = var_cvar(sims, 0.95)
        net_buffers = {}
        for cov in (0.5, 1.0):
            net_ret = (form_exp["basket"].values
                       - cov * (form_exp[legs].values @ w_ols))
            nfit = fit_garch(net_ret)
            nsims = fhs_simulate(nfit, net_ret[-1] - nfit.mu,
                                 cfo_cfg.horizon, cfg.fhs_paths, cfg.seed)
            net_buffers[cov] = var_cvar(nsims, 0.95)

        # Static historical buffer: 95th pct of 63d rolling sums of
        # basket returns inside the formation window (expanding).
        roll63 = pd.Series(bret).rolling(cfo_cfg.horizon).sum().dropna()
        static_var95 = float(roll63.quantile(0.95)) if len(roll63) else np.nan

        row = {
            "decision_date": frame.index[t],
            "quarter_end_date": frame.index[end],
            "formation_returns": len(form_exp),
            "basket_change": basket_change,
            "realised_var_daily": realised_var,
            "realised_vol_ann": math.sqrt(realised_var * TRADING_DAYS),
            # GARCH params (basket) + DCC params
            "garch_mu": bfit.mu, "garch_omega": bfit.omega,
            "garch_alpha": bfit.alpha, "garch_beta": bfit.beta,
            "garch_persistence": bfit.persistence,
            "dcc_a": dcc.a, "dcc_b": dcc.b,
            # vol forecasts (daily variance + annualised vol)
            "fc_var_garch": garch_avg_var, "fc_var_ewma": ewma_v,
            "fc_var_rv63": rv63, "fc_var_rv252": rv252,
            "fc_vol_garch_ann": garch_vol_ann,
            "fc_vol_ewma_ann": ewma_vol_ann,
            "cond_vol_next_ann": float(cond_sd[0] * math.sqrt(TRADING_DAYS)),
            # coverage scaling
            "coverage_garch_scaled": cov_garch,
            "coverage_ewma_scaled": cov_ewma,
            # FHS / buffers (basket change)
            "fhs_var95": fhs_var95, "fhs_cvar95": fhs_cvar95,
            # mu=0 sensitivity: FHS/Gaussian buffers shift by -horizon*mu
            # exactly; extrapolating formation drift hurt early quarters.
            "fhs_var95_mu0": fhs_var95 - cfo_cfg.horizon * bfit.mu,
            "gauss_garch_var95": gaussian_var(bfit.mu, garch_avg_var,
                                              cfo_cfg.horizon),
            "gauss_ewma_var95": gaussian_var(bfit.mu, ewma_v,
                                             cfo_cfg.horizon),
            "static_hist_var95": static_var95,
            "fhs_var95_net50": net_buffers[0.5][0],
            "fhs_cvar95_net50": net_buffers[0.5][1],
            "fhs_var95_net100": net_buffers[1.0][0],
            "fhs_cvar95_net100": net_buffers[1.0][1],
        }
        # Hedge variants: change, weights, effectiveness in/out
        variants = {"ols252": w_ols, "ols_exp": w_ols_exp, "dcc": w_dcc,
                    "dcc_shrunk": w_dcc_shrunk, "dcc_clipped": w_dcc_clipped}
        for name, w in variants.items():
            row[f"hedge_change_{name}"] = float(w @ leg_changes)
            row[f"weight_sum_{name}"] = float(w.sum())
            row[f"max_abs_weight_{name}"] = float(np.max(np.abs(w)))
            row[f"eff_in_{name}"] = _hedge_effectiveness(
                form_252["basket"].values, form_252[legs].values, w)
            row[f"eff_out_{name}"] = _hedge_effectiveness(
                quarter_rets["basket"].values, quarter_rets[legs].values, w)
            for leg, wi in zip(legs, w):
                row[f"w_{name}_{leg}"] = float(wi)
        rows.append(row)
        t += cfo_cfg.step
    return pd.DataFrame(rows)


def run_monthly_calibration(logp: pd.DataFrame, basket: pd.Series,
                            cfg: GarchConfig | None = None) -> pd.DataFrame:
    """Monthly-start (21d) FHS buffer calibration supplement.

    Overlapping 63d outcomes are dependent — exceedance counts are
    descriptive, Kupiec p-values nominal only. Labelled as such wherever
    reported.
    """
    cfg = cfg or GarchConfig()
    cfo_cfg = cfg.cfo
    frame = _frame(logp, basket, cfo_cfg.legs)
    basket_ret = frame["basket"].diff()
    rows = []
    n = len(frame)
    t = cfo_cfg.formation - 1
    while t + cfo_cfg.horizon < n:
        end = t + cfo_cfg.horizon
        bret = basket_ret.iloc[1:t + 1].values
        fit = fit_garch(bret)
        sims = fhs_simulate(fit, bret[-1] - fit.mu, cfo_cfg.horizon,
                            cfg.fhs_paths, cfg.seed)
        var95, cvar95 = var_cvar(sims, 0.95)
        rows.append({
            "decision_date": frame.index[t],
            "basket_change": float(frame["basket"].iloc[end]
                                   - frame["basket"].iloc[t]),
            "fhs_var95": var95, "fhs_cvar95": cvar95,
            "fhs_var95_mu0": var95 - cfo_cfg.horizon * fit.mu,
            "gauss_garch_var95": gaussian_var(
                fit.mu, fit.avg_var_forecast(bret[-1] - fit.mu,
                                             cfo_cfg.horizon),
                cfo_cfg.horizon),
        })
        t += 21
    return pd.DataFrame(rows)
