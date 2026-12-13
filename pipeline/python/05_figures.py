"""
Model 3 Stage 05: Generate 300 DPI White-Background Publication Figures & Web JSON Bundle
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "data"
OUTPUT_DIR = ROOT_DIR / "output"
FIG_DIR = OUTPUT_DIR / "figures"
TAB_DIR = OUTPUT_DIR / "tables"
PUBLIC_DATA_DIR = ROOT_DIR / "public" / "data"


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    PUBLIC_DATA_DIR.mkdir(parents=True, exist_ok=True)

    panel = pd.read_parquet(DATA_DIR / "tci_firm_panel.parquet")
    r_sum = json.loads((OUTPUT_DIR / "r_tci_summary.json").read_text(encoding="utf-8"))
    st_df = pd.read_csv(TAB_DIR / "stata_tci_main.csv")

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "axes.facecolor": "#ffffff",
        "figure.facecolor": "#ffffff",
        "axes.edgecolor": "#475569",
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    # Fig 1: Corporate Talk vs Realized Green CapEx Scatter (Talk-Action Gap Frontier)
    iss_df = pd.DataFrame(r_sum["issuer_ranking"])
    fig, ax = plt.subplots(figsize=(7.6, 5.4), dpi=300)
    sc = ax.scatter(
        iss_df["green_capex_share"] * 100,
        iss_df["tci_score"],
        c=iss_df["fwd_drawdown_pct"],
        cmap="RdYlBu_r",
        s=70,
        edgecolors="#1e293b",
        linewidths=0.6,
    )
    cbar = fig.colorbar(sc, ax=ax, pad=0.02)
    cbar.set_label("Mean Forward Equity Drawdown (%)")
    for _, row in iss_df.head(5).iterrows():
        ax.annotate(row["ticker"], (row["green_capex_share"] * 100 + 1.0, row["tci_score"] - 0.5), fontsize=8)
    ax.grid(True, color="#e2e8f0", linewidth=0.6)
    ax.set_xlabel("Realized Green Capital Expenditure Share (%)")
    ax.set_ylabel("Transition Credibility Index (TCI, 0–100)")
    ax.set_title("Decarbonization Rhetoric vs. Capital Commitment", fontweight="bold", loc="left")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig01_talk_action_gap.png", dpi=300)
    fig.savefig(FIG_DIR / "fig01_talk_action_gap.pdf", dpi=300)
    plt.close(fig)

    # Fig 2: Drawdown Event Profile by Talk-Action Gap Quintile
    panel["gap_quintile"] = pd.qcut(panel["talk_action_gap_z"], 5, labels=["Q1 Credible", "Q2", "Q3", "Q4", "Q5 High Gap"])
    q_stats = panel.groupby("gap_quintile", observed=True)["fwd_drawdown_pct"].agg(["mean", "sem"]).reset_index()
    fig, ax = plt.subplots(figsize=(7.6, 4.8), dpi=300)
    bars = ax.bar(
        q_stats["gap_quintile"].astype(str),
        q_stats["mean"],
        yerr=1.96 * q_stats["sem"],
        capsize=4,
        color=["#0f766e", "#1d4e89", "#64748b", "#b45309", "#9f1d35"],
        edgecolor="#ffffff",
    )
    ax.grid(axis="y", color="#e2e8f0", linewidth=0.7)
    ax.set_axisbelow(True)
    ax.set_ylabel("Forward 4-Quarter Maximum Drawdown (%)")
    ax.set_title("Corporate Greenwashing Gap Quintiles & Drawdown Risk", fontweight="bold", loc="left")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig02_drawdown_event_study.png", dpi=300)
    fig.savefig(FIG_DIR / "fig02_drawdown_event_study.pdf", dpi=300)
    plt.close(fig)

    bundle = {
        "generatedAt": pd.Timestamp.utcnow().isoformat() + "Z",
        "rTciSummary": r_sum,
        "stataMain": st_df.to_dict(orient="records"),
    }
    (PUBLIC_DATA_DIR / "tci_bundle.json").write_text(json.dumps(bundle, indent=2), encoding="utf-8")
    print("[Model 3 Stage 05] Generated 300 DPI figures + tci_bundle.json")


if __name__ == "__main__":
    main()
