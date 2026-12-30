"""Cross-asset automotive market map. Price association is not a sourcing relationship."""
from itertools import combinations
from inspect import signature
import json
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd
from statsmodels.tsa.stattools import adfuller

from .all_pairs import eg_test
from .cointegration import bh_fdr
from .universe import CORE_COMMODITIES, FX

GROUPS = {
    "OEM": "GM F STLA TM HMC TSLA RACE VWAGY MBGYY BMW.DE RNO.PA VOLCAR-B.ST "
           "005380.KS 000270.KS 7201.T 7269.T 7261.T 7270.T MARUTI.NS 0175.HK "
           "BYDDY NIO XPEV LI RIVN LCID".split(),
    "Supplier": "LEA MGA BWA ALV APTV GT GNTX ADNT VC DAN ALSN THRM DORM MBLY "
                "6902.T 7259.T CON.DE FR.PA FRVIA.PA".split(),
    "Commodity": CORE_COMMODITIES,
    "FX": [*FX, "SEK", "HKD"],
    "Producer": "NUE STLD CLF AA CENX FCX SCCO".split(),
    "Fund": ["CPER", "USO", "BNO"],
}
GROUP = {s: group for group, names in GROUPS.items() for s in names}
FX_QUOTES = {**{name: cfg[0] for name, cfg in FX.items()}, "SEK": "SEK=X", "HKD": "HKD=X"}
PERIODS = {"history": "2015-01-01", "recent": "2023-01-01"}


def load_symbol(name, cache: Path, offline, *, include_nonpositive=False):
    ticker = FX_QUOTES.get(name, name)
    path = cache / f"{ticker}.json"
    if path.exists() or offline:
        raw = path.read_bytes()
    else:
        url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
               "?period1=1420070400&period2=1798416000&interval=1d")
        with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=45) as f:
            raw = f.read()
    data = json.loads(raw)["chart"]["result"][0]
    meta = data["meta"]
    if meta["symbol"] != ticker:
        raise ValueError(ticker)
    dates = pd.to_datetime(data["timestamp"], unit="s", utc=True)
    dates = dates.tz_convert(meta["exchangeTimezoneName"]).tz_localize(None).normalize()
    indicators = data["indicators"]
    quote = indicators["quote"][0]
    adjusted = name not in FX_QUOTES and not name.endswith("=F")
    values = indicators["adjclose"][0]["adjclose"] if adjusted else quote["close"]
    series = pd.Series(values, index=dates, name=name)
    if adjusted:
        series = series.where(pd.Series(quote["volume"], index=dates) > 0)
    series = series.loc["2015":"2026-12-24"]
    if not series.index.is_unique or not series.index.is_monotonic_increasing:
        raise ValueError(f"Bad dates for {name}")
    if name == "LCID":  # exclude the Churchill Capital SPAC history
        series = series.loc["2021-07-26":]
    if name == "STLA":  # exclude predecessor FCA
        series = series.loc["2021-01-19":]
    if not include_nonpositive:
        series = series.where(series > 0)
    series = series.dropna()
    if len(series) < 756:
        raise ValueError(f"Short history for {name}")
    if not path.exists():
        path.write_bytes(raw)
    return series, meta["currency"], meta.get("shortName", name)


def load_market(cache, offline):
    cache.mkdir(exist_ok=True, parents=True)
    quotes = {s: load_symbol(s, cache, offline) for s in [*GROUP, "SPY"]}
    fx = {s: (1 / quotes[s][0] if s == "EUR" else quotes[s][0]) for s in FX_QUOTES}
    levels, audit = {}, []
    for s, (price, currency, title) in quotes.items():
        if s in fx:
            price = fx[s]
        elif currency != "USD":
            price = (price / fx[currency]).dropna()
        levels[s] = np.log(price)
        audit.append(dict(symbol=s, name=title, category=GROUP.get(s, "Control"),
                          source=FX_QUOTES.get(s, s), quote=currency, observations=len(price),
                          first=price.index[0], last=price.index[-1]))
    return pd.DataFrame(levels).sort_index(), pd.DataFrame(audit)


def root_checks(frame):
    rows = []
    kwargs = {"result_object": False} if "result_object" in signature(adfuller).parameters else {}
    for name in frame:
        s = frame[name].dropna()
        level = adfuller(s, autolag="AIC", **kwargs)[1]
        diff = adfuller(s.diff().dropna(), autolag="AIC", **kwargs)[1]
        rows.append(dict(symbol=name, level_p=level, diff_p=diff,
                         i1_compatible=level >= .05 and diff < .05))
    return pd.DataFrame(rows)


