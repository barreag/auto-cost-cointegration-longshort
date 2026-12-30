"""Independent long/short tests for vehicle inputs and listed suppliers."""
from itertools import combinations

import numpy as np
import pandas as pd

from .backtest import BacktestConfig, _select_pairs
from .universe import commodity_pairs

SUPPLIERS = ("MGA", "LEA", "BWA", "ALV", "APTV", "GT", "GNTX")
METALS = {"HRC=F": ("NUE", "STLD", "CLF"), "ALI=F": ("AA", "CENX"),
          "HG=F": ("FCX", "SCCO")}
SPLIT = pd.Timestamp("2023-01-01")
BASE = (10, .02)
STRESS = (25, .05)


def candidates():
    for y, x, _ in commodity_pairs():
        yield "commodity", y, x
    yield "oil funds", "USO", "BNO"
    for y, x in combinations(SUPPLIERS, 2):
        yield "supplier peers", y, x
    for material, producers in METALS.items():
        for y, x in combinations(producers, 2):
            yield "producer peers", y, x
        for y in producers:
            yield "producer/input", y, material
    for ticker, inputs in {"MGA": ("HRC=F", "ALI=F"), "LEA": ("HRC=F", "HG=F"),
                           "BWA": ("HRC=F", "ALI=F"), "ALV": ("HRC=F",),
                           "APTV": ("HG=F",), "GT": ("CL=F", "BZ=F")}.items():
        for x in inputs:
            yield "supplier/input", ticker, x


def signals(z, start, end, cfg, *, observed_stop=None):
    """Index i is a closing signal, i+1 is the fill. End is exclusive."""
    stop = end - 2 if observed_stop is None else min(end - 2, observed_stop)
    side = 0
    blocked = False
    for i in range(start - 1, stop):
        level = z[i]
        if side:
            if not np.isfinite(level) or abs(level) >= cfg.stop_z:
                reason = "stop"
                blocked = True
            elif side * level <= cfg.exit_z:
                reason = "mean"
            else:
                continue
            yield entry, i + 1, side, reason
            side = 0
        elif not np.isfinite(level) or abs(level) >= cfg.stop_z:
            blocked = True
        elif abs(level) < cfg.entry_z:
            blocked = False
        elif not blocked:
            side = np.sign(level)
            entry = i + 1
    if side:
        yield entry, end - 1, side, "time"


def trade_path(prices, *, beta, side, symbols, fx_symbols=()):
    """Mark fixed quantities against starting gross capital, including both fills."""
    weights = side * np.array([-1., beta]) / (1 + beta)
    relative = prices.to_numpy() / prices.iloc[0].to_numpy()
    # An increase in local units per USD means a loss on the local currency.
    # Reverse the quote-leg position and value local currency inventory in USD.
    for leg, symbol in enumerate(symbols):
        if symbol in fx_symbols:
            relative[:, leg] = 1 / relative[:, leg]
            weights[leg] *= -1
    gross = (relative - 1) @ weights
    turnover = np.ones(len(prices))
    turnover[-1] += relative[-1] @ abs(weights)
    borrow = np.zeros(len(prices))
    for leg, symbol in enumerate(symbols):
        if weights[leg] < 0 and not symbol.endswith("=F") and symbol not in fx_symbols:
            days = np.diff(prices.index.values) / np.timedelta64(1, "D")
            borrow[1:] += np.cumsum(days * relative[:-1, leg] * -weights[leg] / 365)
    paths = [gross] + [gross - bps / 1e4 * turnover - rate * borrow
                       for bps, rate in [BASE, STRESS]]
    return np.column_stack(paths), turnover[-1], borrow[-1]


