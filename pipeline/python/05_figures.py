"""
Model 3 Stage 05: Generate 4 Main + 2 SI 300 DPI Figures & Rich Explorer Bundle (Python)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "data"
OUTPUT_DIR = ROOT_DIR / "output"
FIG_DIR = OUTPUT_DIR / "figures"
TAB_DIR = OUTPUT_DIR / "tables"
PUBLIC_DATA_DIR = ROOT_DIR / "public" / "data"


def apply_clean_style() -> None:
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 9.5,
        "axes.facecolor": "#ffffff",
        "figure.facecolor": "#ffffff",
        "axes.edgecolor": "#334155",
        "axes.linewidth": 0.8,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "grid.color": "#e2e8f0",
        "grid.linewidth": 0.6,
    })


def repel_annotations(ax: plt.Axes, points: list[tuple[float, float, str]], x_span: float, y_span: float) -> None:
    placed: list[tuple[float, float]] = []
    for x, y, label in points:
        dx, dy = 0.015 * x_span, 0.015 * y_span
        tx, ty = x + dx, y + dy
        for _ in range(12):
            collision = any(abs(tx - px) < 0.055 * x_span and abs(ty - py) < 0.045 * y_span for px, py in placed)
            if not collision:
                break
            ty += 0.042 * y_span
            if ty > ax.get_ylim()[1] - 0.05 * y_span:
                ty = y - 0.055 * y_span
                tx += 0.035 * x_span
        placed.append((tx, ty))
        ax.annotate(
            label,
            xy=(x, y),
            xytext=(tx, ty),
            fontsize=7.8,
            color="#0f172a",
            arrowprops={"arrowstyle": "-", "color": "#94a3b8", "lw": 0.6, "shrinkA": 0, "shrinkB": 3},
        )


def save_dual(fig: plt.Figure, stem: str) -> None:
    fig.savefig(FIG_DIR / f"{stem}.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIG_DIR / f"{stem}.pdf", dpi=300, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    PUBLIC_DATA_DIR.mkdir(parents=True, exist_ok=True)
    apply_clean_style()

    ann = pd.read_parquet(DATA_DIR / "tci_annual_scored.parquet")
    ev_df = pd.read_parquet(DATA_DIR / "event_study_cars.parquet")
    r_sum = json.loads((OUTPUT_DIR / "r_tci_summary.json").read_text(encoding="utf-8"))
    st_df = pd.read_csv(TAB_DIR / "stata_tci_main.csv")
    did_df = pd.read_csv(TAB_DIR / "stata_did_event_study.csv")
    lp_df = pd.read_csv(TAB_DIR / "stata_local_projections.csv")
    dml_df = pd.read_csv(TAB_DIR / "dml_estimates.csv")
    het_df = pd.read_csv(TAB_DIR / "heterogeneity_cates.csv")
    mv64 = pd.read_csv(TAB_DIR / "multiverse_64specs.csv")
    pl_df = pd.read_csv(TAB_DIR / "placebo_tests.csv")
    perm_draws = json.loads((TAB_DIR / "placebo_perm_draws.json").read_text(encoding="utf-8"))
    prov01 = json.loads((OUTPUT_DIR / "stage01_provenance.json").read_text(encoding="utf-8"))
    prov01b = json.loads((OUTPUT_DIR / "stage01b_provenance.json").read_text(encoding="utf-8"))
    prov01c = json.loads((OUTPUT_DIR / "stage01c_provenance.json").read_text(encoding="utf-8"))

    # --- Figure 1: Talk vs Verified Green Action Frontier ---
    iss_df = pd.DataFrame(r_sum["issuer_ranking"])
    fig, ax = plt.subplots(figsize=(8.0, 5.6), dpi=300)
    sc = ax.scatter(
        iss_df["realized_action_score"],
        iss_df["talk_rhetoric_score"],
        c=iss_df["ncskew"].fillna(0.0),
        cmap="RdYlBu_r",
        s=55,
        alpha=0.88,
        edgecolors="#1e293b",
        linewidths=0.6,
    )
    ax.plot([0.0, 1.0], [0.0, 1.0], "--", color="#64748b", lw=1.1, label="45° Talk–Action Parity Frontier")
    cbar = fig.colorbar(sc, ax=ax, pad=0.02)
    cbar.set_label("Mean Crash Risk (NCSKEW)")

    top_gap = iss_df.nlargest(8, "talk_action_gap")
    pts = [(float(r["realized_action_score"]), float(r["talk_rhetoric_score"]), str(r["ticker"])) for _, r in top_gap.iterrows()]
    ax.set_xlim(0.0, 0.95)
    ax.set_ylim(0.05, 0.95)
    repel_annotations(ax, pts, 0.95, 0.90)

    ax.grid(True)
    ax.legend(loc="lower right", frameon=True, framealpha=0.9, fontsize=8.5)
    ax.set_xlabel("Verified Green Action Index (Low-Carbon CapEx + Clean Tech + Emissions)")
    ax.set_ylabel("Sentence-Stance Climate Rhetoric (SEC 10-K / 20-F)")
    ax.set_title("Corporate Decarbonization Talk–Action Frontier", fontweight="bold", loc="left", fontsize=11.5)
    fig.text(
        0.01, 0.005,
        f"Source: SEC EDGAR 10-K/20-F, XBRL & market feeds (N = {len(iss_df)} issuers, {prov01['n_annual_filings']} filings). Points above dashed line exhibit Talk–Action Gaps.",
        fontsize=7.3, color="#475569",
    )
    save_dual(fig, "fig01_talk_action_frontier")

    # --- Figure 2: Regulatory Milestone CARs & Staggered DiD ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.6), dpi=300)
    latest_gap = ann.sort_values("filing_date").groupby("ticker", as_index=False).last()[["ticker", "talk_action_gap_z"]]
    ev_m = ev_df.merge(latest_gap, on="ticker", how="inner")
    q_hi = ev_m["talk_action_gap_z"].quantile(0.67)
    q_lo = ev_m["talk_action_gap_z"].quantile(0.33)
    ev_m["tier"] = np.where(ev_m["talk_action_gap_z"] >= q_hi, "High-Gap (Top Tercile)", np.where(ev_m["talk_action_gap_z"] <= q_lo, "Credible (Bottom Tercile)", "Mid"))
    sub_ev = ev_m[ev_m["tier"] != "Mid"]
    car_agg = sub_ev.groupby(["tier", "rel_day"], as_index=False)["car_pct"].agg(["mean", "sem"]).reset_index()

    for tier_lbl, col in [("Credible (Bottom Tercile)", "#0f766e"), ("High-Gap (Top Tercile)", "#9f1d35")]:
        d_t = car_agg[car_agg["tier"] == tier_lbl].sort_values("rel_day")
        ax1.plot(d_t["rel_day"], d_t["mean"], color=col, lw=1.8, label=tier_lbl)
        ax1.fill_between(d_t["rel_day"], d_t["mean"] - 1.96 * d_t["sem"], d_t["mean"] + 1.96 * d_t["sem"], color=col, alpha=0.14)
    ax1.axvline(0, color="#334155", ls="--", lw=1.0)
    ax1.axhline(0, color="#94a3b8", lw=0.7)
    ax1.grid(True)
    ax1.legend(loc="best", fontsize=8)
    ax1.set_xlabel("Trading Days Relative to Policy Milestone")
    ax1.set_ylabel("Cumulative Abnormal Return (%)")
    ax1.set_title("A. Regulatory Milestone CARs [-20, +60]", fontweight="bold", loc="left", fontsize=10.5)

    ax2.errorbar(
        did_df["rel_k"], did_df["beta"],
        yerr=[did_df["beta"] - did_df["ci_low"], did_df["ci_high"] - did_df["beta"]],
        fmt="o-", color="#1d4ed8", ecolor="#64748b", capsize=3.5, lw=1.7, markersize=5.5,
    )
    ax2.axvline(-0.5, color="#9f1d35", ls="--", lw=1.0, label="EU CSRD Wave 1 Assurance (2025Q1)")
    ax2.axhline(0, color="#94a3b8", lw=0.8)
    ax2.grid(True)
    ax2.legend(loc="best", fontsize=8)
    ax2.set_xlabel("Quarters Relative to CSRD Wave 1 Effective Period")
    ax2.set_ylabel("DiD Effect on Talk–Action Gap (Z)")
    pre_p = float(did_df["pre_trend_p"].iloc[0])
    ax2.set_title(f"B. Staggered DiD Event-Time (Pre-trend p = {pre_p:.3f})", fontweight="bold", loc="left", fontsize=10.5)
    fig.text(
        0.01, 0.005,
        "Note: Panel A averages market-model CARs across SEC climate-rule & EU CSRD milestones. Panel B shows two-way FE DiD coefficients with 95% issuer-clustered CIs.",
        fontsize=7.3, color="#475569",
    )
    fig.tight_layout(rect=[0, 0.03, 1, 1])
    save_dual(fig, "fig02_event_study_did")

    # --- Figure 3: Portfolio Factor Alphas & Local Projections ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.6), dpi=300)
    p_ser = pd.DataFrame(r_sum["monthly_portfolio_series"])
    if not p_ser.empty:
        x_idx = np.arange(len(p_ser))
        ax1.plot(x_idx, p_ser["cum_ew_gross"] * 100, color="#0f766e", lw=1.9, label="EW Long–Short (Gross)")
        ax1.plot(x_idx, p_ser["cum_ew_net25"] * 100, color="#1d4ed8", lw=1.6, ls="--", label="EW Long–Short (Net 25 bps)")
        ax1.plot(x_idx, p_ser["cum_vw_gross"] * 100, color="#b45309", lw=1.6, ls=":", label="VW Long–Short (Gross)")
        step = max(1, len(p_ser) // 6)
        ax1.set_xticks(x_idx[::step])
        ax1.set_xticklabels([str(v) for v in p_ser["ym"].iloc[::step]], rotation=25, fontsize=8)
    ax1.axhline(0, color="#94a3b8", lw=0.8)
    ax1.grid(True)
    ax1.legend(loc="best", fontsize=8)
    ax1.set_xlabel("Rebalance Month (YYYYMM)")
    ax1.set_ylabel("Cumulative Spread Return (%)")
    ax1.set_title("A. Credibility Long (Q1) – Short (Q5) Equity Curve", fontweight="bold", loc="left", fontsize=10.5)

    qa_df = pd.DataFrame(r_sum["quintile_alphas"])
    cols_q = ["#0f766e", "#1d4e89", "#64748b", "#b45309", "#9f1d35"]
    ax2.bar(qa_df["quintile"], qa_df["ff5m_alpha_ann_pct"], color=cols_q, edgecolor="#ffffff", width=0.6)
    ax2.axhline(0, color="#334155", lw=0.8)
    ax2.grid(axis="y")
    ax2.set_ylabel("Annualized FF5+Mom Alpha (%/yr)")
    ax2.set_title(f"B. Quintile FF5+Mom Alphas (GRS p = {r_sum['grs_test']['p_value']:.3f})", fontweight="bold", loc="left", fontsize=10.5)
    fig.text(
        0.01, 0.005,
        f"Source: Strictly lagged monthly sorts vs. Kenneth French 5F+Mom. Mean monthly two-sided turnover = {r_sum['mean_monthly_turnover']:.1%}.",
        fontsize=7.3, color="#475569",
    )
    fig.tight_layout(rect=[0, 0.03, 1, 1])
    save_dual(fig, "fig03_portfolio_factor_alphas")

    # --- Figure 4: 64-Specification Multiverse + Placebo Inset ---
    fig, (ax_top, ax_bot) = plt.subplots(2, 1, figsize=(9.8, 6.4), dpi=300, gridspec_kw={"height_ratios": [2.2, 1.4]}, sharex=True)
    mv_s = mv64.sort_values("beta").reset_index(drop=True)
    x_sp = np.arange(1, len(mv_s) + 1)
    sig_mask = mv_s["p_value"] < 0.05
    ax_top.errorbar(
        x_sp[sig_mask], mv_s.loc[sig_mask, "beta"],
        yerr=1.96 * mv_s.loc[sig_mask, "se"], fmt="o", color="#0f766e", ecolor="#99f6e4", capsize=2.0, markersize=4.0, label="p < 0.05"
    )
    ax_top.errorbar(
        x_sp[~sig_mask], mv_s.loc[~sig_mask, "beta"],
        yerr=1.96 * mv_s.loc[~sig_mask, "se"], fmt="o", color="#64748b", ecolor="#cbd5e1", capsize=2.0, markersize=4.0, label="p >= 0.05"
    )
    ax_top.axhline(0, color="#9f1d35", ls="--", lw=1.0)
    y_lo = float((mv_s["beta"] - 1.96 * mv_s["se"]).min()) - 0.5
    y_hi = float((mv_s["beta"] + 1.96 * mv_s["se"]).max()) + 0.6
    ax_top.set_ylim(min(y_lo, -2.5), max(y_hi, 2.5))
    ax_top.grid(True)
    ax_top.legend(loc="upper left", fontsize=8)
    ax_top.set_ylabel("Point Estimate (+1 SD Gap)")
    ax_top.set_title("64-Specification Multiverse Curve & Permutation Null", fontweight="bold", loc="left", fontsize=11)

    inset = ax_top.inset_axes([0.65, 0.08, 0.32, 0.33])
    inset.hist(perm_draws, bins=18, color="#cbd5e1", edgecolor="#475569", density=True)
    inset.axvline(float(mv_s["beta"].median()), color="#0f766e", lw=1.6)
    inset.set_title("250-Draw Placebo Null", fontsize=7.5, pad=3)
    inset.tick_params(labelsize=6.5)

    choices = [
        ("NCSKEW Outcome", mv_s["outcome"] == "ncskew"),
        ("Stance NLP", mv_s["rhetoric"] == "stance_nlp"),
        ("Incl. Emissions", mv_s["action_proxy"] == "green_capex_emiss"),
        ("EB Shrunk", mv_s["shrinkage"] == "eb_shrunk"),
        ("Size Weighted", mv_s["weighting"] == "size_wt"),
        ("Sec×Qtr+Ctrl", mv_s["fe_controls"] == "secyq_ctrl"),
    ]
    for r_i, (_, cond) in enumerate(choices):
        ax_bot.scatter(x_sp, np.where(cond, r_i, np.nan), color="#1e293b", s=16, marker="|")
    ax_bot.set_yticks(range(len(choices)))
    ax_bot.set_yticklabels([c[0] for c in choices], fontsize=8)
    ax_bot.set_ylim(-0.6, len(choices) - 0.4)
    ax_bot.set_xlabel("Specification Rank (Ordered by Point Estimate)")
    ax_bot.grid(axis="x")
    fig.tight_layout()
    save_dual(fig, "fig04_multiverse_spec_curve")

    # --- Figure S1: Sentence Stance Breakdown & Heterogeneity CATEs ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.6), dpi=300)
    sec_nlp = ann.groupby("sector", as_index=False)[["share_unbacked_aspiration", "share_funded_action", "share_negative_disclaimer"]].mean().sort_values("share_unbacked_aspiration")
    y_pos = np.arange(len(sec_nlp))
    ax1.barh(y_pos - 0.22, sec_nlp["share_unbacked_aspiration"] * 100, height=0.22, color="#9f1d35", label="Unbacked Aspiration (%)")
    ax1.barh(y_pos, sec_nlp["share_funded_action"] * 100, height=0.22, color="#0f766e", label="Funded Green Action (%)")
    ax1.barh(y_pos + 0.22, sec_nlp["share_negative_disclaimer"] * 100, height=0.22, color="#64748b", label="Negative Disclaimer (%)")
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(sec_nlp["sector"], fontsize=8)
    ax1.grid(axis="x")
    ax1.legend(fontsize=7.5)
    ax1.set_title("A. Sentence-Level Climate Stance Shares", fontweight="bold", loc="left", fontsize=10)

    het_s = het_df.sort_values("ncskew_beta")
    y2 = np.arange(len(het_s))
    ax2.errorbar(het_s["ncskew_beta"], y2, xerr=1.96 * het_s["ncskew_se"], fmt="o", color="#1d4ed8", ecolor="#94a3b8", capsize=3)
    ax2.axvline(0, color="#9f1d35", ls="--", lw=0.9)
    ax2.set_yticks(y2)
    ax2.set_yticklabels(het_s["subgroup"], fontsize=8)
    ax2.grid(axis="x")
    ax2.set_xlabel("NCSKEW Slope (95% Clustered CI)")
    ax2.set_title("B. Subgroup Heterogeneity (Crash Risk)", fontweight="bold", loc="left", fontsize=10)
    fig.tight_layout()
    save_dual(fig, "figS1_nlp_emissions_validation")

    # --- Figure S2: Coverage & Empirical-Bayes Shrinkage Diagnostics ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.0, 4.5), dpi=300)
    cov_yr = ann.groupby("fiscal_year").agg(
        capex=("capex_to_assets", lambda s: float(s.notna().mean() * 100)),
        crash=("ncskew", lambda s: float(s.notna().mean() * 100)),
    ).reset_index()
    ax1.plot(cov_yr["fiscal_year"], cov_yr["capex"], "o-", color="#0f766e", label="XBRL CapEx Coverage (%)")
    ax1.plot(cov_yr["fiscal_year"], cov_yr["crash"], "s--", color="#1d4ed8", label="Crash-Risk Outcome Coverage (%)")
    ax1.set_ylim(0, 105)
    ax1.grid(True)
    ax1.legend(fontsize=8)
    ax1.set_xlabel("Fiscal Year")
    ax1.set_ylabel("Non-Null Coverage (%)")
    ax1.set_title("A. Annual XBRL & Market Coverage", fontweight="bold", loc="left", fontsize=10)

    seb = pd.DataFrame(r_sum["sector_eb"]).sort_values("raw_mean")
    ys = np.arange(len(seb))
    ax2.scatter(seb["raw_mean"], ys, color="#9f1d35", s=60, label="Raw Sector Mean", zorder=3)
    ax2.scatter(seb["eb_gap_mean"], ys, color="#0f766e", s=60, marker="D", label="EB-Shrunk Mean", zorder=4)
    for idx_r, row_s in seb.reset_index(drop=True).iterrows():
        ax2.plot([row_s["raw_mean"], row_s["eb_gap_mean"]], [idx_r, idx_r], color="#64748b", lw=1.2)
    ax2.set_yticks(ys)
    ax2.set_yticklabels(seb["sector"], fontsize=8)
    ax2.grid(True)
    ax2.legend(fontsize=8)
    ax2.set_xlabel("Mean Talk–Action Gap")
    ax2.set_title("B. Firm-Level Empirical-Bayes Sector Shrinkage", fontweight="bold", loc="left", fontsize=10)
    fig.tight_layout()
    save_dual(fig, "figS2_coverage_shrinkage_diagnostics")

    # Build rich interactive web bundle
    latest_excerpts = (
        ann.sort_values("filing_date")
        .groupby("ticker", as_index=False)
        .last()[[
            "ticker", "filing_date", "form", "fiscal_year", "sec_filing_url",
            "share_unbacked_aspiration", "share_quantified_target", "share_funded_action",
            "share_negative_disclaimer", "boilerplate_persistence", "emissions_source",
            "clean_tech_source", "excerpt",
        ]]
    )
    issuer_history = (
        ann.sort_values(["ticker", "fiscal_year"])
        .groupby("ticker")
        .apply(
            lambda g: g[["fiscal_year", "talk_rhetoric_score", "realized_action_score", "green_capex_verified", "clean_tech_score", "fwd_drawdown_pct", "ncskew"]].fillna(0).to_dict(orient="records"),
            include_groups=False,
        )
        .to_dict()
    )
    audit_sample = pd.read_csv(OUTPUT_DIR / "nlp_human_audit_sample.csv").head(50) if (OUTPUT_DIR / "nlp_human_audit_sample.csv").exists() else pd.DataFrame()

    bundle: dict[str, Any] = {
        "generatedAt": pd.Timestamp.utcnow().isoformat() + "Z",
        "version": "3.0.0",
        "author": {
            "name": "Samuel Asumadu Sarkodie",
            "role": "Corresponding Author",
            "affiliation": "El99Link Research and Technologies LTD, Kumasi, Ghana",
            "email": "asumadusarkodiesamuel@yahoo.com",
            "orcid": "0000-0001-5035-5983",
        },
        "provenance": {"stage01": prov01, "stage01b": prov01b, "stage01c": prov01c},
        "rTciSummary": r_sum,
        "stataMain": st_df.to_dict(orient="records"),
        "didEventStudy": did_df.to_dict(orient="records"),
        "localProjections": lp_df.to_dict(orient="records"),
        "dmlEstimates": dml_df.to_dict(orient="records"),
        "heterogeneityCates": het_df.to_dict(orient="records"),
        "eventCarsSummary": car_agg.round(4).to_dict(orient="records"),
        "multiverse32": mv_s.to_dict(orient="records"),
        "placeboTests": pl_df.to_dict(orient="records"),
        "placeboPermDraws": perm_draws,
        "issuerExcerpts": latest_excerpts.fillna("").to_dict(orient="records"),
        "issuerHistory": issuer_history,
        "auditPassages": audit_sample.fillna("").to_dict(orient="records"),
    }
    (PUBLIC_DATA_DIR / "tci_bundle.json").write_text(json.dumps(bundle, indent=2), encoding="utf-8")
    print("[Model 3 Stage 05] Generated 4 main + 2 SI 300 DPI figures + v3.0 tci_bundle.json")


if __name__ == "__main__":
    main()
