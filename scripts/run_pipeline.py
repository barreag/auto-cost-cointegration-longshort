#!/usr/bin/env python3
"""Run the full pipeline: download -> screen (3 layers) -> walk-forward
backtest -> charts + results/*.csv + results/report.md.

Usage:  .venv/bin/python scripts/run_pipeline.py [--start 2015-01-01]
Raw downloads cache to gitignored data/; only derived results are committed.
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from auto_cost_coint.backtest import net_returns, run_walk_forward
from auto_cost_coint.basket import basket_weights, cost_basket
from auto_cost_coint.cointegration import add_multiple_testing, screen_pair
from auto_cost_coint.data import build_log_prices
from auto_cost_coint.metrics import summarise
from auto_cost_coint.universe import (CORE_COMMODITIES, FX, FX_PAIRS,
                                      commodity_pairs)

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
COSTS_BPS = [0, 5, 10, 25]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2015-01-01")
    ap.add_argument("--end", default="2026-12-28")
    args = ap.parse_args()
    RESULTS.mkdir(exist_ok=True)

    logp, verification = build_log_prices(args.start, args.end, ROOT / "data")
    verification.to_csv(RESULTS / "universe_verification.csv", index=False)
    print(verification.to_string(index=False))
    print(f"\nLog-price panel: {logp.shape}, {logp.index.min().date()} .. {logp.index.max().date()}")

    # ---- Layer 1+2+3 screening -------------------------------------------
    rows = []
    for y, x, chain in commodity_pairs():
        rows.append(screen_pair(logp, y, x, "1_commodity_pairs", chain))
    for y, x in FX_PAIRS:
        rows.append(screen_pair(logp, y, x, "2_fx_pairs", "production_geographies"))
    basket = cost_basket(logp)
    logp_b = logp.copy()
    logp_b["AUTO_COST_BASKET"] = basket
    for fx in FX:
        rows.append(screen_pair(logp_b, "AUTO_COST_BASKET", fx,
                                "3_basket_vs_fx", "cost_basket_vs_fx"))
    screening = add_multiple_testing(pd.DataFrame(rows))
    screening.to_csv(RESULTS / "screening.csv", index=False)
    pd.Series(basket_weights(), name="weight").rename_axis("ticker").to_csv(
        RESULTS / "basket_weights.csv")
    print("\n", screening[["layer", "y", "x", "n_obs", "eg_pvalue",
                           "eg_qvalue_bh_within_layer", "hedge_ratio_beta",
                           "half_life_days"]].to_string(index=False))

    # ---- Johansen (exploratory, multivariate) ----------------------------
    johansen = _johansen(logp)
    johansen.to_csv(RESULTS / "johansen_exploratory.csv", index=False)
    print("\nJohansen (exploratory):\n", johansen.to_string(index=False))

    # ---- Walk-forward backtest (commodity + FX pairs; basket is analysis
    #      only, it is not a directly tradable leg) ------------------------
    candidates = [(y, x) for y, x, _ in commodity_pairs()] + FX_PAIRS
    bt = run_walk_forward(logp, candidates)
    gross, turnover = bt["gross_returns"], bt["turnover"]
    bt["trades"].to_csv(RESULTS / "trades.csv", index=False)
    bt["selections"].to_csv(RESULTS / "window_selections.csv", index=False)
    bt["asset_contribution"].rename("cumulative_contribution").to_csv(
        RESULTS / "asset_contribution.csv")
    if len(bt["trades"]):
        pair_contrib = (bt["trades"].assign(pnl_gross=bt["trade_pnls_gross"])
                        .groupby(["y", "x"])
                        .agg(n_trades=("pnl_gross", "size"),
                             pnl_gross_sum=("pnl_gross", "sum"),
                             expectancy_per_trade_gross=("pnl_gross", "mean"),
                             hit_rate=("pnl_gross", lambda v: float((v > 0).mean())))
                        .sort_values("pnl_gross_sum", ascending=False))
        pair_contrib.to_csv(RESULTS / "pair_contribution.csv")

    # Baselines over the identical trade period
    trade_logp = logp.loc[gross.index]
    basket_ret = np.expm1(trade_logp[CORE_COMMODITIES].diff()).mean(axis=1).fillna(0)
    # first trade day return needs prior close: recompute properly
    full_ret = np.expm1(logp[CORE_COMMODITIES].diff())
    basket_ret = full_ret.loc[gross.index].mean(axis=1).fillna(0)
    zero_ret = pd.Series(0.0, index=gross.index)

    metrics_rows, curves = [], {}
    for bps in COSTS_BPS:
        net = net_returns(gross, turnover, bps)
        curves[f"strategy_{bps}bps"] = net
        # per-trade expectancy net of that cost level: allocate each trade's
        # turnover approx as entry+exit gross weight (2 * capital, since pair
        # gross = capital) -> cost per trade = bps * 2 * capital_weight.
        caps = bt["trades"]["capital_weight"].values if len(bt["trades"]) else np.array([])
        net_trade_pnls = [p - (bps / 10_000) * 2 * c
                          for p, c in zip(bt["trade_pnls_gross"], caps)]
        m = summarise(net, turnover, net_trade_pnls)
        metrics_rows.append({"series": f"strategy_{bps}bps", **m})
    curves["long_only_commodity_basket"] = basket_ret
    curves["no_trade"] = zero_ret
    metrics_rows.append({"series": "long_only_commodity_basket_gross",
                         **summarise(basket_ret)})
    metrics_rows.append({"series": "no_trade", **summarise(zero_ret)})
    metrics = pd.DataFrame(metrics_rows)
    metrics.to_csv(RESULTS / "backtest_metrics.csv", index=False)
    pd.DataFrame(curves).to_csv(RESULTS / "daily_returns.csv")
    print("\n", metrics.to_string(index=False))

    _charts(curves, screening, logp_b)
    summary = {
        "download_date": str(date.today()),
        "sample_start": str(logp.index.min().date()),
        "sample_end": str(logp.index.max().date()),
        "trade_start": str(gross.index.min().date()),
        "trade_end": str(gross.index.max().date()),
        "n_pairs_tested_total": int(screening["eg_pvalue"].notna().sum()),
        "metrics": metrics_rows,
    }
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2, default=str))
    _report(screening, metrics, johansen, verification, summary, bt)
    print(f"\nWrote results to {RESULTS}")


def _johansen(logp: pd.DataFrame) -> pd.DataFrame:
    """Exploratory Johansen trace test: steel, aluminum, copper, oil, BRL."""
    from statsmodels.tsa.vector_ar.vecm import coint_johansen
    cols = ["HRC=F", "ALI=F", "HG=F", "CL=F", "BRL"]
    data = logp[cols].dropna()
    res = coint_johansen(data, det_order=0, k_ar_diff=1)
    return pd.DataFrame({
        "variables": ",".join(cols), "n_obs": len(data),
        "rank_null_r<=": range(len(cols)),
        "trace_stat": res.lr1, "crit_90": res.cvt[:, 0],
        "crit_95": res.cvt[:, 1], "crit_99": res.cvt[:, 2],
        "reject_95": res.lr1 > res.cvt[:, 1],
    })


def _charts(curves: dict, screening: pd.DataFrame, logp_b: pd.DataFrame) -> None:
    fig, axes = plt.subplots(2, 1, figsize=(11, 7), sharex=True,
                             gridspec_kw={"height_ratios": [3, 1]})
    for name in ["strategy_0bps", "strategy_10bps", "strategy_25bps",
                 "long_only_commodity_basket", "no_trade"]:
        eq = (1 + curves[name]).cumprod()
        axes[0].plot(eq.index, eq.values, label=name, lw=1.4)
    axes[0].set_ylabel("Growth of $1")
    axes[0].set_title("Walk-forward cointegration long/short vs baselines\n"
                      "(formation 252d / trade 63d, execution lag t+1)")
    axes[0].legend(ncol=2, fontsize=9); axes[0].grid(alpha=0.3)
    eq = (1 + curves["strategy_10bps"]).cumprod()
    axes[1].fill_between(eq.index, eq / eq.cummax() - 1, 0, color="crimson", alpha=0.6)
    axes[1].set_ylabel("Drawdown\n(10 bps)"); axes[1].grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(RESULTS / "equity_curve.svg", dpi=150)
    plt.close(fig)

    top = screening.dropna(subset=["eg_pvalue"]).iloc[0]
    y, x = top["y"], top["x"]
    pair = logp_b[[y, x]].dropna()
    spread = pair[y] - top["alpha"] - top["hedge_ratio_beta"] * pair[x]
    z = (spread - spread.mean()) / spread.std()
    fig, axes = plt.subplots(2, 1, figsize=(11, 6), sharex=True)
    axes[0].plot(pair.index, np.exp(pair[y]), label=y)
    axes[0].plot(pair.index, np.exp(pair[x]), label=x)
    axes[0].set_yscale("log"); axes[0].legend(); axes[0].grid(alpha=0.3)
    axes[0].set_title(f"Lowest-p screened pair (IN-SAMPLE illustration): {y} vs {x} "
                      f"(EG p={top['eg_pvalue']:.4f}, beta={top['hedge_ratio_beta']:.2f})")
    axes[1].plot(z.index, z.values, lw=0.9)
    for lvl, c in [(2, "r"), (-2, "r"), (0.5, "g"), (-0.5, "g")]:
        axes[1].axhline(lvl, color=c, ls="--", lw=0.8)
    axes[1].set_ylabel("spread z-score\n(full-sample params)")
    axes[1].grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(RESULTS / "top_pair_spread.svg", dpi=150)
    plt.close(fig)


def _report(screening, metrics, johansen, verification, summary, bt) -> None:
    def md(df):
        return df.to_markdown(index=False, floatfmt=".4f")
    lines = [
        "# Results report — auto input-cost cointegration long/short",
        "",
        f"Download date: {summary['download_date']} · Sample: {summary['sample_start']} .. "
        f"{summary['sample_end']} · Walk-forward trade period: {summary['trade_start']} .. "
        f"{summary['trade_end']} · Pairs tested (all layers): {summary['n_pairs_tested_total']}",
        "",
        "## Universe verification (pipeline sample)", "", md(verification), "",
        "## Screening (Engle-Granger on log prices; BH-FDR within layer)", "",
        md(screening[["layer", "group", "y", "x", "n_obs", "eg_pvalue",
                      "eg_qvalue_bh_within_layer", "eg_p_bonferroni_within_layer",
                      "adf_pvalue", "hedge_ratio_beta", "half_life_days"]]), "",
        "## Johansen (exploratory only)", "", md(johansen), "",
        "## Walk-forward backtest vs baselines", "",
        "Expectancy, cumulative return and Sharpe must be read together.", "",
        md(metrics), "",
        f"Trades: {len(bt['trades'])} · Windows: {len(bt['selections'])} · "
        f"Windows with >=1 selected pair: {(bt['selections']['n_selected'] > 0).sum()}",
        "",
        "![Equity curve](equity_curve.svg)", "",
        "![Top pair spread](top_pair_spread.svg)", "",
        "See README Limitations before drawing any conclusion. Research only, "
        "not investment advice.",
    ]
    (RESULTS / "report.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
