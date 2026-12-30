"""Download a dated Yahoo chart snapshot and run each pair independently."""
import argparse
import json
import sys
from pathlib import Path
from urllib.request import Request, urlopen

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auto_cost_coint.pairs import candidates, run_pair, summarize  # noqa: E402


def read_price(symbol, cache, offline, *, earlier=False):
    path = cache / f"{symbol}.json"
    # Use a separate cache for the pre-study robustness sample.
    start, end = (1262304000, 1451606400) if earlier else (1420070400, 1798416000)
    if not path.exists() and not offline:
        url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
               f"?period1={start}&period2={end}&interval=1d")
        with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=45) as resp:
            raw = resp.read()
    else:
        raw = path.read_bytes()
    chart = json.loads(raw)["chart"]["result"][0]
    if chart["meta"]["symbol"] != symbol or chart["meta"]["currency"] != "USD":
        raise ValueError(f"Unexpected quote for {symbol}")
    indicators = chart["indicators"]
    values = (indicators["quote"][0]["close"] if symbol.endswith("=F")
              else indicators["adjclose"][0]["adjclose"])
    dates = pd.to_datetime(chart["timestamp"], unit="s").normalize()
    if not dates.is_unique or not dates.is_monotonic_increasing:
        raise ValueError(f"Bad date sequence for {symbol}")
    series = pd.Series(values, index=dates, name=symbol).dropna()
    if earlier:
        volume = pd.Series(indicators["quote"][0]["volume"], index=dates)
        series = series[volume.reindex(series.index) > 0].loc["2010":"2014"]
    else:
        series = series.loc["2015":"2026-12-24"]
    if len(series) < (400 if earlier else 2800):
        raise ValueError(f"Short history for {symbol}")
    if not path.exists():
        path.write_bytes(raw)
    return series


def sensitivity(prices, scores, out):
    """Calendar checks for early qualifiers, oil, steel and the copper fund cross-check."""
    controls = [("CL=F", "BZ=F"), ("HRC=F", "TIO=F"), ("CLF", "HRC=F"),
                ("USO", "BNO"), ("LEA", "CPER"), ("SCCO", "CPER")]
    cases = [(r.y, r.x) for r in scores.itertuples() if r.early_screen] + controls
    rows, checks, monthly = [], [], []
    for y, x in dict.fromkeys(cases):
        for offset in (0, 21, 42):
            trades, windows, marks = run_pair(prices, y, x, offset=offset)
            if x == "CPER" and not offset:
                checks.append(trades)
                series = marks.net.groupby(marks.index.to_period("M")).last()
                monthly.append(series.rename(f"{y}/{x}"))
            rows.append(dict(offset=offset, **summarize("check", y, x, trades, windows, marks)))
    pd.concat(checks).to_csv(out / "pairs_fund_trades.csv", index=False, float_format="%.10g")
    pd.concat(monthly, axis=1).to_csv(out / "pairs_fund_monthly.csv", index_label="month",
                                     float_format="%.10g")
    pd.DataFrame(rows).to_csv(out / "pairs_sensitivity.csv", index=False, float_format="%.10g")


def viewer(out):
    scores = pd.read_csv(out / "pairs_scores.csv")
    trades = pd.read_csv(out / "pairs_trades.csv")
    monthly = pd.read_csv(out / "pairs_monthly.csv")
    sensitivity_scores = pd.read_csv(out / "pairs_sensitivity.csv")
    funds = sensitivity_scores.query("x == 'CPER' and offset == 0")
    scores = pd.concat([scores, funds])
    trades = pd.concat([trades, pd.read_csv(out / "pairs_fund_trades.csv")])
    monthly = monthly.merge(pd.read_csv(out / "pairs_fund_monthly.csv"), on="month", how="left")
    rows = []
    for r in scores.itertuples():
        name = f"{r.y}/{r.x}"
        tr = trades[(trades.y == r.y) & (trades.x == r.x)].iloc[::-1]
        rows.append(dict(name=name + (" (follow-up)" if r.x == "CPER" else ""), gross=r.gross, net=r.net, stress=r.stress,
                         early=r.early_net, late=r.late_net, n=r.early_trades, wins=r.wins,
                         dd=r.max_drawdown, monthly=(100 * monthly[name]).round(3).tolist(),
                         trades=tr[["entry", "long", "short", "exit", "net"]].values.tolist()))
    template = Path(__file__).with_name("pairs.html").read_text()
    (out / "pairs.html").write_text(template.replace("__DATA__", json.dumps(rows, allow_nan=False)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    parser.add_argument("--cache", type=Path, default=ROOT / "data/pairs")
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    args.output.mkdir(parents=True, exist_ok=True)
    symbols = sorted({s for _, y, x in candidates() for s in (y, x)})
    prices = pd.concat([read_price(s, args.cache, args.offline) for s in symbols], axis=1)
    prices["CPER"] = read_price("CPER", args.cache, args.offline)
    summary, records, fits, monthly = [], [], [], []
    for group, y, x in candidates():
        trades, windows, marks = run_pair(prices, y, x)
        summary.append(summarize(group, y, x, trades, windows, marks))
        if len(trades):
            records.append(trades)
        fits.append(windows)
        series = marks.net.groupby(marks.index.to_period("M")).last()
        monthly.append(series.rename(f"{y}/{x}"))
    scores = pd.DataFrame(summary).sort_values("net", ascending=False)
    for name, table in [("scores", scores), ("trades", pd.concat(records)),
                        ("windows", pd.concat(fits)),
                        ("monthly", pd.concat(monthly, axis=1).rename_axis("month").reset_index())]:
        table.to_csv(args.output / f"pairs_{name}.csv", index=False, float_format="%.10g")
    sensitivity(prices, scores, args.output)
    viewer(args.output)
    print(scores[["y", "x", "trades", "net", "stress", "early_net", "late_net", "passes"]]
          .head(15).to_string(index=False))


if __name__ == "__main__":
    main()
