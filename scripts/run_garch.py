"""GARCH module: DCC hedge ratio + FHS conditional VaR + coverage scaling.

Same CFO quarterly calendar (45 non-overlapping quarters, 63d horizon,
walk-forward). Vol models use expanding formation; OLS comparator keeps
252d. Writes results/garch_metrics.csv, results/garch_quarters.csv,
results/garch_report.md, results/garch_conditional_vol.svg.
GARCH/DCC implemented in-repo with scipy MLE (no `arch` dependency).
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
from auto_cost_coint.cfo import LIQUID_LEGS, var_cvar       # noqa: E402
from auto_cost_coint.data import build_log_prices           # noqa: E402
from auto_cost_coint.garch import (                         # noqa: E402
    COMMON_MIN_FORMATION, GarchConfig, kupiec_lr, qlike,
    run_garch_quarters, run_monthly_calibration,
)

RESULTS = ROOT / "results"
VARIANTS = ["ols252", "ols_exp", "dcc", "dcc_shrunk", "dcc_clipped"]


def pct(x: float, dec: int = 1) -> str:
    return f"{x * 100:.{dec}f}%" if np.isfinite(x) else "n/a"


def policy_rows(q: pd.DataFrame, sample: str) -> list[dict]:
    basket = q["basket_change"]
    rows = []

    def add(policy, net, avg_cov, variant=None):
        var95, cvar95 = var_cvar(net, 0.95)
        row = {"section": "policy", "sample": sample, "name": policy,
               "n_quarters": len(net), "mean": float(net.mean()),
               "sd": float(net.std(ddof=1)), "var95": var95,
               "cvar95": cvar95, "worst": float(net.max()),
               "avg_coverage": float(avg_cov)}
        if variant:
            wcols = [f"w_{variant}_{leg}" for leg in LIQUID_LEGS]
            row["weight_turnover_l1"] = float(
                q[wcols].diff().abs().sum(axis=1).mean())
            row["weight_sum_mean"] = float(q[f"weight_sum_{variant}"].mean())
            row["max_abs_weight"] = float(q[f"max_abs_weight_{variant}"].max())
            row["eff_in_mean"] = float(q[f"eff_in_{variant}"].mean())
            row["eff_out_mean"] = float(q[f"eff_out_{variant}"].mean())
        rows.append(row)

    add("unhedged", basket, 0.0)
    for variant in VARIANTS:
        hedge = q[f"hedge_change_{variant}"]
        for cov in (0.5, 1.0):
            add(f"{variant}_cov{cov:.0%}", basket - cov * hedge, cov, variant)
    # Coverage scaling on OLS-252 hedge + equal-average fixed comparators
    hedge = q["hedge_change_ols252"]
    for name, covcol in [("garch_scaled", "coverage_garch_scaled"),
                         ("ewma_scaled", "coverage_ewma_scaled")]:
        cov = q[covcol]
        add(name, basket - cov * hedge, float(cov.mean()))
        add(f"fixed_equal_avg_{name}",
            basket - float(cov.mean()) * hedge, float(cov.mean()))
    return rows


def vol_rows(q: pd.DataFrame, sample: str) -> list[dict]:
    rows = []
    for model, col in [("garch", "fc_var_garch"), ("ewma", "fc_var_ewma"),
                       ("rv63", "fc_var_rv63"), ("rv252", "fc_var_rv252")]:
        fc_vol = np.sqrt(q[col] * 252)
        rows.append({
            "section": "vol_scoreboard", "sample": sample, "name": model,
            "n_quarters": len(q),
            # QLIKE in (%^2) variance units, matching parent prototype scale
            "qlike": qlike(q[col].values * 10_000,
                           q["realised_var_daily"].values * 10_000),
            "vol_corr": float(np.corrcoef(fc_vol, q["realised_vol_ann"])[0, 1]),
            "mean_fc_vol_ann": float(fc_vol.mean()),
            "mean_realised_vol_ann": float(q["realised_vol_ann"].mean()),
        })
    return rows


def calibration_rows(q: pd.DataFrame, sample: str,
                     monthly: pd.DataFrame | None = None) -> list[dict]:
    rows = []
    buffers = [("fhs_basket", "fhs_var95", q["basket_change"]),
               ("fhs_basket_mu0", "fhs_var95_mu0", q["basket_change"]),
               ("gauss_garch_basket", "gauss_garch_var95", q["basket_change"]),
               ("gauss_ewma_basket", "gauss_ewma_var95", q["basket_change"]),
               ("static_hist_basket", "static_hist_var95", q["basket_change"]),
               ("fhs_net50", "fhs_var95_net50",
                q["basket_change"] - 0.5 * q["hedge_change_ols252"]),
               ("fhs_net100", "fhs_var95_net100",
                q["basket_change"] - q["hedge_change_ols252"])]
    med_vol = q["fc_vol_garch_ann"].median()
    for name, col, realised in buffers:
        buf = q[col]
        exceed = int((realised > buf).sum())
        lr, p = kupiec_lr(exceed, len(q))
        hi = q["fc_vol_garch_ann"] >= med_vol
        rows.append({
            "section": "calibration", "sample": sample, "name": name,
            "n_quarters": len(q), "exceedances": exceed,
            "exceedance_rate": exceed / len(q),
            "kupiec_lr": lr, "kupiec_p": p,
            "avg_buffer": float(buf.mean()),
            "avg_buffer_high_vol": float(buf[hi].mean()),
            "avg_buffer_low_vol": float(buf[~hi].mean()),
            "exceed_high_vol": int((realised[hi] > buf[hi]).sum()),
            "exceed_low_vol": int((realised[~hi] > buf[~hi]).sum()),
            "n_high_vol": int(hi.sum()), "n_low_vol": int((~hi).sum()),
        })
    if monthly is not None:
        for name, col in [("fhs_basket_monthly", "fhs_var95"),
                          ("fhs_basket_mu0_monthly", "fhs_var95_mu0"),
                          ("gauss_garch_basket_monthly", "gauss_garch_var95")]:
            buf, realised = monthly[col], monthly["basket_change"]
            exceed = int((realised > buf).sum())
            lr, p = kupiec_lr(exceed, len(monthly))
            rows.append({
                "section": "calibration", "sample": "monthly_overlap",
                "name": name, "n_quarters": len(monthly),
                "exceedances": exceed,
                "exceedance_rate": exceed / len(monthly),
                "kupiec_lr": lr, "kupiec_p": p,
                "avg_buffer": float(buf.mean()),
            })
    return rows


def chart(q: pd.DataFrame) -> None:
    fig, axes = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    x = pd.to_datetime(q["decision_date"])
    ax = axes[0]
    ax.plot(x, q["fc_vol_garch_ann"] * 100, label="GARCH forecast vol (63d avg)")
    ax.plot(x, q["fc_vol_ewma_ann"] * 100, label="EWMA vol", alpha=0.7)
    ax.plot(x, q["realised_vol_ann"] * 100, label="Realised vol next quarter",
            alpha=0.7, linestyle="--")
    ax2 = ax.twinx()
    ax2.plot(x, q["fhs_var95"] * 100, color="darkred", alpha=0.8,
             label="FHS VaR95 buffer (basket, %)")
    ax2.plot(x, q["static_hist_var95"] * 100, color="grey", alpha=0.8,
             linestyle=":", label="Static historical buffer (%)")
    ax.set_ylabel("Annualised vol (%)")
    ax2.set_ylabel("Quarterly VaR95 buffer (%)")
    ax.set_title("Conditional vol and FHS budget buffer by decision date\n"
                 "(45 quarters; buffer = 95th pct of simulated basket change)")
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, fontsize=8, loc="upper left")
    ax.grid(alpha=0.3)

    ax = axes[1]
    for variant in ("ols252", "dcc", "dcc_shrunk"):
        wcols = [f"w_{variant}_{leg}" for leg in LIQUID_LEGS]
        turn = q[wcols].diff().abs().sum(axis=1)
        ax.plot(x, turn, marker="o", ms=3, label=f"{variant} L1 turnover")
    ax.set_ylabel("Weight turnover (L1, per quarter)")
    ax.set_xlabel("Decision date")
    ax.set_title("Hedge-weight turnover: DCC vs OLS")
    ax.legend(fontsize=8); ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(RESULTS / "garch_conditional_vol.svg")
    plt.close(fig)


def md_table(df: pd.DataFrame, cols: list[tuple[str, str]],
             pct_cols: set[str]) -> list[str]:
    lines = ["| " + " | ".join(h for _, h in cols) + " |",
             "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        cells = []
        for col, _ in cols:
            v = r[col]
            if col in pct_cols and isinstance(v, (float, np.floating)):
                cells.append(pct(float(v)))
            elif isinstance(v, (float, np.floating)):
                cells.append(f"{v:.3f}" if np.isfinite(v) else "n/a")
            else:
                cells.append(str(v))
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def main() -> None:
    logp, _ = build_log_prices(data_dir=ROOT / "data")
    basket = cost_basket(logp)
    cfg = GarchConfig()
    q = run_garch_quarters(logp, basket, cfg)
    monthly = run_monthly_calibration(logp, basket, cfg) \
        if cfg.monthly_calibration else None
    q_out = q.copy()
    q_out["decision_date"] = pd.to_datetime(q_out["decision_date"]).dt.date
    q_out["quarter_end_date"] = pd.to_datetime(
        q_out["quarter_end_date"]).dt.date
    q_out.to_csv(RESULTS / "garch_quarters.csv", index=False)

    common = q[q["formation_returns"] >= COMMON_MIN_FORMATION].copy()
    rows = (policy_rows(q, "full45") + policy_rows(common, "common756")
            + vol_rows(q, "full45") + vol_rows(common, "common756")
            + calibration_rows(q, "full45", monthly)
            + calibration_rows(common, "common756"))
    metrics = pd.DataFrame(rows)
    metrics.to_csv(RESULTS / "garch_metrics.csv", index=False)
    chart(q)

    def get(section, sample, name, col):
        m = metrics[(metrics.section == section)
                    & (metrics["sample"] == sample)
                    & (metrics.name == name)]
        return float(m[col].iloc[0])

    lines = [
        "# GARCH report — DCC hedge ratio, FHS conditional VaR, coverage scaling",
        "",
        f"Protocol: CFO quarterly calendar, {len(q)} non-overlapping quarters "
        f"({pd.to_datetime(q.decision_date).min().date()} .. "
        f"{pd.to_datetime(q.quarter_end_date).max().date()}), 63d horizon, "
        "walk-forward, no lookahead. Carry = 0 (matches CFO headline table). "
        "Vol models: expanding formation; OLS comparator: trailing 252d "
        "(CFO protocol) plus expanding-window OLS control. Common-sample "
        f"cut: formation >= {COMMON_MIN_FORMATION} returns "
        f"(n={len(common)} quarters), comparators recomputed identically.",
        "",
        "Dependency: GARCH/DCC implemented in-repo with scipy MLE; the "
        "`arch` package (awesome-quant candidate) was NOT added — recursions "
        "are short, stationarity is enforced by parameter transform, and "
        "tests cover simulated parameter recovery. Trade-off: we own "
        "optimizer robustness.",
        "",
        "## Math in one page",
        "",
        "- GARCH(1,1): r_t = mu + eps_t, eps_t = sigma_t z_t, "
        "sigma2_t = omega + alpha eps2_{t-1} + beta sigma2_{t-1}. "
        "Persistence alpha+beta near 1 = vol shocks decay slowly; "
        "63d-ahead average variance mean-reverts from next-day variance "
        "toward omega/(1-alpha-beta) at rate (alpha+beta)^h.",
        "- DCC(1,1) two-step: univariate GARCH per series -> standardized "
        "residuals z -> Q_t = (1-a-b)Qbar + a z_{t-1}z'_{t-1} + b Q_{t-1}, "
        "R_t = diag(Q_t)^-1/2 Q_t diag(Q_t)^-1/2, "
        "Sigma_t = D_t R_t D_t. Hedge weights at decision date: "
        "w = Sigma_legs^-1 cov(legs, basket) using next-day conditional "
        "Sigma. Estimation error compounds: 7 univariate fits + 2 DCC "
        "params + 21 correlations, early quarters on ~252 returns.",
        "- FHS: resample standardized residuals iid (post-filter they are "
        "approximately iid; blocks would re-inject removed clustering), "
        "run the vol recursion pathwise 63d, read quantiles. Seed fixed; "
        f"{cfg.fhs_paths:,} paths.",
        "- Coverage scaling: coverage = clip(0.5 * mean forecast vol seen "
        "so far / current forecast vol, 0.1, 1.0) — target calibrated on "
        "past+current forecasts only, average coverage ~50% by construction; "
        "judged vs equal-average-coverage fixed (the bar realized-vol "
        "scaling failed) and vs EWMA scaling head-to-head.",
        "",
        "## Parameter estimates (expanding fits, across decision dates)",
        "",
        f"- Basket GARCH: alpha median {q.garch_alpha.median():.3f}, "
        f"beta median {q.garch_beta.median():.3f}, persistence median "
        f"{q.garch_persistence.median():.3f} "
        f"(range {q.garch_persistence.min():.3f}..{q.garch_persistence.max():.3f}).",
        f"- DCC: a median {q.dcc_a.median():.3f}, b median "
        f"{q.dcc_b.median():.3f} (correlation persistence a+b median "
        f"{(q.dcc_a + q.dcc_b).median():.3f}). Small a = correlations move "
        "slowly; DCC weights then resemble a smoothed covariance, not a "
        "fast regime switch.",
        "",
        "## 1. DCC hedge ratio vs OLS (full 45 quarters, carry 0)",
        "",
    ]
    pol = metrics[(metrics.section == "policy")
                  & (metrics["sample"] == "full45")]
    show = pol[pol.name.isin(
        ["unhedged", "ols252_cov50%", "ols252_cov100%", "ols_exp_cov100%",
         "dcc_cov50%", "dcc_cov100%", "dcc_shrunk_cov50%",
         "dcc_shrunk_cov100%", "dcc_clipped_cov100%"])]
    lines += md_table(show, [("name", "Policy"), ("mean", "Mean"),
                             ("sd", "SD"), ("var95", "VaR95"),
                             ("cvar95", "CVaR95"), ("worst", "Worst"),
                             ("weight_turnover_l1", "Turnover L1"),
                             ("eff_in_mean", "Eff. in"),
                             ("eff_out_mean", "Eff. out")],
                      {"mean", "sd", "var95", "cvar95", "worst"})
    dcc100 = get("policy", "full45", "dcc_cov100%", "var95")
    ols100 = get("policy", "full45", "ols252_cov100%", "var95")
    shr100 = get("policy", "full45", "dcc_shrunk_cov100%", "var95")
    lines += [
        "",
        f"DCC cov100 VaR95 {pct(dcc100)} vs OLS-252 {pct(ols100)} "
        f"({(dcc100 - ols100) * 100:+.1f}pp); shrunk (lambda=0.5 toward OLS) "
        f"{pct(shr100)}. Gaps under ~1pp on 45 quarters (VaR95 ~ 2nd-worst "
        "observation) are noise — no crowning. Raw DCC weights spiked "
        "once (ALI leg 1.81 in 2018-03, weight sum 2.44) when its "
        "conditional vol collapsed; shrinkage/clipping exist for exactly "
        "this estimation-error tail. Hedge effectiveness = "
        "1 - var(net daily)/var(basket daily), in = formation 252d "
        "(in-sample for OLS-252), out = realised quarter daily returns.",
        "",
        f"Common-sample (n={len(common)}, formation >=756d): DCC cov100 "
        f"VaR95 {pct(get('policy', 'common756', 'dcc_cov100%', 'var95'))} vs "
        f"OLS-252 {pct(get('policy', 'common756', 'ols252_cov100%', 'var95'))} "
        f"vs OLS-expanding {pct(get('policy', 'common756', 'ols_exp_cov100%', 'var95'))} "
        f"vs DCC-shrunk {pct(get('policy', 'common756', 'dcc_shrunk_cov100%', 'var95'))}.",
        "",
        "## 2. FHS conditional VaR calibration (basket, full 45)",
        "",
    ]
    cal = metrics[(metrics.section == "calibration")
                  & (metrics["sample"] == "full45")]
    lines += md_table(cal, [("name", "Buffer"), ("n_quarters", "n"),
                            ("exceedances", "Exceed."),
                            ("exceedance_rate", "Rate"),
                            ("kupiec_p", "Kupiec p"),
                            ("avg_buffer", "Avg buffer"),
                            ("avg_buffer_low_vol", "Buf low-vol"),
                            ("avg_buffer_high_vol", "Buf high-vol")],
                      {"exceedance_rate", "avg_buffer", "avg_buffer_low_vol",
                       "avg_buffer_high_vol"})
    fhs_exc = int(get("calibration", "full45", "fhs_basket", "exceedances"))
    lines += [
        "",
        f"Nominal exceedance 5% => ~2.25 expected in 45 quarters; FHS "
        f"basket buffer was exceeded {fhs_exc} times. Calibration inference "
        "at this n is weak (Kupiec test has low power; failing to reject "
        "is not proof of calibration). The conditional buffer's value is "
        "regime differentiation: compare avg buffer in high- vs low-vol "
        "halves above vs the static buffer, which by construction barely "
        "moves. Monthly-overlap supplement (dependent outcomes, descriptive "
        f"only): FHS exceedance "
        f"{pct(get('calibration', 'monthly_overlap', 'fhs_basket_monthly', 'exceedance_rate'))} "
        f"over {int(get('calibration', 'monthly_overlap', 'fhs_basket_monthly', 'n_quarters'))} "
        "monthly starts. Drift mu is fixed at formation mean — buffer "
        "levels inherit drift-estimation error (mu=0 sensitivity row: "
        "extrapolating 2015's negative formation drift shrank the first "
        "quarters' buffers badly). Exceedances concentrated in the "
        "low-forecast-vol half would mean the conditional buffer is "
        "thinnest exactly before calm-to-jump transitions — and that is "
        f"what happened: {int(get('calibration', 'full45', 'fhs_basket', 'exceed_low_vol'))} "
        f"of {fhs_exc} exceedances fell in the low-forecast-vol half. "
        "Conditional buffers differentiate regimes (avg "
        f"{pct(get('calibration', 'full45', 'fhs_basket', 'avg_buffer_low_vol'))} low-vol vs "
        f"{pct(get('calibration', 'full45', 'fhs_basket', 'avg_buffer_high_vol'))} high-vol) "
        "but are systematically too thin overall: avg buffer "
        f"{pct(get('calibration', 'full45', 'fhs_basket', 'avg_buffer'))} vs static "
        f"{pct(get('calibration', 'full45', 'static_hist_basket', 'avg_buffer'))}, "
        "which was exceeded less often. A CFO using FHS buffers would "
        "need an explicit conservatism multiplier, calibrated out-of-sample.",
        "",
        "## 3. Coverage scaling + vol-forecast scoreboard",
        "",
    ]
    show2 = pol[pol.name.isin(
        ["garch_scaled", "fixed_equal_avg_garch_scaled", "ewma_scaled",
         "fixed_equal_avg_ewma_scaled", "ols252_cov50%"])]
    lines += md_table(show2, [("name", "Policy"), ("avg_coverage", "Avg cov"),
                              ("sd", "SD"), ("var95", "VaR95"),
                              ("cvar95", "CVaR95"), ("worst", "Worst")],
                      {"avg_coverage", "sd", "var95", "cvar95", "worst"})
    lines += [""]
    vol = metrics[(metrics.section == "vol_scoreboard")
                  & (metrics["sample"] == "full45")]
    lines += md_table(vol, [("name", "Vol model"), ("qlike", "QLIKE"),
                            ("vol_corr", "Vol corr"),
                            ("mean_fc_vol_ann", "Mean fc vol"),
                            ("mean_realised_vol_ann", "Mean realised vol")],
                      {"mean_fc_vol_ann", "mean_realised_vol_ann"})
    gs = get("policy", "full45", "garch_scaled", "var95")
    eq = get("policy", "full45", "fixed_equal_avg_garch_scaled", "var95")
    es = get("policy", "full45", "ewma_scaled", "var95")
    lines += [
        "",
        f"GARCH-scaled VaR95 {pct(gs)} vs equal-average fixed {pct(eq)} "
        f"({(gs - eq) * 100:+.1f}pp) vs EWMA-scaled {pct(es)}. QLIKE lower "
        "is better; vol corr is forecast vs realised next-quarter vol. "
        "This replicates/extends the parent prototype (37q, 756d rolling: "
        "GARCH QLIKE 1.213 vs EWMA 1.156) on the CFO calendar with "
        "expanding formation.",
        "",
        "## Limitations",
        "",
        "- 45 quarters: VaR95 ~ 2nd-worst obs; <1pp gaps are noise. "
        "Calibration: ~2 expected exceedances; Kupiec power is low.",
        "- DCC estimation error: 7 series, early quarters ~252 formation "
        "returns; next-day conditional Sigma used for a 63d hedge "
        "(horizon-averaged covariance would differ).",
        "- Gaussian GARCH innovations for estimation; FHS relaxes the "
        "distribution via residual resampling but keeps mu fixed at "
        "formation mean and assumes filtered residuals iid.",
        "- yfinance continuous futures basis/roll caveats from README "
        "apply unchanged. Research only, not investment advice.",
        "",
        "![Conditional vol and buffer](garch_conditional_vol.svg)",
        "",
    ]
    (RESULTS / "garch_report.md").write_text("\n".join(lines))
    print(metrics.to_string(index=False))
    print(f"\nquarters={len(q)} common={len(common)} "
          f"monthly={0 if monthly is None else len(monthly)}")


if __name__ == "__main__":
    main()
