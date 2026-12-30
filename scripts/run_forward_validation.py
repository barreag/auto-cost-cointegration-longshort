"""Capture completed closes and replay the frozen paper-trading protocol."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import json
from pathlib import Path
import sys
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auto_cost_coint.backtest import BacktestConfig, _select_pairs  # noqa: E402
from auto_cost_coint.market_map import load_symbol  # noqa: E402
from auto_cost_coint.pairs import BASE, STRESS, signals, trade_path  # noqa: E402

MODES = ("fixed_long", "fixed_short", "adaptive")


def adjusted_bars(raw, symbol):
    chart = json.loads(raw)["chart"]["result"][0]
    meta = chart["meta"]
    if meta["symbol"] != symbol or meta["currency"] != "USD":
        raise ValueError(f"Unexpected price series for {symbol}")
    dates = pd.to_datetime(chart["timestamp"], unit="s", utc=True)
    dates = dates.tz_convert(meta["exchangeTimezoneName"]).tz_localize(None).normalize()
    indicators = chart["indicators"]
    quote = indicators["quote"][0]
    values = quote["close"] if symbol.endswith("=F") else indicators["adjclose"][0]["adjclose"]
    prices = pd.Series(values, index=dates, dtype=float)
    if not symbol.endswith("=F"):
        prices = prices.where(pd.Series(quote["volume"], index=dates) > 0)
    if not prices.index.is_unique or not prices.index.is_monotonic_increasing:
        raise ValueError(f"Invalid dates for {symbol}")
    return prices.dropna()


def refresh(symbol, history, cutoff, now, vault):
    start = int((cutoff.tz_localize("UTC")-pd.Timedelta("24D")).timestamp())
    end = int(now.timestamp())
    error = None
    for server in ("query1", "query2"):
        url = (f"https://{server}.finance.yahoo.com/v8/finance/chart/{symbol}"
               f"?period1={start}&period2={end}&interval=1d")
        try:
            with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=15) as response:
                raw = response.read()
            incoming = adjusted_bars(raw, symbol)
            break
        except (OSError, ValueError, KeyError, TypeError) as exc:
            error = exc
    else:
        raise RuntimeError(f"Cannot load quotes for {symbol}: {error}")
    (vault / f"{symbol}.json").write_bytes(raw)
    # A Yahoo daily bar can be present before that session has closed.
    today = now.tz_convert("America/New_York").tz_localize(None).normalize()
    overlap = incoming.loc[:cutoff].to_frame("incoming").join(history.rename("archived")).dropna()
    if len(overlap) < 5:
        raise ValueError(f"Insufficient overlap to reconcile {symbol}")
    if symbol.endswith("=F"):
        # Contract quotes can be revised at a roll. Do not rescale futures history.
        # Record the largest difference for audit and preserve the historical snapshot.
        scale = 1.0
    else:
        scale = (overlap.archived / overlap.incoming).median()
        if not np.allclose(overlap.incoming * scale, overlap.archived, rtol=0.0005, atol=1e-5):
            raise ValueError(f"Inconsistent adjusted-close overlap for {symbol}")
    new = incoming[(incoming.index > cutoff) & (incoming.index < today)] * scale
    rows = [dict(symbol=symbol, date=date, close=price, captured_utc=now.isoformat(), source=url)
            for date, price in new.items()]
    audit = dict(symbol=symbol, latest_feed_bar=incoming.index[-1], accepted=len(new),
                 last_complete_candidate=new.index[-1] if len(new) else pd.NaT,
                 overlapping_bars=len(overlap),
                 max_overlap_difference=(overlap.incoming * scale - overlap.archived).abs().max())
    return rows, audit


def load_prices(protocol, cache, store, now, offline):
    symbols = sorted({p[k] for p in protocol["pairs"] for k in ("a", "b")} | {protocol["market_symbol"]})
    history = {s: load_symbol(s, cache, True, include_nonpositive=s.endswith("=F"))[0] for s in symbols}
    cutoff = pd.Timestamp(protocol["research_cutoff"])
    archive = store / "observations.csv"
    store.mkdir(exist_ok=True, parents=True)
    saved = pd.read_csv(archive, parse_dates=["date"]) if archive.exists() else pd.DataFrame(
        columns=["symbol", "date", "close", "captured_utc", "source"])
    audits = []
    if not offline:
        vault = store / now.strftime("%Y%m%dT%H%M%S%fZ")
        vault.mkdir()
        with ThreadPoolExecutor(max_workers=len(symbols)) as pool:
            results = list(pool.map(lambda s: refresh(s, history[s], cutoff, now, vault), symbols))
        rows = [row for entries, _ in results for row in entries]
        audits = [audit for _, audit in results]
        if rows:
            # A rerun can append new dates but preserves already archived observations.
            incoming = pd.DataFrame(rows)
            saved = pd.concat([saved, incoming], ignore_index=True) if not saved.empty else incoming
            saved = saved.drop_duplicates(["symbol", "date"]).sort_values(["symbol", "date"])
            staged = archive.with_suffix(".tmp")
            saved.to_csv(staged, index=False)
            staged.replace(archive)
    if saved.duplicated(["symbol", "date"]).any():
        raise ValueError("Duplicate archived observations")
    today = now.tz_convert("America/New_York").tz_localize(None).normalize()
    latest = saved[(saved.date > cutoff) & (saved.date < today)]
    for s, group in latest.groupby("symbol"):
        history[s] = pd.concat([history[s].loc[:cutoff], group.set_index("date").close]).sort_index()
    return pd.DataFrame(history).sort_index(), latest, pd.DataFrame(audits)


def volatility_state(market, settings):
    vol = np.log(market).diff().rolling(settings["volatility_sessions"]).std() * np.sqrt(252)
    cutoff = vol.shift().rolling(settings["reference_sessions"]).quantile(settings["percentile"])
    return pd.DataFrame({"vol": vol, "cutoff": cutoff}).dropna()


def replay(prices, market, spec, protocol, mode, segment, signal_from, fill_from):
    a, b = spec["a"], spec["b"]
    pair = prices[[a, b]].dropna()
    dates = pair.index
    first = int(dates.searchsorted(fill_from))
    logp = np.log(pair.where(pair > 0))
    states = market.reindex(dates, method="ffill")
    cfg = BacktestConfig(trade=spec["refit_sessions"], entry_z=spec["entry_z"],
                         exit_z=protocol["exit_z"], stop_z=protocol["stop_z"],
                         p_threshold=protocol["cointegration_p"],
                         min_beta=protocol["beta_range"][0], max_beta=protocol["beta_range"][1],
                         min_half_life=protocol["half_life_range"][0],
                         max_half_life=protocol["half_life_range"][1])
    tag = dict(segment=segment, a=a, b=b, mode=mode)
    status = dict(**tag, latest_close=dates[-1], observed_fill_sessions=len(dates)-first,
                  eligible_refits=0, completed=0, realized_net=0., realized_higher_cost=0.,
                  pending_entry="", pending_exit=False, open_position="",
                  state="awaiting first signal", mark_if_liquidated=np.nan)
    orders, windows = [], []
    for start in range(first, len(dates)+1, cfg.trade):
        if start == 0 or dates[start-1] < signal_from:
            continue
        prior = states.iloc[start-1]
        if prior.isna().any():
            raise ValueError("Missing established volatility regime")
        high = prior.vol > prior.cutoff
        lookback = (protocol["fixed_short"] if mode == "fixed_short" else
                    protocol["adaptive_short"] if mode == "adaptive" and high else
                    {"formation": spec["formation"], "z_window": protocol["normal_z_window"]})
        n, m = lookback["formation"], lookback["z_window"]
        fit = _select_pairs(logp.iloc[start-n:start], [(a,b)], replace(cfg, formation=n))
        status.update(state="eligible" if fit else "ineligible", high_vol=high,
                      formation=n, z_window=m, signal_close=dates[-1],
                      z=np.nan, pending_exit=False, pending_entry="", open_position="",
                      mark_if_liquidated=np.nan)
        windows.append(dict(**tag, asof=dates[start-1], high_vol=high,
                            spy_vol=prior.vol, cutoff=prior.cutoff, **lookback, eligible=bool(fit)))
        if not fit:
            continue
        status["eligible_refits"] += 1
        beta = fit[0]["beta"]
        spread = logp[a] - beta*logp[b]
        ref = spread.shift(1).rolling(m)
        std = ref.std()
        z = ((spread-ref.mean())/std.where(std>0)).to_numpy()
        status["z"] = z[-1]
        for entry, exit_, side, reason in signals(z, start, start+cfg.trade, cfg, observed_stop=len(dates)):
            long, short = (a,b) if side < 0 else (b,a)
            position = f"long {long} / short {short}"
            signal = dates[entry-1]
            if entry >= len(dates):
                status["pending_entry"] = position
                continue
            closed = exit_ < len(dates)
            px = pair.iloc[entry:min(exit_+1, len(dates))]
            if (px <= 0).any().any():
                raise ValueError(f"Nonpositive price during paper trade {a}/{b} on {signal.date()}")
            path, _, _ = trade_path(px, beta=beta, side=side, symbols=(a,b))
            if not closed:
                status.update(open_position=position, pending_exit=exit_ == len(dates),
                              mark_if_liquidated=path[-1,1])
                continue
            status["completed"] += 1
            status["realized_net"] = (1+status["realized_net"])*(1+path[-1,1])-1
            status["realized_higher_cost"] = (1+status["realized_higher_cost"])*(1+path[-1,2])-1
            orders.append(dict(**tag, signal=signal, entry=dates[entry], exit=dates[exit_],
                               long=long, short=short, beta=beta, gross=path[-1,0],
                               net=path[-1,1], higher_cost=path[-1,2], reason=reason))
    return status, orders, windows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--protocol", type=Path, default=ROOT / "results/forward_protocol.json")
    parser.add_argument("--cache", type=Path, default=ROOT / "data/pairs")
    parser.add_argument("--store", type=Path, default=ROOT / "data/forward_validation")
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    protocol = json.loads(args.protocol.read_text())
    costs = [(c["turnover_bps"], c["annual_short_borrow"]) for c in
             (protocol["base_cost"], protocol["higher_cost"])]
    if costs != [BASE, STRESS]:
        raise ValueError("Frozen costs differ from the project trade accounting")
    now = pd.Timestamp.now(tz="UTC")
    prices, observations, audit = load_prices(protocol, args.cache, args.store, now, args.offline)
    market = volatility_state(prices[protocol["market_symbol"]].dropna(), protocol["regime"])
    statuses, trades, refits = [], [], []
    research_end = pd.Timestamp(protocol["research_cutoff"])
    first_signal = pd.Timestamp(protocol["first_signal"])
    first_fill = pd.Timestamp(protocol["first_fill"])
    bridge_prices = prices.loc[prices.index < first_signal]
    for spec in protocol["pairs"]:
        for mode in MODES:
            for segment, sample, signal_from, fill_from in (
                ("bridge", bridge_prices, research_end, research_end+pd.Timedelta("1D")),
                ("prospective", prices, first_signal, first_fill),
            ):
                status, closed, windows = replay(sample, market, spec, protocol, mode,
                                                 segment, signal_from, fill_from)
                statuses.append(status)
                trades.extend(closed)
                refits.extend(windows)
    args.output.mkdir(exist_ok=True, parents=True)
    ledger_columns = ["segment","a","b","mode","signal","entry","exit","long","short",
                      "beta","gross","net","higher_cost","reason"]
    tables = dict(status=pd.DataFrame(statuses), trades=pd.DataFrame(trades, columns=ledger_columns),
                  refits=pd.DataFrame(refits), observations=observations, quote_audit=audit)
    for name, data in tables.items():
        if name != "quote_audit" or not args.offline:
            data.to_csv(args.output / f"forward_{name}.csv", index=False, float_format="%.10g")
    print(tables["status"].to_string(index=False))


if __name__ == "__main__":
    main()
