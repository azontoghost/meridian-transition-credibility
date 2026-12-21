"""
Model 3 Stage 04b: 32-Specification Multiverse & 4-Test Placebo Suite (Python)
Runs a full 2^5 = 32 factorial specification grid across rhetoric measures,
action proxies, EB shrinkage, weighting, and FE/control sets, plus 4 falsification tests.

Outputs:
  - output/tables/multiverse_32specs.csv
  - output/tables/placebo_tests.csv
"""

from __future__ import annotations

import itertools
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import statsmodels.api as sm


ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "data"
TAB_DIR = ROOT_DIR / "output" / "tables"
CONFIG_PATH = ROOT_DIR / "pipeline" / "config.json"


def build_spec_regressor(df: pd.DataFrame, rhetoric: str, action: str, eb_adj: str) -> pd.Series:
    talk = df["talk_rhetoric_score"] if rhetoric == "primary_nlp" else df["talk_rhetoric_alt"]
    act = df["realized_action_score"] if action == "capex_tech_emiss" else df["realized_action_base"]
    raw_gap = talk - act
    if eb_adj == "eb_shrunk":
        grand = float(raw_gap.mean())
        sec_m = raw_gap.groupby(df["sector"]).transform("mean")
        raw_gap = raw_gap - 0.35 * (sec_m - grand)
    sd = max(1e-6, float(raw_gap.std(ddof=1)))
    return (raw_gap - float(raw_gap.mean())) / sd


def fit_clustered_fe(
    df: pd.DataFrame,
    y_col: str,
    x_series: pd.Series,
    fe_mode: str,
    weighted: bool,
) -> tuple[float, float, float, int, float]:
    work = df[[y_col, "issuer_idx", "yq_num", "sector", "clean_tech_score", "log_assets", "leverage", "trailing_vol_pct"]].copy()
    work["x_gap"] = x_series.values
    if fe_mode == "secyq_ctrl":
        work = work.dropna(subset=[y_col, "x_gap", "clean_tech_score", "log_assets", "trailing_vol_pct"])
    else:
        work = work.dropna(subset=[y_col, "x_gap", "clean_tech_score"])
    if len(work) < 40:
        return np.nan, np.nan, np.nan, len(work), np.nan

    fe_cols = [pd.get_dummies(work["issuer_idx"], prefix="iss", drop_first=True, dtype=float)]
    if fe_mode == "secyq_ctrl":
        sec_yq = work["sector"].astype(str) + "_" + work["yq_num"].astype(str)
        fe_cols.append(pd.get_dummies(sec_yq, prefix="syq", drop_first=True, dtype=float))
        ctrl_cols = ["x_gap", "clean_tech_score", "log_assets", "trailing_vol_pct"]
        if work["leverage"].notna().sum() > len(work) * 0.7:
            work["leverage"] = work["leverage"].fillna(work["leverage"].median())
            ctrl_cols.append("leverage")
    else:
        fe_cols.append(pd.get_dummies(work["yq_num"], prefix="yq", drop_first=True, dtype=float))
        ctrl_cols = ["x_gap", "clean_tech_score"]

    X = pd.concat([work[ctrl_cols]] + fe_cols, axis=1)
    X = sm.add_constant(X, has_constant="add")
    y = work[y_col].astype(float)

    if weighted:
        w = np.clip(np.exp(np.clip(work["log_assets"].fillna(work["log_assets"].median()) - 20.0, -3.0, 4.0)), 0.1, 20.0)
        mod = sm.WLS(y, X, weights=w)
    else:
        mod = sm.OLS(y, X)

    res = mod.fit(cov_type="cluster", cov_kwds={"groups": work["issuer_idx"]})
    beta = float(res.params["x_gap"])
    se = float(res.bse["x_gap"])
    pval = float(res.pvalues["x_gap"])
    return beta, se, pval, int(res.nobs), float(res.rsquared)


