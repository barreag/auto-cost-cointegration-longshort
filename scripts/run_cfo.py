"""CFO cost-risk evaluation: quarterly VaR95, coverage tiers, budget forecast.

Uses the cached yfinance closes from the v1 pipeline (data/, gitignored).
Writes results/cfo_*.csv, results/cfo_report.md, results/cfo_var_by_policy.svg.
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from auto_cost_coint.basket import cost_basket          # noqa: E402
from auto_cost_coint.cfo import (                       # noqa: E402
    CfoConfig, TIER_VARIANTS, forecast_metrics, policy_net_changes,
    run_cfo_quarters, summarise_policy, var_cvar,
)
from auto_cost_coint.data import build_log_prices       # noqa: E402

RESULTS = ROOT / "results"
CARRY_BPS = [0, 25, 50, 100]
DYNAMIC = list(TIER_VARIANTS) + ["dynamic_energy_z"]


def _policies(q: pd.DataFrame) -> dict[str, pd.Series | float]:
    pol: dict[str, pd.Series | float] = {
        "unhedged": 0.0, "fixed_50": 0.5, "fixed_100": 1.0}
    for name in DYNAMIC:
        cov = q[f"coverage_{name}"]
        pol[name] = cov
        pol[f"fixed_equal_avg_{name}"] = float(cov.mean())
    return pol


def metrics_table(q: pd.DataFrame, sample: str) -> pd.DataFrame:
    rows = []
    for instrument, col in [("basis_6leg", "basis_hedge_change"),
                            ("perfect_basket", "perfect_hedge_change")]:
        for carry in CARRY_BPS:
            base = {}
            for name, cov in _policies(q).items():
                net = policy_net_changes(q, col, cov, carry)
                m = summarise_policy(net, cov)
                base[name] = m
                rows.append({"sample": sample, "scope": "USD",
                             "instrument": instrument, "policy": name,
                             "carry_bps_per_quarter": carry, **m})
            # VaR95 reductions vs unhedged and vs equal-average-coverage fixed
            for r in rows:
                if (r["sample"], r["instrument"], r["carry_bps_per_quarter"]) != \
                        (sample, instrument, carry) or r["scope"] != "USD":
                    continue
                r["var95_reduction_vs_unhedged_pp"] = \
                    base["unhedged"]["var95"] - r["var95"]
                eq = f"fixed_equal_avg_{r['policy']}"
                r["var95_reduction_vs_equal_avg_fixed_pp"] = (
                    base[eq]["var95"] - r["var95"]) if eq in base else np.nan
    return pd.DataFrame(rows)


def brl_table(q: pd.DataFrame) -> pd.DataFrame:
    h_dyn = q["coverage_dynamic_base"]
    series = {
        "unhedged_brl": (q["cost_brl_change_unhedged"], 0.0),
        "fixed_100_commodity_only": (
            q["cost_brl_change_unhedged"] - q["basis_hedge_change"], 1.0),
        "dynamic_base_commodity_only": (
            q["cost_brl_change_unhedged"] - h_dyn * q["basis_hedge_change"],
            h_dyn),
        "dynamic_base_commodity_plus_fx": (
            q["cost_brl_change_unhedged"] - h_dyn * q["basis_hedge_change"]
            - h_dyn * q["brl_change"], h_dyn),
        "fixed_100_commodity_plus_fx": (
            q["cost_brl_change_unhedged"] - q["basis_hedge_change"]
            - q["brl_change"], 1.0),
    }
    rows = []
    for name, (net, cov) in series.items():
        rows.append({"sample": "nonoverlap", "scope": "BRL",
                     "instrument": "basis_6leg", "policy": name,
                     "carry_bps_per_quarter": 0,
                     **summarise_policy(net, cov)})
    return pd.DataFrame(rows)


def forecast_table(q: pd.DataFrame) -> pd.DataFrame:
    h = q["coverage_dynamic_base"]
    net_dyn = policy_net_changes(q, "basis_hedge_change", h)
    fc_net_ec = (q["forecast_basket_change_ec"]
                 - h * q["forecast_basis_hedge_change_ec"])
    fc_net_rw = pd.Series(0.0, index=q.index)
    # Same evaluation subset for RW vs EC: quarters where EC exists.
    mask = q["forecast_basket_change_ec"].notna()
    rows = []
    for label, realised, fc in [
            ("unhedged_random_walk_budget", q["basket_change"],
             q["forecast_basket_change_rw"]),
            ("unhedged_error_correction_budget", q["basket_change"],
             q["forecast_basket_change_ec"]),
            ("dynamic_base_random_walk_budget", net_dyn, fc_net_rw),
            ("dynamic_base_error_correction_budget", net_dyn, fc_net_ec)]:
        rows.append({"forecast": label,
                     **forecast_metrics(realised[mask], fc[mask])})
    return pd.DataFrame(rows)


def threshold_table(metrics: pd.DataFrame) -> pd.DataFrame:
    m = metrics[(metrics["sample"] == "nonoverlap")
                & (metrics["instrument"] == "basis_6leg")
                & (metrics["carry_bps_per_quarter"] == 0)].set_index("policy")
    rows = []
    for name in DYNAMIC:
        r, eq = m.loc[name], m.loc[f"fixed_equal_avg_{name}"]
        tiers = TIER_VARIANTS.get(name, TIER_VARIANTS["dynamic_base"])
        rows.append({
            "variant": name,
            "tiers_z_to_coverage": "; ".join(
                f"z<={b:g}:{c:.0%}" if np.isfinite(b) else f"z>{tiers[-2][0]:g}:{c:.0%}"
                for b, c in tiers),
            "avg_coverage": r["avg_coverage"],
            "sd": r["sd_net_cost_change"], "var95": r["var95"],
            "cvar95": r["cvar95"], "worst_quarter": r["worst_quarter"],
            "equal_avg_fixed_var95": eq["var95"],
            "var95_vs_equal_avg_pp": r["var95"] - eq["var95"],
            "var95_vs_equal_avg_pct": (r["var95"] / eq["var95"] - 1) * 100,
            "sd_vs_equal_avg_pp": r["sd_net_cost_change"] - eq["sd_net_cost_change"],
        })
    return pd.DataFrame(rows)


def chart(metrics: pd.DataFrame) -> None:
    m = metrics[(metrics["sample"] == "nonoverlap")
                & (metrics["instrument"] == "basis_6leg")
                & (metrics["carry_bps_per_quarter"] == 0)].set_index("policy")
    order = ["unhedged", "fixed_50", "fixed_100",
             "fixed_equal_avg_dynamic_base", "dynamic_base"]
    labels = ["Unhedged", "Fixed 50%", "Fixed 100%",
              "Fixed = dyn avg cov", "Dynamic tiers (base)"]
    x = np.arange(len(order))
    fig, ax = plt.subplots(figsize=(10, 5.5))
    ax.bar(x - 0.2, [m.loc[p, "var95"] * 100 for p in order], 0.4,
           label="VaR95 quarterly net cost change")
    ax.bar(x + 0.2, [m.loc[p, "sd_net_cost_change"] * 100 for p in order], 0.4,
           label="SD quarterly net cost change")
    ax.set_xticks(x, labels, rotation=12, ha="right")
    ax.set_ylabel("% per quarter")
    ax.set_title("CFO view: quarterly cost risk by hedge policy\n"
                 "(realistic 6-leg basis hedge, carry = 0, non-overlapping quarters)")
    ax.legend(); ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(RESULTS / "cfo_var_by_policy.svg")
    plt.close(fig)


def pct(x: float) -> str:
    return f"{x * 100:.1f}%"


def report(q, metrics, brl, fc, thr, overlap_metrics) -> str:
    m = metrics[(metrics["sample"] == "nonoverlap")
                & (metrics["carry_bps_per_quarter"] == 0)]
    basis = m[m["instrument"] == "basis_6leg"].set_index("policy")
    perf = m[m["instrument"] == "perfect_basket"].set_index("policy")
    ov = overlap_metrics[(overlap_metrics["instrument"] == "basis_6leg")
                         & (overlap_metrics["carry_bps_per_quarter"] == 0)
                         ].set_index("policy")
    n = int(basis.loc["unhedged", "n_quarters"])
    dyn, eq = basis.loc["dynamic_base"], basis.loc["fixed_equal_avg_dynamic_base"]
    unh = basis.loc["unhedged"]
    carry = metrics[(metrics["sample"] == "nonoverlap")
                    & (metrics["instrument"] == "basis_6leg")
                    & (metrics["policy"].isin(
                        ["dynamic_base", "fixed_equal_avg_dynamic_base",
                         "fixed_100"]))]
    carry_piv = carry.pivot(index="policy",
                            columns="carry_bps_per_quarter", values="var95")
    lines = [
        "# CFO cost-risk report — quarterly budget horizon, VaR95",
        "",
        f"Decision quarters: {n} non-overlapping ({q['decision_date'].iloc[0].date()}"
        f" .. {q['quarter_end_date'].iloc[-1].date()}), 252d formation, 63d horizon, "
        "walk-forward, no lookahead. Net cost change = basket log change "
        "- coverage x hedge log change + coverage x carry. Positive = cost overrun. "
        "VaR95 = 95th percentile of quarterly net cost change.",
        "",
        f"**VaR95 uncertainty warning:** with {n} quarters, VaR95 is roughly the "
        f"{max(1, round(n * 0.05))}nd-worst observation. Treat pp differences of "
        "1-2pp as noise; the monthly-start overlapping table below is a robustness "
        "check, not independent evidence (overlapping quarters share 42 of 63 days).",
        "",
        "## Headline policies — realistic 6-leg basis hedge, carry = 0",
        "",
        "| Policy | Avg coverage | Mean | SD | VaR95 | CVaR95 | Worst qtr |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, label in [("unhedged", "Unhedged"), ("fixed_50", "Fixed 50%"),
                        ("fixed_100", "Fixed 100%"),
                        ("fixed_equal_avg_dynamic_base",
                         "Fixed = dynamic avg coverage"),
                        ("dynamic_base", "Dynamic tiers (base)")]:
        r = basis.loc[name]
        lines.append(f"| {label} | {r['avg_coverage']:.0%} | {pct(r['mean_net_cost_change'])} "
                     f"| {pct(r['sd_net_cost_change'])} | {pct(r['var95'])} "
                     f"| {pct(r['cvar95'])} | {pct(r['worst_quarter'])} |")
    lines += [
        "",
        f"Dynamic base vs equal-average-coverage fixed: VaR95 {pct(dyn['var95'])} vs "
        f"{pct(eq['var95'])} ({(dyn['var95']-eq['var95'])*100:+.1f}pp), SD "
        f"{pct(dyn['sd_net_cost_change'])} vs {pct(eq['sd_net_cost_change'])}. "
        f"Vs unhedged VaR95 {pct(unh['var95'])}: dynamic reduces VaR95 by "
        f"{(unh['var95']-dyn['var95'])*100:.1f}pp, of which the equal-coverage fixed "
        f"policy already delivers {(unh['var95']-eq['var95'])*100:.1f}pp — the "
        "difference is the value (or cost) of timing coverage with the z signal.",
        "",
        "![VaR by policy](cfo_var_by_policy.svg)",
        "",
        "## Perfect-hedge upper bound (hedge = basket itself, carry = 0)",
        "",
        "| Policy | Avg coverage | SD | VaR95 | CVaR95 |",
        "|---|---|---|---|---|",
    ]
    for name in ["fixed_50", "fixed_100", "dynamic_base"]:
        r = perf.loc[name]
        lines.append(f"| {name} | {r['avg_coverage']:.0%} | "
                     f"{pct(r['sd_net_cost_change'])} | {pct(r['var95'])} | "
                     f"{pct(r['cvar95'])} |")
    lines += [
        "",
        "The gap between this table and the basis-hedge table is basis risk: "
        "the part of basket variance the 6 liquid legs cannot offset.",
        "",
        "## Carry sensitivity (VaR95; roll/contango/financing scenarios)",
        "",
        "Carry is unknown from yfinance continuous prices; these are labelled "
        "scenarios, not estimates. Carry = coverage x bps of notional per quarter.",
        "",
        "| Policy | " + " | ".join(f"{c} bps" for c in CARRY_BPS) + " |",
        "|---|" + "---|" * len(CARRY_BPS),
    ]
    for name in carry_piv.index:
        lines.append(f"| {name} | " + " | ".join(
            pct(carry_piv.loc[name, c]) for c in CARRY_BPS) + " |")
    lines += ["", "## Threshold sensitivity (basis hedge, carry = 0)", "",
              thr.to_markdown(index=False, floatfmt=".4f"), "",
              "**Multiple-testing warning:** variants were specified before "
              "running, but choosing the ex-post best row would still be "
              "data-mining on ~44 quarters. The base tiers are the policy; "
              "this table shows sensitivity, not a leaderboard.", "",
              "## Budget forecast: random walk vs error-correction", "",
              fc.to_markdown(index=False, floatfmt=".4f"), "",
              "Error = realised - forecast (positive = overrun vs budget). "
              "EC forecast: expanding regression of quarterly change on "
              "decision-date z, past quarters only.", "",
              "## BRL plant view (cost in BRL = USD basket + BRL depreciation)",
              "", brl.drop(columns=["sample", "scope", "instrument",
                                    "carry_bps_per_quarter",
                                    "variance_net_cost_change",
                                    "coverage_turnover"]
                           ).to_markdown(index=False, floatfmt=".4f"), "",
              "## Robustness: monthly-start overlapping quarters (basis, carry=0)",
              "",
              f"n = {int(ov.loc['unhedged', 'n_quarters'])} overlapping quarters. "
              f"Unhedged VaR95 {pct(ov.loc['unhedged', 'var95'])}, dynamic base "
              f"{pct(ov.loc['dynamic_base', 'var95'])}, equal-avg fixed "
              f"{pct(ov.loc['fixed_equal_avg_dynamic_base', 'var95'])}. "
              "Overlap caveat above applies.", "",
              "## Limitations", "",
              "- yfinance continuous front-month prices: roll gaps and unknown "
              "back-adjustment; carry/margin/financing not observable, hence "
              "scenario grid.",
              "- Basket is illustrative chain-balanced, not an OEM BOM; hedge "
              "weights are unconstrained OLS min-variance on formation data.",
              "- Coverage is set once per quarter; no intra-quarter rebalancing, "
              "no supplier-contract frictions, no hedge-accounting test.",
              "- ~44 quarters: VaR95/CVaR95 are tail order statistics with wide "
              "uncertainty. Research only, not investment or hedging advice.", ""]
    return "\n".join(lines)


def main() -> None:
    logp, _ = build_log_prices(data_dir=ROOT / "data")
    basket = cost_basket(logp)
    q = run_cfo_quarters(logp, basket, CfoConfig(step=63))
    q_ov = run_cfo_quarters(logp, basket, CfoConfig(step=21))
    metrics = pd.concat([metrics_table(q, "nonoverlap"),
                         metrics_table(q_ov, "overlap_monthly_start")],
                        ignore_index=True)
    brl = brl_table(q)
    fc = forecast_table(q)
    thr = threshold_table(metrics)
    # Per-quarter net changes for main policies (basis + perfect).
    for name, cov in _policies(q).items():
        if name.startswith("fixed_equal_avg") and name != \
                "fixed_equal_avg_dynamic_base":
            continue
        q[f"net_basis_{name}"] = policy_net_changes(
            q, "basis_hedge_change", cov)
        q[f"net_perfect_{name}"] = policy_net_changes(
            q, "perfect_hedge_change", cov)
    q_out = q.copy()
    for c in ["decision_date", "quarter_end_date"]:
        q_out[c] = pd.to_datetime(q_out[c]).dt.date
    q_out.to_csv(RESULTS / "cfo_quarters.csv", index=False)
    pd.concat([metrics, brl], ignore_index=True).to_csv(
        RESULTS / "cfo_policy_metrics.csv", index=False)
    thr.to_csv(RESULTS / "cfo_threshold_sensitivity.csv", index=False)
    fc.to_csv(RESULTS / "cfo_forecast_metrics.csv", index=False)
    chart(metrics)
    (RESULTS / "cfo_report.md").write_text(
        report(q, metrics, brl, fc, thr,
               metrics[metrics["sample"] == "overlap_monthly_start"]))
    m = metrics[(metrics["sample"] == "nonoverlap")
                & (metrics["instrument"] == "basis_6leg")
                & (metrics["carry_bps_per_quarter"] == 0)]
    print(m[["policy", "n_quarters", "avg_coverage", "sd_net_cost_change",
             "var95", "cvar95", "worst_quarter"]].to_string(index=False))
    print(fc.to_string(index=False))
    print(brl[["policy", "sd_net_cost_change", "var95", "cvar95"]]
          .to_string(index=False))


if __name__ == "__main__":
    main()
