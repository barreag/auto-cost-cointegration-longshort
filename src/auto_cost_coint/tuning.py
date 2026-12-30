"""Tune four long/short pairs using only the pre-2023 segment for selection."""
from dataclasses import dataclass, replace
from itertools import product

import numpy as np
import pandas as pd

from .backtest import BacktestConfig, _select_pairs
from .pairs import SPLIT, signals, trade_path

PAIRS = (("LEA", "CPER"), ("LEA", "HG=F"), ("CL=F", "BZ=F"), ("MGA", "BWA"))
PARAMS = ("formation", "trade", "entry_z", "exit_z", "p_threshold")
RULES = [BacktestConfig(**dict(zip(PARAMS, values))) for values in
         product((252, 126), (63, 21), (2., 1.75, 1.5), (.5, 1.), (.10, .20))]
# The first rule is the original strategy. All schedules share one trading start.
BASELINE = 0


@dataclass
class Replay:
    stats: dict
    trades: list
    equity: pd.Series


class NonpositiveTradePrice(ValueError):
    """A positive-price strategy encountered a nonpositive mark during a trade."""


class PairHistory:
    """Reuse trailing fits across rules. Caches are local to one price history."""
    def __init__(self, prices, y, x, *, fx_symbols=()):
        self.y, self.x = y, x
        self.fx_symbols = fx_symbols
        self.pair = prices[[y, x]].dropna()
        self.logp = np.log(self.pair.where(self.pair > 0))
        self.start = max(252, self.pair.index.searchsorted("2016-01-01"))
        self.split = self.pair.index.searchsorted(SPLIT)
        self.fits = {}
        self.paths = {}

    def fit(self, t, n):
        if (t, n) not in self.fits:
            # Apply the stricter p-value cutoff in replay, after fitting once.
            cfg = BacktestConfig(formation=n, p_threshold=.20)
            selected = _select_pairs(self.logp.iloc[t-n:t], [(self.y, self.x)], cfg)
            if selected:
                fit = selected[0]
                z = ((self.logp[self.y] - fit["alpha"] - fit["beta"] * self.logp[self.x]
                      - fit["mean"]) / fit["std"]).to_numpy()
                self.fits[t, n] = (fit, z)
            else:
                self.fits[t, n] = None
        return self.fits[t, n]

    def replay(self, rule, phase, period, *, delay=0, equal_dollars=False,
               formation=None, z_window=None, daily_z=False, bounds=None, windows_at=None):
        cfg = RULES[rule]
        if formation is not None:
            cfg = replace(cfg, formation=formation)
        if cfg.formation < 3 or (z_window is not None and not 2 <= z_window <= cfg.formation):
            raise ValueError("Invalid cointegration or z-score window")
        if daily_z and z_window is None:
            raise ValueError("Daily z-scores require an explicit window")
        if phase not in (0, 1, 2) or delay not in (0, 1):
            raise ValueError("Invalid schedule or execution delay")
        if bounds is None:
            start, stop = {"earlier": (252, len(self.pair)), "train": (self.start, self.split),
                           "test": (self.split, len(self.pair))}[period]
        else:
            start, stop = self.pair.index.searchsorted(list(bounds))
        required = max(cfg.formation, z_window + 1) if daily_z else cfg.formation
        if stop <= start or start < required:
            raise ValueError(f"Insufficient history for {period}")
        dates = self.pair.index
        offset = phase * cfg.trade // 3
        boundaries = sorted({start, *range(start + offset, stop, cfg.trade), stop})
        equity = np.ones(stop - start)
        capital = np.ones(3)
        cursor = start
        trades = []
        eligible = 0
        for t, end in zip(boundaries, boundaries[1:]):
            fit_window, signal_window = (cfg.formation, z_window) if windows_at is None else windows_at(dates[t-1])
            if windows_at is not None and (
                fit_window < 3 or fit_window > t
                or (signal_window is not None and not 2 <= signal_window <= fit_window)
                or (daily_z and (signal_window is None or signal_window >= t))
            ):
                raise ValueError(f"Invalid adaptive windows at {dates[t]}")
            fitted = self.fit(t, fit_window)
            if fitted is None or fitted[0]["p"] >= cfg.p_threshold:
                continue
            fit, z = fitted
            eligible += 1
            if daily_z:
                # Only signals from t-1 through end-3 can generate a fill.
                # Keep the refit hedge ratio and exclude the signal close from
                # the rolling mean and standard deviation used to score it.
                recent = pd.Series(z[t-signal_window-1:end-2])
                prior = recent.shift().rolling(signal_window)
                std = prior.std()
                scaled = (recent - prior.mean()) / std.where(std > 0)
                z = np.full_like(z, np.nan)
                z[t-1:end-2] = scaled.iloc[signal_window:].to_numpy()
            elif signal_window is not None and signal_window != fit_window:
                recent = z[t-signal_window:t]
                std = recent.std(ddof=1)
                if not np.isfinite(std) or std <= 0:
                    continue
                z = (z - recent.mean()) / std
            for a, b, sign, reason in signals(z, t, end, cfg):
                # Delay both signal fills, preserving scheduled liquidation.
                signal_date = dates[a-1]
                level = z[a-1]
                a, b = a + delay, min(b + delay, end - 1)
                if a >= b:
                    continue
                beta = 1. if equal_dollars else fit["beta"]
                key = (a, b, sign, beta)
                if key not in self.paths:
                    px = self.pair.iloc[a:b+1]
                    if (px <= 0).any().any():
                        raise NonpositiveTradePrice(f"Nonpositive active price {self.y}/{self.x} "
                                                    f"for trade entered {dates[a].date()}")
                    self.paths[key] = trade_path(px, beta=beta, side=sign,
                                                 symbols=(self.y, self.x),
                                                 fx_symbols=self.fx_symbols)
                path, turnover, borrow = self.paths[key]
                equity[cursor-start:a-start] = capital[1]
                equity[a-start:b+1-start] = capital[1] * (1 + path[:, 1])
                cursor = b + 1
                capital *= 1 + path[-1]
                trades.append(dict(signal=signal_date, entry=dates[a], exit=dates[b], reason=reason,
                                   z=level, beta=beta, days=b-a,
                                   long=self.y if sign < 0 else self.x,
                                   short=self.x if sign < 0 else self.y,
                                   long_weight=(1 if sign < 0 else beta)/(1+beta),
                                   gross=path[-1, 0], net=path[-1, 1], stress=path[-1, 2],
                                   turnover=turnover, borrow_years=borrow))
        equity[cursor-start:] = capital[1]
        returns = np.array([r["net"] for r in trades])
        stats = dict(pair=f"{self.y}/{self.x}", rule=rule, period=period, phase=phase,
                     offset=offset, **{k: getattr(cfg, k) for k in PARAMS},
                     eligible=eligible, trades=len(trades), gross=capital[0]-1,
                     net=capital[1]-1, stress=capital[2]-1,
                     without_best=(1 + np.sort(returns)[:-1]).prod()-1,
                     max_drawdown=(equity / np.maximum.accumulate(equity).clip(1)-1).min(),
                     wins=int((returns > 0).sum()), exposure=sum(r["days"] for r in trades)/(stop-start),
                     turnover=sum(r["turnover"] for r in trades))
        return Replay(stats, trades, pd.Series(equity, index=dates[start:stop]))


def select(train):
    """More trades and higher net on the median calendar, then maximize stressed net."""
    if set(train.period) != {"train"} or train.pair.nunique() != 1:
        raise ValueError("Selection requires one pair and training data only")
    scores = train.groupby("rule")[["trades", "net", "stress"]].median()
    original = scores.loc[BASELINE]
    valid = scores[(scores.trades > original.trades) & (scores.trades >= 8)
                   & (scores.net > original.net) & (scores.stress > 0)]
    if valid.empty:
        return BASELINE
    return int(valid.sort_values(["stress", "net"], ascending=False).index[0])