def compare_levels(values):
    """Both directions are part of the testing family, irrespective of sign."""
    a, b = values.T
    ab, ba = eg_test(a, b), eg_test(b, a)
    corr = np.corrcoef(np.diff(values, axis=0).T)[0, 1]
    return dict(n=len(a), corr=corr, p_ab=ab["p"], p_ba=ba["p"],
                beta_ab=ab["beta"], beta_ba=ba["beta"])


def adjust(frame):
    out = frame.copy()
    out["p_min"] = out[["p_ab", "p_ba"]].min(axis=1)
    out["pair_p"] = (2 * out.p_min).clip(upper=1)
    out["bonferroni"] = (len(out) * out.pair_p).clip(upper=1)
    out["q_bh"] = bh_fdr(out.pair_p)
    return out


def screen(frame, categories=GROUP, *, allow_short=False):
    symbols = list(categories)
    prices = frame[symbols]
    weekly = prices.resample("W-FRI").last().to_numpy()
    levels = prices.to_numpy()
    rows = []
    for i, j in combinations(range(len(symbols)), 2):
        a, b = symbols[i], symbols[j]
        mask = np.isfinite(levels[:, i]) & np.isfinite(levels[:, j])
        sample = levels[mask][:, [i, j]]
        if len(sample) < 500:
            if allow_short:
                continue
            raise ValueError(f"Insufficient common history for {a}/{b}")
        week = weekly[:, [i, j]]
        week = week[np.isfinite(week).all(axis=1)]
        idx = np.flatnonzero(mask)
        rows.append(dict(a=a, b=b, group_a=categories[a], group_b=categories[b],
                         start=frame.index[idx[0]], end=frame.index[idx[-1]],
                         weekly_corr=np.corrcoef(np.diff(week, axis=0).T)[0, 1],
                         **compare_levels(sample)))
    return adjust(pd.DataFrame(rows))


def lear_sensitivity(frame):
    """Compare raw co-movement with copper to residuals after market and OEM controls."""
    import statsmodels.api as sm
    rows = []
    for freq, data in [("daily", frame), ("weekly", frame.resample("W-FRI").last())]:
        for copper in ("HG=F", "CPER"):
            sample = data[["LEA", copper, "SPY", "GM", "F"]].dropna().diff().dropna()
            y, x = sample.LEA, sample[copper]
            for label, control in [("raw", []), ("market", ["SPY"]),
                                   ("market_oems", ["SPY", "GM", "F"])]:
                controls = np.column_stack([np.ones(len(sample)), sample[control].values])
                a = y - controls @ np.linalg.lstsq(controls, y, rcond=None)[0]
                b = x - controls @ np.linalg.lstsq(controls, x, rcond=None)[0]
                fit = sm.OLS(y, np.column_stack([controls, x])).fit(
                    cov_type="HAC", cov_kwds={"maxlags": 5 if freq == "daily" else 2})
                lo, hi = np.asarray(fit.conf_int())[-1]
                rows.append(dict(freq=freq, copper=copper, controls=label, n=len(sample),
                                 partial_corr=a.corr(b), beta=fit.params.iloc[-1],
                                 ci_low=lo, ci_high=hi))
    return pd.DataFrame(rows)


def oem_controls(frame, audit):
    """Same observations for USD, source quote and SPY-controlled comparisons."""
    quotes = audit.set_index("symbol").quote
    rows = []
    for a in GROUPS["OEM"]:
        for b in GROUPS["Supplier"]:
            prices = frame[[a, b, "SPY"]].dropna()
            returns = prices.diff().iloc[1:]
            market = np.column_stack([np.ones(len(returns)), returns.SPY])
            pair = returns[[a, b]].values
            residuals = pair - market @ np.linalg.lstsq(market, pair, rcond=None)[0]
            local = prices[[a, b]].copy()
            for s in (a, b):
                if quotes[s] != "USD":
                    local[s] += frame.loc[prices.index, quotes[s]]
            rows.append(dict(a=a, b=b, n_returns=len(pair), usd_corr=np.corrcoef(pair.T)[0, 1],
                             quote_corr=local.diff().corr().iloc[0, 1],
                             spy_partial_corr=np.corrcoef(residuals.T)[0, 1]))
    return pd.DataFrame(rows)
