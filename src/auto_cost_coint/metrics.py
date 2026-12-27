"""Performance metrics. Expectancy, cumulative return and Sharpe are always
reported together — a positive cumulative return alone proves nothing."""
from __future__ import annotations

import numpy as np
import pandas as pd

TRADING_DAYS = 252


def summarise(daily_returns: pd.Series, turnover: pd.Series | None = None,
              trade_pnls: list[float] | None = None) -> dict:
    r = daily_returns.dropna()
    if len(r) == 0:
        return {"n_days": 0}
    equity = (1 + r).cumprod()
    years = len(r) / TRADING_DAYS
    vol = float(r.std() * np.sqrt(TRADING_DAYS))
    sharpe = float(r.mean() / r.std() * np.sqrt(TRADING_DAYS)) if r.std() > 0 else 0.0
    drawdown = equity / equity.cummax() - 1
    out = {
        "n_days": int(len(r)),
        "cumulative_return": float(equity.iloc[-1] - 1),
        "annualised_return": float(equity.iloc[-1] ** (1 / years) - 1) if years > 0 else np.nan,
        "annualised_volatility": vol,
        "sharpe": sharpe,
        "max_drawdown": float(drawdown.min()),
        "hit_rate_days": float((r > 0).mean()),
        "expectancy_per_day": float(r.mean()),
        "avg_daily_turnover": float(turnover.mean()) if turnover is not None else np.nan,
        "total_turnover": float(turnover.sum()) if turnover is not None else np.nan,
    }
    if trade_pnls is not None:
        tp = np.asarray(trade_pnls, dtype=float)
        out.update({
            "n_trades": int(len(tp)),
            "expectancy_per_trade": float(tp.mean()) if len(tp) else np.nan,
            "hit_rate_trades": float((tp > 0).mean()) if len(tp) else np.nan,
        })
    return out