def main() -> None:
    TAB_DIR.mkdir(parents=True, exist_ok=True)
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    rng = np.random.default_rng(int(cfg["random_seed"]))
    csv_panel = DATA_DIR / "tci_firm_panel.csv"
    pq_panel = DATA_DIR / "tci_firm_panel.parquet"
    if csv_panel.exists():
        df = pd.read_csv(csv_panel)
        df.to_parquet(pq_panel, index=False)
    else:
        df = pd.read_parquet(pq_panel)
    for tmp in (DATA_DIR / "_m3_panel.csv", DATA_DIR / "_m3_ann.csv", DATA_DIR / "_m3_mret.csv", DATA_DIR / "_m3_ffm.csv", DATA_DIR / "_m3_s4.csv"):
        tmp.unlink(missing_ok=True)

    grid = list(itertools.product(
        ["primary_nlp", "alt_ratio"],
        ["capex_tech_emiss", "capex_tech_only"],
        ["raw_gap", "eb_shrunk"],
        ["equal_wt", "size_wt"],
        ["issuer_yq_fe", "secyq_ctrl"],
    ))

    mv_rows: list[dict[str, Any]] = []
    for idx, (rhet, act, eb, wt, fe_m) in enumerate(grid, start=1):
        x_s = build_spec_regressor(df, rhet, act, eb)
        beta, se, pval, n_obs, r2 = fit_clustered_fe(
            df, "fwd_drawdown_pct", x_s, fe_m, weighted=(wt == "size_wt")
        )
        mv_rows.append({
            "spec_id": idx,
            "rhetoric": rhet,
            "action_proxy": act,
            "shrinkage": eb,
            "weighting": wt,
            "fe_controls": fe_m,
            "beta": round(beta, 4),
            "se": round(se, 4),
            "p_value": round(pval, 6),
            "ci_low": round(beta - 1.96 * se, 4),
            "ci_high": round(beta + 1.96 * se, 4),
            "n_obs": n_obs,
            "r2": round(r2, 4),
        })

    mv_df = pd.DataFrame(mv_rows).sort_values("beta").reset_index(drop=True)
    mv_df["rank"] = np.arange(1, len(mv_df) + 1)
    mv_df.to_csv(TAB_DIR / "multiverse_32specs.csv", index=False)

    # 4 Placebo & Falsification Tests
    placebo_rows: list[dict[str, Any]] = []

    # 1. Permutation placebo across issuers (250 draws for speed + exact empirical null)
    base_beta, base_se, base_p, base_n, _ = fit_clustered_fe(
        df, "fwd_drawdown_pct", df["talk_action_gap_z"], "issuer_yq_fe", False
    )
    firm_ids = df["issuer_idx"].unique()
    perm_betas: list[float] = []
    gap_by_firm = {f: df.loc[df["issuer_idx"] == f, "talk_action_gap_z"].values for f in firm_ids}
    # Fast demeaning residualization for 250-draw permutation
    work_p = df[["fwd_drawdown_pct", "issuer_idx", "yq_num", "talk_action_gap_z"]].dropna().copy()
    y_dm = work_p["fwd_drawdown_pct"] - work_p.groupby("issuer_idx")["fwd_drawdown_pct"].transform("mean") - work_p.groupby("yq_num")["fwd_drawdown_pct"].transform("mean") + work_p["fwd_drawdown_pct"].mean()
    for _ in range(250):
        shuffled = rng.permutation(firm_ids)
        map_f = dict(zip(firm_ids, shuffled))
        x_perm = work_p["issuer_idx"].map(lambda f: float(gap_by_firm[map_f[f]][0]))
        x_dm = x_perm - x_perm.groupby(work_p["issuer_idx"]).transform("mean") - x_perm.groupby(work_p["yq_num"]).transform("mean") + x_perm.mean()
        denom = float((x_dm ** 2).sum())
        if denom > 1e-8:
            perm_betas.append(float((x_dm * y_dm).sum() / denom))

    perm_arr = np.array(perm_betas)
    placebo_rows.append({
        "test_id": "perm_placebo_250",
        "description": "Firm-level permutation of Talk-Action Gap (250 draws)",
        "estimate": round(float(perm_arr.mean()), 4),
        "se_or_sd": round(float(perm_arr.std()), 4),
        "p_value": round(float(np.mean(np.abs(perm_arr) >= abs(base_beta))), 4),
        "n_obs": base_n,
    })

    # 2. Lead (+4Q) falsification
    df_sorted = df.sort_values(["issuer_idx", "yq_num"]).copy()
    df_sorted["lead4_gap_z"] = df_sorted.groupby("issuer_idx")["talk_action_gap_z"].shift(-4)
    b_lead, se_lead, p_lead, n_lead, _ = fit_clustered_fe(
        df_sorted, "fwd_drawdown_pct", df_sorted["lead4_gap_z"], "issuer_yq_fe", False
    )
    placebo_rows.append({
        "test_id": "lead_4q_falsification",
        "description": "Future (+4Q) Talk-Action Gap predicting current drawdown",
        "estimate": round(b_lead, 4),
        "se_or_sd": round(se_lead, 4),
        "p_value": round(p_lead, 4),
        "n_obs": n_lead,
    })

    # 3. Non-climate Item 1A boilerplate placebo
    b_nc, se_nc, p_nc, n_nc, _ = fit_clustered_fe(
        df, "fwd_drawdown_pct", df["placebo_gap_z"], "issuer_yq_fe", False
    )
    placebo_rows.append({
        "test_id": "non_climate_text_placebo",
        "description": "Non-climate cybersecurity/litigation Item 1A share",
        "estimate": round(b_nc, 4),
        "se_or_sd": round(se_nc, 4),
        "p_value": round(p_nc, 4),
        "n_obs": n_nc,
    })

    # 4. DiD pre-trend F-test from Stata output
    did_path = TAB_DIR / "stata_did_event_study.csv"
    if did_path.exists():
        did_df = pd.read_csv(did_path)
        placebo_rows.append({
            "test_id": "did_pre_trend_f_test",
            "description": "Staggered DiD pre-trend joint F-test (k = -4..-2)",
            "estimate": round(float(did_df["pre_trend_f"].iloc[0]), 4),
            "se_or_sd": 0.0,
            "p_value": round(float(did_df["pre_trend_p"].iloc[0]), 4),
            "n_obs": base_n,
        })

    pl_df = pd.DataFrame(placebo_rows)
    pl_df.to_csv(TAB_DIR / "placebo_tests.csv", index=False)
    # Save permutation draws for Fig 4 inset & web explorer
    (TAB_DIR / "placebo_perm_draws.json").write_text(json.dumps([round(float(x), 4) for x in perm_arr]), encoding="utf-8")

    print(
        f"[Model 3 Stage 04b] 32-Spec Multiverse median beta={mv_df['beta'].median():.3f} "
        f"[{mv_df['beta'].min():.3f}, {mv_df['beta'].max():.3f}] | Placebos: {len(pl_df)}"
    )


if __name__ == "__main__":
    main()
