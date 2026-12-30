"""Quarterly steel purchase, scrap credit and currency exposure scenarios."""
from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import pandas as pd

SERIES = {
    "sheet": "WPU101707",
    "bundles": "WPU10121192",
    "steel": "WPU1017",
    "scrap": "WPU1012",
    "fx": "EXBZUS",
}


def load_monthly(cache: Path, refresh: bool = False) -> pd.DataFrame:
    """Read monthly FRED levels, retaining gaps. Cache only validated downloads."""
    cache.mkdir(exist_ok=True, parents=True)
    columns = {}
    for name, code in SERIES.items():
        path = cache / f"{code}.csv"
        if refresh or not path.exists():
            with urlopen(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={code}",
                         timeout=45) as response:
                raw = response.read()
        else:
            raw = path.read_bytes()
        data = pd.read_csv(BytesIO(raw), index_col="observation_date", parse_dates=True)
        if list(data) != [code] or data.empty or not isinstance(data.index, pd.DatetimeIndex):
            raise ValueError(f"Unexpected data for {code}")
        levels = pd.to_numeric(data[code])
        levels.index = levels.index.to_period("M")
        valid = levels.dropna()
        if (levels.index.has_duplicates or valid.empty or
                not np.isfinite(valid).all() or (valid <= 0).any()):
            raise ValueError(f"Invalid monthly observations for {code}")
        columns[name] = levels
        if refresh or not path.exists():
            path.write_bytes(raw)
    return pd.DataFrame(columns).sort_index()


def quarterly_changes(monthly: pd.DataFrame) -> pd.DataFrame:
    """Compare adjacent complete calendar quarters. Never skip across a missing month."""
    months = monthly.loc[:, list(SERIES)]
    if months.index.has_duplicates or months.index.freqstr != "M":
        raise ValueError("Expected unique monthly periods")
    calendar = pd.period_range(months.index.min(), months.index.max(), freq="M")
    groups = months.reindex(calendar).groupby(calendar.asfreq("Q"))
    levels = groups.mean().where(groups.count() == 3)
    return levels.pct_change(fill_method=None).dropna()


@dataclass(frozen=True)
class Exposure:
    steel_share: float  # fraction of gross baseline spend before scrap credits
    credit: float       # baseline scrap receipts / baseline steel purchases
    usd_share: float    # fraction of both flows linked to USD/BRL


@dataclass(frozen=True)
class Cover:
    long: float = 0
    short: float = 0
    fx: float = 0


def policies(mix: Exposure, coverage: float) -> dict[str, Cover]:
    h = coverage
    return {
        "open": Cover(),
        "steel": Cover(h),
        "steel_fx": Cover(h, 0, h),
        "net_steel_fx": Cover(h * (1 - mix.credit), 0, h),
        "spread": Cover(h, h),
        "spread_fx": Cover(h, h, h),
    }


def cost_change(q: pd.DataFrame, mix: Exposure, hedge: Cover,
                carry_bps: float = 0) -> pd.Series:
    """Change in BRL per unit of prior gross spend, including gross-notional costs."""
    w, r, u = mix.steel_share, mix.credit, mix.usd_share
    if not all(0 <= v <= 1 for v in (w, r, u, hedge.long, hedge.short, hedge.fx)):
        raise ValueError("Shares and hedge fractions must be in [0, 1]")
    if not np.isfinite(carry_bps) or carry_bps < 0:
        raise ValueError("Expected finite nonnegative carry")
    fx = u * q.fx
    metals = q.sheet - r * q.bundles
    offset = hedge.long * q.steel - r * hedge.short * q.scrap
    gross = hedge.long + r * hedge.short + hedge.fx * (1 - r) * u
    return w * ((metals - offset) * (1 + fx) + (1 - hedge.fx) * (1 - r) * fx
                + gross * carry_bps / 10_000)


def metrics(cost: pd.Series) -> dict:
    if len(cost) < 2 or not np.isfinite(cost).all():
        raise ValueError("Need at least two finite quarterly changes")
    return dict(n=len(cost), mean=cost.mean(), sd=cost.std(), mae=cost.abs().mean(),
                p95=cost.quantile(.95), tail_mean=cost.nlargest(int(np.ceil(.05*len(cost)))).mean(),
                worst=cost.max(), worst_period=str(cost.idxmax()))


def evaluate(q: pd.DataFrame, mixes: list[Exposure], coverage: float,
             costs: list[float]) -> pd.DataFrame:
    rows = []
    for mix, cost in product(mixes, costs):
        for name, cover in policies(mix, coverage).items():
            change = cost_change(q, mix, cover, cost)
            rows.append({**vars(mix), "policy": name, **vars(cover),
                         "carry_bps": cost, **metrics(change)})
    return pd.DataFrame(rows)