def run_pair(prices, y, x, cfg=None, offset=0):
    cfg = cfg or BacktestConfig()
    if not 0 <= offset < cfg.trade:
        raise ValueError("Offset outside trading window")
    pair = prices[[y, x]].dropna()
    logp = np.log(pair.where(pair > 0))
    trades, windows = [], []
    start = max(cfg.formation, pair.index.searchsorted("2016-01-01"))
    split = pair.index.searchsorted(SPLIT)
    marks = pd.DataFrame(1., index=pair.index[start:], columns=["gross", "net", "stress"])
    capital = np.ones(3)
    cursor = start
    for stop in [split, len(pair)]:
        # Shift the refit schedule without moving either sample boundary.
        boundaries = list(range(start + offset, stop, cfg.trade))
        if offset and start < stop:
            boundaries.insert(0, start)
        for t, end in zip(boundaries, boundaries[1:] + [stop]):
            form = logp.iloc[t - cfg.formation:t]
            fits = _select_pairs(form, [(y, x)], cfg)
            windows.append(dict(start=pair.index[t], end=pair.index[end-1],
                                eligible=bool(fits), **(fits[0] if fits else dict(y=y, x=x))))
            if not fits:
                continue
            fit = fits[0]
            z = ((logp[y] - fit["alpha"] - fit["beta"] * logp[x] - fit["mean"])
                 / fit["std"]).to_numpy()
            for a, b, sign, reason in signals(z, t, end, cfg):
                px = pair.iloc[a:b+1]
                if (px <= 0).any().any():
                    raise ValueError(f"Nonpositive active price in {y}/{x} at {px.index[0]}")
                path, turnover, borrow = trade_path(px, beta=fit["beta"], side=sign,
                                                    symbols=(y, x))
                marks.loc[pair.index[cursor:a]] = capital
                marks.loc[px.index] = capital * (1 + path)
                capital = capital * (1 + path[-1])
                cursor = b + 1
                wy = 1 / (1 + fit["beta"])
                trades.append(dict(y=y, x=x, signal=pair.index[a-1], entry=pair.index[a],
                                   exit=pair.index[b], reason=reason, z=z[a-1], beta=fit["beta"],
                                   long=y if sign < 0 else x, short=x if sign < 0 else y,
                                   long_weight=wy if sign < 0 else 1-wy, turnover=turnover,
                                   borrow_cost=borrow * BASE[1], gross=path[-1, 0],
                                   net=path[-1, 1], stress=path[-1, 2]))
        start = max(start, stop)
    marks.loc[pair.index[cursor:]] = capital
    return pd.DataFrame(trades), pd.DataFrame(windows), marks


def summarize(group, y, x, trades, windows, marks):
    if marks.empty:
        raise ValueError(f"Insufficient prices for {y}/{x}")
    tr = trades if len(trades) else pd.DataFrame(columns=["entry", "net"])
    early = tr[tr.entry < SPLIT].net.to_numpy(dtype=float)
    late = tr[tr.entry >= SPLIT].net.to_numpy(dtype=float)
    net = np.r_[early, late]
    early_return = (1 + early).prod() - 1
    late_return = (1 + late).prod() - 1
    without_best = (1 + np.sort(net)[:-1]).prod() - 1
    qualified = len(early) >= 10 and early_return > 0
    robust = (qualified and len(late) >= 5 and late_return > 0 and
              marks.stress.iloc[-1] > 1 and without_best > 0)
    drawdown = marks.net / marks.net.cummax().clip(lower=1) - 1
    return dict(group=group, y=y, x=x, start=marks.index[0], end=marks.index[-1],
                windows=len(windows), eligible=int(windows.eligible.sum()), trades=len(net),
                wins=int((net > 0).sum()), win_rate=(net > 0).mean() if len(net) else np.nan,
                gross=marks.gross.iloc[-1]-1, net=marks.net.iloc[-1]-1,
                stress=marks.stress.iloc[-1]-1, max_drawdown=drawdown.min(),
                early_trades=len(early), early_net=early_return,
                late_trades=len(late), late_net=late_return, net_without_best=without_best,
                early_screen=qualified, passes=robust)
