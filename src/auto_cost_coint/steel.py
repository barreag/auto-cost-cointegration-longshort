"""Steel procurement replay. All figures are fractions of prior gross spending."""
from __future__ import annotations

from itertools import product

import numpy as np
import pandas as pd
from statsmodels.tsa.stattools import coint

from .procurement import SERIES, Cover, Exposure, cost_change, metrics, policies

STEPS = (0., .25, .5, .75, 1.)
# Prefer fewer legs and lower coverage in exact ties (including absent exposures).
GRID = np.array(sorted(product(STEPS, repeat=3),
                       key=lambda v: (np.count_nonzero(v), sum(v), v)))
MIXES = [Exposure(1, r, u) for r, u in product((0, .05, .1, .15), (0, .5, 1))]
GAP = 2
STRESSES = pd.DataFrame.from_dict({
    # sheet, bundles, steel mill, scrap index, BRL per USD
    "sheet_premium": [.35, .05, .10, .05, 0],
    "scrap_collapse": [0, -.40, 0, -.35, 0],
    "scrap_basis_break": [0, -.30, 0, .10, 0],
    "brl_weakens": [0, 0, 0, 0, .25],
    "joint_squeeze": [.30, -.20, .20, -.10, .20],
    "steel_reversal": [-.20, -.20, -.35, -.20, -.10],
}, orient="index", columns=list(SERIES))


def read_changes(path) -> pd.DataFrame:
    q = pd.read_csv(path, index_col="quarter", float_precision="round_trip")
    q.index = pd.PeriodIndex(q.index, freq="Q")
    q = q[list(SERIES)]
    if (q.empty or not np.all(np.diff(q.index.asi8) == 1)
            or not np.isfinite(q.values).all() or (q.values <= -1).any()):
        raise ValueError("Expected contiguous quarterly simple changes above -100%")
    return q


def cash_matrix(q, mix, bps):
    """The model is affine in cover. Use the same cash flows as the pilot."""
    base = cost_change(q, mix, Cover(), bps)
    legs = [cost_change(q, mix, Cover(*v), bps) - base for v in np.eye(3)]
    return np.column_stack([base, *legs])


def apply_cover(cash, cover):
    return cash[:, 0] + (cash[:, 1:] * cover).sum(axis=1)


def replay(q, bps, start="2015Q1"):
    """Yield per-mix paths and all grid scores. Select only on lagged squared changes."""
    first = q.index.get_loc(pd.Period(start, freq="Q"))
    if first < 20 + GAP or len(q) - first < 2:
        raise ValueError("Need 20 training changes, publication gap and two test changes")
    cash = np.stack([cash_matrix(q, m, bps) for m in MIXES])
    paths = cash[:, :, :1] + cash[:, :, 1:] @ GRID.T
    available = np.arange(first, len(q)) - GAP
    # End-exclusive count. No future or gap-quarter outcome enters any selector.
    mse = np.cumsum(paths**2, axis=1)[:, available - 1, :] / available[None, :, None]
    robust = GRID[mse.max(axis=0).argmin(axis=1)]
    no_short = np.flatnonzero(GRID[:, 1] == 0)
    for i, mix in enumerate(MIXES):
        fixed = policies(mix, .75)
        fixed.update({"steel_100": Cover(1), "steel_fx_100": Cover(1, 0, 1),
                      "spread_fx_100": Cover(1, 1, 1)})
        choices = {key: np.tile([v.long, v.short, v.fx], (len(available), 1))
                   for key, v in fixed.items()}
        choices["frozen"] = np.tile(robust[0], (len(available), 1))
        choices["robust"] = robust
        choices["tailored"] = GRID[mse[i].argmin(axis=1)]
        choices["tailored_no_short"] = GRID[no_short][mse[i][:, no_short].argmin(axis=1)]
        grid = pd.DataFrame(GRID, columns=["long", "short", "fx"])
        grid["train_rmse"] = np.sqrt(mse[i, 0])
        test = paths[i, first:]
        grid["test_rmse"] = np.sqrt((test**2).mean(axis=0))
        grid["test_p95"] = np.quantile(test, .95, axis=0)
        grid["test_worst"] = test.max(axis=0)
        yield mix, cash[i, first:], choices, grid


def resample_indices(n, draws=2000, block=4, seed=7316):
    """Paired circular blocks, shared by all policies. Conditional on fitted paths."""
    rng = np.random.default_rng(seed)
    starts = rng.integers(n, size=(draws, (n + block - 1) // block))
    return ((starts[:, :, None] + np.arange(block)) % n).reshape(draws, -1)[:, :n]


def rmse(values, axis=None):
    return np.sqrt(np.mean(values**2, axis=axis))


def compare(index, cash, choices, indices):
    """Report paired RMSE differences versus the pilot's fixed steel + FX policy."""
    net = {key: apply_cover(cash, cover) for key, cover in choices.items()}
    ref = net["steel_fx"]
    boot_ref = rmse(ref[indices], axis=1)
    rows = []
    for name, values in net.items():
        diff = rmse(values[indices], axis=1) - boot_ref
        lo, hi = np.quantile(diff, [.025, .975])
        rows.append(dict(policy=name, **metrics(pd.Series(values, index=index)),
                         rmse=rmse(values), delta_rmse=rmse(values)-rmse(ref),
                         delta_low=lo, delta_high=hi))
    return pd.DataFrame(rows), pd.DataFrame(net, index=index)


def sensitivity(index, net, indices):
    """Fixed-position size errors and matched scrap comparison, per steel dollar."""
    rows = []
    for usage in (.7, 1., 1.3):
        # Actual volume changes the physical price variance only. Existing hedge
        # amounts, cost and the planned-spend denominator remain unchanged.
        physical = net.open.to_numpy() * usage
        base = net.steel_fx_100.to_numpy() + (usage - 1) * net.open.to_numpy()
        for name in ("open", "steel_fx", "steel_fx_100", "spread_fx_100"):
            values = physical + (net[name] - net.open).to_numpy()
            diff = rmse(values[indices], 1) - rmse(base[indices], 1)
            lo, hi = np.quantile(diff, [.025, .975])
            rows.append(dict(usage=usage, policy=name, rmse=rmse(values),
                             rmse_ex_2021=rmse(values[index.year != 2021]),
                             delta_vs_full=rmse(values) - rmse(base), low=lo, high=hi,
                             p95=np.quantile(values, .95), worst=values.max()))
    return pd.DataFrame(rows)


def relationships(q):
    """Exploratory diagnostics only. Reconstruct quarterly log levels up to a constant."""
    logs = np.log1p(q).cumsum()
    pairs = [("sheet", "steel"), ("bundles", "scrap"), ("sheet", "bundles")]
    rows = []
    for window, sample in [("pre_2015", logs.loc[:"2014Q4"]),
                           ("since_2015", logs.loc["2015Q1":]), ("all", logs)]:
        for y, x in pairs:
            _, p, _ = coint(sample[y], sample[x], trend="c", maxlag=4, autolag="aic")
            changes = q.loc[sample.index]
            rows.append(dict(window=window, n=len(sample), y=y, x=x,
                             change_corr=changes[y].corr(changes[x]), eg_p=p))
    df = pd.DataFrame(rows)
    df["bonferroni_p"] = (df.eg_p * len(df)).clip(upper=1)
    return df
