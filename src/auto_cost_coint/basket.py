"""Auto input-cost basket (illustrative, chain-balanced).

Basket log-level = mean over the 4 cost chains of (mean log price in chain).
Each chain gets 25% regardless of member count, so the 5-member energy chain
does not dominate. This is NOT GM's or any OEM's actual bill of materials;
it is a transparent research index. Implied per-ticker weights are exported
by basket_weights().
"""
from __future__ import annotations

import pandas as pd

from .universe import COMMODITY_CHAINS


def basket_weights() -> dict[str, float]:
    w: dict[str, float] = {}
    for members in COMMODITY_CHAINS.values():
        for t in members:
            w[t] = 0.25 / len(members)
    return w


def cost_basket(logp: pd.DataFrame) -> pd.Series:
    chain_means = []
    for members in COMMODITY_CHAINS.values():
        cols = [t for t in members if t in logp.columns]
        chain_means.append(logp[cols].mean(axis=1, skipna=False))
    basket = pd.concat(chain_means, axis=1).mean(axis=1, skipna=False)
    basket.name = "AUTO_COST_BASKET"
    return basket
