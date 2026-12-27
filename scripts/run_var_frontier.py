"""VaR frontier: collars vs layered hedge vs CVaR weights vs vol-scaling.

Same CFO protocol as run_cfo.py (45 non-overlapping quarters, 252/63,
walk-forward). Writes results/var_frontier_metrics.csv,
results/var_frontier_quarters.csv, results/var_frontier_report.md,
results/var_frontier.svg, results/var_frontier_collar_payoff.svg.
Option premia are synthetic Black-Scholes scenarios, never market prices.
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

from auto_cost_coint.basket import cost_basket              # noqa: E402
from auto_cost_coint.data import build_log_prices           # noqa: E402
from auto_cost_coint.var_frontier import (                  # noqa: E402
    CARRY_SCENARIO, COLLAR_VARIANTS, CVAR_SHRINKAGE, VOL_MARKUPS,
    FrontierConfig, collar_payoff, collar_premium, frontier_efficient,
    policy_metrics, run_frontier_quarters,
)

RESULTS = ROOT / "results"
CARRY = CARRY_SCENARIO


def build_policies(q: pd.DataFrame) -> pd.DataFrame:
    """All policies x scenarios, one metrics row each."""
    basket, hedge = q["basket_change"], q["basis_hedge_change"]
    rows = []

    def add(policy, family, scenario, net, avg_cov, exp_cost, main=False):
        rows.append({"policy": policy, "family": family,
                     "scenario": scenario, "main_frontier": main,
                     **policy_metrics(net, basket, avg_cov, exp_cost)})

    # Linear comparators (carry scenario paid in net and in expected cost)
    add("unhedged", "linear", f"carry {CARRY:.2%}",
        basket, 0.0, 0.0, main=True)
    for cov in (0.5, 1.0):
        add(f"fixed_{cov:.0%}", "linear", f"carry {CARRY:.2%}",
            basket - cov * hedge + cov * CARRY, cov, cov * CARRY, main=True)
    # Carry-free reference (matches CFO headline table)
    add("fixed_100%_carry0_ref", "linear", "carry 0",
        basket - hedge, 1.0, 0.0)
    add("fixed_50%_carry0_ref", "linear", "carry 0",
        basket - 0.5 * hedge, 0.5, 0.0)

    # Collars / protective calls on basis-hedge portfolio return
    for name, (call_up, put_down) in COLLAR_VARIANTS.items():
        payoff = hedge.map(lambda h: collar_payoff(h, call_up, put_down))
        for markup in VOL_MARKUPS:
            prem = q[f"premium_{name}_x{markup:g}"]
            add(name, "collar", f"vol x{markup:g}",
                basket - payoff + prem, 1.0, float(prem.mean()),
                main=(markup == 1.2))
    # Perfect-underlying bound: collar on basket itself (+10/-10, x1.2 vol
    # from basket vol) — not tradable, upper bound only.
    prem_perf = q["basket_vol_252_ann"].map(
        lambda v: collar_premium(v * 1.2, 0.10, 0.10))
    payoff_perf = basket.map(lambda h: collar_payoff(h, 0.10, 0.10))
    add("collar_+10/-10_on_basket_bound", "collar_bound", "vol x1.2",
        basket - payoff_perf + prem_perf, 1.0, float(prem_perf.mean()))

    # Equal-expected-cost fixed comparators for the two headline collars:
    # coverage whose carry bill equals the collar's mean premium.
    for name in ("collar_+5/-10", "collar_+10/-10"):
        mean_prem = float(q[f"premium_{name}_x1.2"].mean())
        cov_eq = min(mean_prem / CARRY, 1.0)
        add(f"fixed_equal_cost_{name}", "linear_equal_cost",
            f"cov {cov_eq:.0%} (premium {mean_prem:.2%} / carry {CARRY:.2%})",
            basket - cov_eq * hedge + cov_eq * CARRY, cov_eq,
            cov_eq * CARRY)

    # Layered ladder vs quarter-start: position during the quarter is the
    # same H as fixed, so quarterly P&L vs quarter-start is IDENTICAL to
    # fixed. Included to make that identity explicit, not as a new point.
    for cov in (0.5, 1.0):
        add(f"layered_{cov:.0%}_vs_quarter_start", "layered",
            f"carry {CARRY:.2%}; identical to fixed by construction",
            basket - cov * hedge + cov * CARRY, cov, cov * CARRY,
            main=(cov == 1.0))

    # CVaR-optimized weights (coverage 100% and 50%)
    for lam in CVAR_SHRINKAGE:
        ch = q[f"cvar_hedge_change_lam{lam:g}"]
        for cov in (1.0, 0.5):
            add(f"cvar_weights_lam{lam:g}_cov{cov:.0%}", "cvar_weights",
                f"carry {CARRY:.2%}",
                basket - cov * ch + cov * CARRY, cov, cov * CARRY,
                main=(cov == 1.0))

    # Vol-scaled coverage + equal-average-coverage fixed comparators
    for window in (63, 252):
        cov = q[f"coverage_vol_scaled_{window}"]
        add(f"vol_scaled_{window}d", "vol_scaled", f"carry {CARRY:.2%}",
            basket - cov * hedge + cov * CARRY, float(cov.mean()),
            float(cov.mean()) * CARRY, main=True)
        add(f"fixed_equal_avg_vol_scaled_{window}d", "linear_equal_avg",
            f"cov {cov.mean():.0%}",
            basket - cov.mean() * hedge + cov.mean() * CARRY,
            float(cov.mean()), float(cov.mean()) * CARRY)
    return pd.DataFrame(rows)


def annual_budget_table(q: pd.DataFrame) -> pd.DataFrame:
    """Layered vs fixed against a budget set 4 quarters before delivery.

    This is where layering can matter: the budget reference is the basket
    level at t_{i-4}; fixed locks at quarter start, layered locks at the
    average of t_{i-3}..t_i. Subset i>=4 (n reported per row); fixed and
    unhedged are computed on the SAME subset for comparability.
    """
    sub = q.dropna(subset=["basket_change_vs_annual_budget",
                           "layered_lock_gap_hedge"]).copy()
    basket_q = sub["basket_change"]          # for down-quarter definition
    rows = []

    def add(policy, net, cov):
        rows.append({"policy": policy,
                     **policy_metrics(net, basket_q, cov, cov * CARRY)})

    add("unhedged_vs_annual_budget", sub["basket_change_vs_annual_budget"], 0.0)
    for cov in (0.5, 1.0):
        add(f"fixed_{cov:.0%}_vs_annual_budget",
            sub["basket_change_vs_annual_budget"] - cov * sub["basis_hedge_change"]
            + cov * CARRY, cov)
        add(f"layered_{cov:.0%}_vs_annual_budget",
            sub["basket_change_vs_annual_budget"]
            - cov * (sub["basis_hedge_change"] + sub["layered_lock_gap_hedge"])
            + cov * CARRY, cov)
    return pd.DataFrame(rows), sub


def frontier_chart(metrics: pd.DataFrame) -> None:
    m = metrics[metrics["main_frontier"]].copy()
    m["efficient"] = frontier_efficient(m)
    fig, ax = plt.subplots(figsize=(10, 6))
    for _, r in m.iterrows():
        eff = bool(r["efficient"])
        ax.scatter(r["expected_cost_per_quarter"] * 100, r["var95"] * 100,
                   s=130 if eff else 70,
                   marker="o" if eff else "s",
                   edgecolors="darkgreen" if eff else "grey",
                   facecolors="green" if eff else "none", zorder=3)
        label = r["policy"]
        if r["family"] == "collar":
            label += f" ({r['scenario']})"
        offsets = {"layered_100%_vs_quarter_start": (6, -14),
                   "cvar_weights_lam0_cov100%": (6, 4),
                   "cvar_weights_lam0.5_cov100%": (6, -12),
                   "fixed_100%": (6, 6), "vol_scaled_63d": (6, 6),
                   "collar_+5/-5": (-78, -12), "fixed_50%": (6, 4),
                   "vol_scaled_252d": (6, 4)}
        dx, dy = offsets.get(r["policy"], (6, 6))
        ax.annotate(label, (r["expected_cost_per_quarter"] * 100,
                            r["var95"] * 100),
                    textcoords="offset points", xytext=(dx, dy), fontsize=8)
    eff_m = m[m["efficient"]].sort_values("expected_cost_per_quarter")
    ax.plot(eff_m["expected_cost_per_quarter"] * 100, eff_m["var95"] * 100,
            color="green", alpha=0.5, linestyle="--", label="Efficient frontier")
    ax.set_xlabel("Expected cost per quarter, ex ante (% of notional)\n"
                  "collars: mean synthetic premium (vol x1.2); "
                  "linear: coverage x 25bps carry scenario")
    ax.set_ylabel("VaR95 of quarterly net cost change (%)")
    ax.set_title("VaR frontier: protection bought vs tail retained\n"
                 "(45 quarters; VaR95 ~ 2nd-worst obs — <1pp gaps are noise)")
    ax.grid(alpha=0.3); ax.legend()
    fig.tight_layout()
    fig.savefig(RESULTS / "var_frontier.svg")
    plt.close(fig)


def payoff_chart() -> None:
    """Illustrative payoff shapes (basis = 0, vol 17% x1.2 premium)."""
    h = np.linspace(-0.30, 0.30, 301)
    fig, ax = plt.subplots(figsize=(10, 5.5))
    ax.plot(h * 100, h * 100, label="Unhedged")
    ax.plot(h * 100, np.full_like(h, CARRY * 100),
            label="Fixed 100% (carry 25bps)")
    for name, (cu, pd_) in [("collar_+10/-10", (0.10, 0.10)),
                            ("collar_+5/-10", (0.05, 0.10)),
                            ("protective_call_+10", (0.10, None))]:
        prem = collar_premium(0.17 * 1.2, cu, pd_)
        net = h - np.array([collar_payoff(x, cu, pd_) for x in h]) + prem
        ax.plot(h * 100, net * 100,
                label=f"{name} (premium {prem:.2%}/qtr scenario)")
    ax.axhline(0, color="black", linewidth=0.8)
    ax.axvline(0, color="black", linewidth=0.8)
    ax.set_xlabel("Hedge-portfolio / basket log change in quarter (%)")
    ax.set_ylabel("Net cost change (%)")
    ax.set_title("Payoff shapes, basis risk set to zero for illustration\n"
                 "(realised policies also carry basis risk; see report)")
    ax.grid(alpha=0.3); ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(RESULTS / "var_frontier_collar_payoff.svg")
    plt.close(fig)


def pct(x: float, dec: int = 1) -> str:
    return f"{x * 100:.{dec}f}%"


def table(df: pd.DataFrame, cols: list[tuple[str, str]]) -> list[str]:
    lines = ["| " + " | ".join(h for _, h in cols) + " |",
             "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        cells = []
        for col, _ in cols:
            v = r[col]
            if col in ("expected_cost_per_quarter",) and isinstance(v, float):
                cells.append(pct(v, 2))
            elif col == "avg_coverage" and isinstance(v, float):
                cells.append(f"{v:.0%}")
            elif isinstance(v, float) and abs(v) < 2:
                cells.append(pct(v))
            else:
                cells.append(str(v))
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def report(q, metrics, annual, sub) -> str:
    m = metrics.set_index(["policy", "scenario"])
    main = metrics[metrics["main_frontier"]].copy()
    main["efficient"] = frontier_efficient(main)
    n = int(main["n_quarters"].iloc[0])
    down_n = int(main["n_down_quarters"].iloc[0])

    def row(policy, scenario=None):
        sel = metrics[metrics["policy"] == policy]
        if scenario:
            sel = sel[sel["scenario"] == scenario]
        return sel.iloc[0]

    lines = [
        "# VaR frontier report — collars, layered hedge, CVaR weights",
        "",
        f"Protocol: identical to CFO report — {n} non-overlapping quarters "
        f"({q['decision_date'].iloc[0].date()} .. "
        f"{q['quarter_end_date'].iloc[-1].date()}), 252d formation, 63d "
        "horizon, walk-forward, no lookahead. Net cost change = basket log "
        "change - hedge payoff + cost paid; positive = overrun vs "
        "quarter-start. **Expected cost** (frontier x-axis) is ex ante: "
        "mean synthetic premium for collars, avg coverage x 25bps carry "
        "scenario for linear hedges. Realised mean and upside participation "
        f"(mean net change in the {down_n} quarters the basket fell) are "
        "shown separately — they contain 45 quarters of drift luck.",
        "",
        f"**Noise warning:** VaR95 with {n} quarters is ~the 2nd-worst "
        "observation. Differences below ~1pp are noise; no policy below is "
        "crowned on a sub-1pp gap.",
        "",
        "![VaR frontier](var_frontier.svg)",
        "",
        "## Frontier table (main policies; collars at vol x1.2 scenario)",
        "",
    ]
    cols = [("policy", "Policy"), ("avg_coverage", "Avg cov"),
            ("expected_cost_per_quarter", "Exp. cost/qtr"),
            ("var95", "VaR95"), ("cvar95", "CVaR95"),
            ("sd_net_cost_change", "SD"), ("worst_quarter", "Worst"),
            ("mean_net_cost_change", "Mean net"),
            ("upside_participation_down_qtrs", "Down-qtr mean"),
            ("efficient", "Efficient")]
    main_sorted = main.sort_values("expected_cost_per_quarter")
    lines += table(main_sorted, cols)
    eff_names = ", ".join(main_sorted[main_sorted["efficient"]]["policy"])
    lines += ["", f"Efficient (no policy with both lower expected cost and "
              f"lower VaR95): **{eff_names}**. Layered 100% sits exactly on "
              "fixed 100% vs quarter-start — see layered section. Frontier "
              "membership of collar_+5/-5 and vol_scaled_63d is within "
              "noise of each other and of fixed 50% (VaR gaps <1pp, "
              "expected-cost gaps ~0.02pp); the robust frontier points are "
              "unhedged -> fixed 50% -> fixed/layered 100%.", "",
              "![Collar payoff shapes](var_frontier_collar_payoff.svg)", "",
              "## 1. Options collars (synthetic premia — scenarios)", "",
              "Underlying = basis-hedge portfolio return (the tradable "
              "proxy; the basket itself is not tradable — a basket-underlying "
              "bound is in the CSV). European, r=0, no skew, vol = trailing "
              "252d realised hedge-portfolio vol x markup. **Premia are "
              "scenario prices, not market quotes.** Skew direction: "
              "commodity upside skew (supply shocks) would make the long "
              "call pricier and the short put cheaper than Black-Scholes — "
              "both legs against the collar buyer — so x1.2/x1.5 markups "
              "partially proxy that; a vol-risk-premium markup on both legs "
              "is not identical to skew.", ""]
    collar_rows = metrics[metrics["family"].isin(["collar", "collar_bound"])]
    lines += table(collar_rows,
                   [("policy", "Policy"), ("scenario", "Scenario"),
                    ("expected_cost_per_quarter", "Mean premium/qtr"),
                    ("var95", "VaR95"), ("cvar95", "CVaR95"),
                    ("sd_net_cost_change", "SD"),
                    ("upside_participation_down_qtrs", "Down-qtr mean")])
    for name in ("collar_+10/-10", "collar_+5/-10"):
        c = row(name, "vol x1.2")
        eq = row(f"fixed_equal_cost_{name}")
        lines += ["",
                  f"{name} (x1.2): mean premium {pct(c['expected_cost_per_quarter'], 2)}/qtr, "
                  f"VaR95 {pct(c['var95'])}, down-quarter mean "
                  f"{pct(c['upside_participation_down_qtrs'])}. Equal-expected-cost "
                  f"fixed coverage ({eq['avg_coverage']:.0%} at 25bps carry): "
                  f"VaR95 {pct(eq['var95'])}, down-quarter mean "
                  f"{pct(eq['upside_participation_down_qtrs'])}. The collar's "
                  "On VaR95 per expected-cost dollar the linear hedge "
                  "wins by a wide margin; what the premium buys is downside "
                  "participation (down-quarter mean), not tail reduction "
                  "— the CFO retains the first strike-width of every cost "
                  "increase, which is most of the VaR95 tail, plus basis "
                  "risk on top."]
    lines += ["", "## 2. Layered rolling hedge", "",
              "Layers: 25% of target locked at each of the four decision "
              "dates ending at the delivery quarter's start. **Vs "
              "quarter-start, layered is mathematically identical to fixed "
              "at the same coverage** — the position held during the quarter "
              "is the same; earlier locks only move mark-to-market into "
              "prior quarters. Layering changes the *budget reference*, so "
              "it is judged against a budget set 4 quarters before delivery "
              f"(subset n={len(sub)} quarters; fixed/unhedged on same subset):",
              ""]
    lines += table(annual,
                   [("policy", "Policy (vs annual budget)"),
                    ("n_quarters", "n"), ("mean_net_cost_change", "Mean"),
                    ("sd_net_cost_change", "SD"), ("var95", "VaR95"),
                    ("cvar95", "CVaR95"), ("worst_quarter", "Worst")])
    lock_sd = sub["layered_lock_gap_hedge"].std(ddof=1)
    single_sd = sub["hedge_start_vs_annual_budget"].std(ddof=1)
    lines += ["",
              f"Locked-price dispersion: SD of (quarter-start hedge level - "
              f"average lock level) = {pct(lock_sd)} vs SD of (quarter-start "
              f"- annual-budget level) = {pct(single_sd)} for a single "
              "decision-date lock measured against the budget date. "
              "Layering averages entry timing; it does not reduce "
              "quarter-ahead VaR vs quarter-start. Vs an annual budget it "
              "cuts SD/VaR95 materially in this sample because four locks "
              "average the budget-to-delivery price path a single "
              "quarter-start lock leaves fully exposed (fixed 100% vs "
              "annual budget is no better than unhedged on VaR95: it "
              "hedges only the delivery quarter, not the year of drift "
              "before it). Mean gaps vs annual budget contain rising-"
              "sample drift (earlier locks were cheaper ex post) and are "
              "not an expected saving; subset-n and noise warnings apply.",
              "", "## 3. CVaR-optimized weights + vol-scaled coverage", "",
              "**Overfit warning (loud):** CVaR95 weights minimise the tail "
              "of 252 formation days — ~13 tail observations for 6 weights. "
              "Constraints w>=0, sum<=1.2; shrinkage lambda toward OLS "
              "predeclared (0 / 0.5; lambda=1 is OLS = fixed).", ""]
    cvar_rows = metrics[metrics["family"] == "cvar_weights"]
    lines += table(cvar_rows,
                   [("policy", "Policy"), ("var95", "VaR95"),
                    ("cvar95", "CVaR95"), ("sd_net_cost_change", "SD"),
                    ("worst_quarter", "Worst"),
                    ("mean_net_cost_change", "Mean net")])
    f100 = row("fixed_100%")
    for lam in CVAR_SHRINKAGE:
        r = row(f"cvar_weights_lam{lam:g}_cov100%")
        lines.append(f"- CVaR weights lambda={lam:g} vs OLS fixed 100%: "
                     f"VaR95 {pct(r['var95'])} vs {pct(f100['var95'])} "
                     f"({(r['var95']-f100['var95'])*100:+.1f}pp), CVaR95 "
                     f"{pct(r['cvar95'])} vs {pct(f100['cvar95'])}, SD "
                     f"{pct(r['sd_net_cost_change'])} vs "
                     f"{pct(f100['sd_net_cost_change'])}.")
    lines += ["", "Vol-scaled coverage: coverage = clip(8.5% / forecast "
              "basket vol, 10%, 100%), target predeclared, forecast trailing "
              "63d/252d realised vol. Judged vs equal-average-coverage "
              "fixed — the bar z-tiers failed:", ""]
    for window in (63, 252):
        r = row(f"vol_scaled_{window}d")
        eq = row(f"fixed_equal_avg_vol_scaled_{window}d")
        lines.append(f"- Vol-scaled {window}d: avg coverage "
                     f"{r['avg_coverage']:.0%}, VaR95 {pct(r['var95'])} vs "
                     f"equal-avg fixed {pct(eq['var95'])} "
                     f"({(r['var95']-eq['var95'])*100:+.1f}pp), SD "
                     f"{pct(r['sd_net_cost_change'])} vs "
                     f"{pct(eq['sd_net_cost_change'])}, CVaR95 "
                     f"{pct(r['cvar95'])} vs {pct(eq['cvar95'])}.")
    lines += ["", "## Limitations", "",
              "- Synthetic option premia: Black-Scholes, European, r=0, no "
              "skew/smile, vol = trailing realised x markup scenarios. Real "
              "OTC collar quotes would differ, plausibly against the buyer "
              "(upside commodity skew).",
              "- Collar payoff is on the basis-hedge portfolio log change; "
              "basis risk vs the physical basket remains, as with futures.",
              "- Carry (25bps/qtr) is a scenario, unobservable from "
              "yfinance; frontier x-positions of linear policies scale "
              "with it. At carry=0 linear hedges have zero expected cost "
              "and the frontier collapses to fixed-100% — the collar case "
              "then rests only on downside participation.",
              "- Layered annual-budget comparison uses a subset "
              f"(n={len(sub)}) and a 4-quarter budget reference; not "
              "comparable to quarter-start VaR95 levels.",
              "- CVaR weights: ~13 tail obs in formation; walk-forward "
              "evaluation is honest but tail-optimisation may still be "
              "fitting formation noise.",
              f"- {n} quarters: VaR95/CVaR95 are tail order statistics. "
              "Research only, not hedging advice.", ""]
    return "\n".join(lines)


def main() -> None:
    logp, _ = build_log_prices(data_dir=ROOT / "data")
    basket = cost_basket(logp)
    q = run_frontier_quarters(logp, basket, FrontierConfig())
    metrics = build_policies(q)
    annual, sub = annual_budget_table(q)
    main = metrics[metrics["main_frontier"]].copy()
    metrics["efficient_main_frontier"] = np.nan
    metrics.loc[main.index, "efficient_main_frontier"] = \
        frontier_efficient(main).values.astype(float)
    metrics.to_csv(RESULTS / "var_frontier_metrics.csv", index=False)
    annual.to_csv(RESULTS / "var_frontier_annual_budget.csv", index=False)
    q_out = q.copy()
    for c in ["decision_date", "quarter_end_date"]:
        q_out[c] = pd.to_datetime(q_out[c]).dt.date
    q_out.to_csv(RESULTS / "var_frontier_quarters.csv", index=False)
    frontier_chart(metrics)
    payoff_chart()
    (RESULTS / "var_frontier_report.md").write_text(
        report(q, metrics, annual, sub))
    pd.set_option("display.width", 200)
    print(main[["policy", "scenario", "n_quarters", "avg_coverage",
                "expected_cost_per_quarter", "mean_net_cost_change",
                "sd_net_cost_change", "var95", "cvar95", "worst_quarter",
                "upside_participation_down_qtrs"]].to_string(index=False))
    print("\nAnnual budget subset:")
    print(annual.to_string(index=False))
    print("\nNon-main comparators:")
    print(metrics[~metrics["main_frontier"]][
        ["policy", "scenario", "avg_coverage", "expected_cost_per_quarter",
         "var95", "cvar95", "sd_net_cost_change",
         "upside_participation_down_qtrs"]].to_string(index=False))


if __name__ == "__main__":
    main()
