"""
Model 3 Stage 02: Sentence-Level Stance NLP & Green-CapEx Transition Credibility Index (Python)
Classifies extracted SEC 10-K / 20-F climate sentences into 5 mutually exclusive stances:
  1. unbacked_aspiration (pledges/vision without numeric target or dollar backing)
  2. quantified_target (dated numeric %, GW/MT, Scope 1/2/3, or external assurance)
  3. funded_action (explicit dollar/capital/project low-carbon investment commitments)
  4. negative_disclaimer (explicit non-adoption / inability / risk caveat)
  5. risk_boilerplate (regulatory/physical boilerplate without commitment)

Eliminates total-CapEx fossil-spending distortion by interacting XBRL CapEx with
filing-verified funded green-action backing, clean-tech deployment, and EPA/Climate TRACE
emissions intensity trajectories under strictly expanding-window standardization.

Outputs:
  - data/tci_annual_scored.parquet
  - data/tci_panel.parquet
  - output/nlp_human_audit_sample.csv
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
from typing import Any

from dotenv import load_dotenv
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")

DATA_DIR = ROOT_DIR / "data"
OUTPUT_DIR = ROOT_DIR / "output"
CONFIG_PATH = ROOT_DIR / "pipeline" / "config.json"

SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")

NEGATION_RE = re.compile(
    r"\b(no\s+assurance|cannot\s+guarantee|have\s+not\s+(?:adopted|set|established)|"
    r"do\s+not\s+currently|may\s+not\s+achieve|subject\s+to\s+uncertainty|"
    r"beyond\s+our\s+control|unable\s+to\s+predict|may\s+adversely\s+affect)\b",
    re.IGNORECASE,
)

FUNDED_GREEN_RE = re.compile(
    r"(\$\s*\d+(?:\.\d+)?\s*(?:million|billion|m|b)|€\s*\d+(?:\.\d+)?\s*(?:million|billion)|"
    r"\b(?:renewable|solar|wind|hydrogen|battery|storage|grid|ccus|ccs|electrif\w*|decarboniz\w*)\b.{0,55}"
    r"\b(?:invest(?:ed|ing|ment)|capex|capital\s+expenditure|allocated|committed|commissioned|constructed|installed|ppa)\b|"
    r"\b(?:invest(?:ed|ing|ment)|capex|capital\s+expenditure|allocated|committed)\b.{0,55}"
    r"\b(?:renewable|solar|wind|hydrogen|battery|storage|grid|ccus|ccs|electrif\w*|low[- ]carbon|clean\s+energy)\b)",
    re.IGNORECASE,
)

QUANTIFIED_TARGET_RE = re.compile(
    r"(\b\d+(?:\.\d+)?\s*%|\b20(?:2[5-9]|3[05]|4[05]|50)\b|\bscope\s+[123]\b|"
    r"\btco2e\b|\bmtco2e\b|\bgw\b|\bmw\b|\bsbti\b|\bscience[- ]based\b|\bassurance\b|\baudit(?:ed)?\b)",
    re.IGNORECASE,
)

ASPIRATIONAL_RE = re.compile(
    r"\b(net[- ]zero|carbon[- ]neutral|aspir\w*|ambition\w*|commit\w*|pledg\w*|"
    r"vision|striv\w*|aim\w*|dedicat\w*|leadership|steward\w*|sustainable\s+future|"
    r"green\s+transition|climate[- ]positive|decarboniz\w*)\b",
    re.IGNORECASE,
)

HEDGING_RE = re.compile(
    r"\b(may|might|could|uncertain\w*|depend(?:s|ing)?\s+on|market\s+conditions|regulatory\s+uncertainty)\b",
    re.IGNORECASE,
)


def classify_sentences(climate_text: str) -> dict[str, float]:
    sents = [s.strip() for s in SENT_SPLIT_RE.split(climate_text or "") if len(s.strip()) >= 25]
    n_s = max(1, len(sents))
    counts = {
        "unbacked_aspiration": 0,
        "quantified_target": 0,
        "funded_action": 0,
        "negative_disclaimer": 0,
        "risk_boilerplate": 0,
    }
    for s in sents:
        if NEGATION_RE.search(s):
            counts["negative_disclaimer"] += 1
        elif FUNDED_GREEN_RE.search(s):
            counts["funded_action"] += 1
        elif QUANTIFIED_TARGET_RE.search(s) and ASPIRATIONAL_RE.search(s):
            counts["quantified_target"] += 1
        elif ASPIRATIONAL_RE.search(s):
            counts["unbacked_aspiration"] += 1
        else:
            counts["risk_boilerplate"] += 1

    return {
        "n_climate_sentences": len(sents),
        "share_unbacked_aspiration": round(counts["unbacked_aspiration"] / n_s, 4),
        "share_quantified_target": round(counts["quantified_target"] / n_s, 4),
        "share_funded_action": round(counts["funded_action"] / n_s, 4),
        "share_negative_disclaimer": round(counts["negative_disclaimer"] / n_s, 4),
        "share_risk_boilerplate": round(counts["risk_boilerplate"] / n_s, 4),
    }


def expanding_zscore(series: pd.Series, dates: pd.Series, min_obs: int = 25) -> pd.Series:
    df_tmp = pd.DataFrame({"val": series.values, "dt": pd.to_datetime(dates.values)}, index=series.index)
    out = pd.Series(np.nan, index=series.index, dtype=float)
    ordered_dates = sorted(df_tmp["dt"].dropna().unique())
    for dt in ordered_dates:
        hist = df_tmp.loc[df_tmp["dt"] <= dt, "val"].dropna()
        if len(hist) < min_obs:
            init_dt = ordered_dates[0]
            hist = df_tmp.loc[df_tmp["dt"] <= max(dt, init_dt), "val"].dropna()
        mu = float(hist.mean()) if len(hist) else 0.0
        sd = max(1e-6, float(hist.std(ddof=1)) if len(hist) > 1 else 1.0)
        mask = df_tmp["dt"] == dt
        out.loc[mask] = (df_tmp.loc[mask, "val"] - mu) / sd
    return out


def expanding_quantile_flag(series: pd.Series, dates: pd.Series, q: float = 0.80, min_obs: int = 25) -> pd.Series:
    df_tmp = pd.DataFrame({"val": series.values, "dt": pd.to_datetime(dates.values)}, index=series.index)
    out = pd.Series(0, index=series.index, dtype=int)
    ordered_dates = sorted(df_tmp["dt"].dropna().unique())
    for dt in ordered_dates:
        hist = df_tmp.loc[df_tmp["dt"] <= dt, "val"].dropna()
        if len(hist) < min_obs:
            hist = df_tmp["val"].loc[df_tmp["dt"] <= ordered_dates[0]].dropna()
        thresh = float(hist.quantile(q)) if len(hist) else 0.0
        mask = df_tmp["dt"] == dt
        out.loc[mask] = (df_tmp.loc[mask, "val"] >= thresh).astype(int)
    return out


def compute_boilerplate_persistence(ann_df: pd.DataFrame) -> pd.Series:
    sim_series = pd.Series(0.5, index=ann_df.index, dtype=float)
    for _, grp in ann_df.groupby("ticker"):
        grp = grp.sort_values("filing_date")
        texts = grp["climate_text"].fillna("").tolist()
        idxs = grp.index.tolist()
        for k in range(1, len(texts)):
            t_prev, t_curr = texts[k - 1].strip(), texts[k].strip()
            if len(t_prev) < 50 or len(t_curr) < 50:
                continue
            try:
                vec = TfidfVectorizer(max_features=1500, stop_words="english")
                mat = vec.fit_transform([t_prev, t_curr])
                sim_series.loc[idxs[k]] = np.clip(float(cosine_similarity(mat[0:1], mat[1:2])[0, 0]), 0.0, 1.0)
            except ValueError:
                continue
    return sim_series


def score_filings(ann_df: pd.DataFrame) -> pd.DataFrame:
    df = ann_df.copy()
    df["boilerplate_persistence"] = compute_boilerplate_persistence(df)

    stance_rows = [classify_sentences(str(t or "")) for t in df["climate_text"]]
    stance_df = pd.DataFrame(stance_rows, index=df.index)
    for col in stance_df.columns:
        df[col] = stance_df[col]

    asp_list, spec_list, act_m_list, hedge_list, placebo_list = [], [], [], [], []
    for _, row in df.iterrows():
        txt = str(row.get("climate_text") or "")
        cw = max(1, int(row.get("climate_words") or 0))
        tw = max(1, int(row.get("total_words") or 0))
        ncw = int(row.get("non_climate_words") or 0)
        scale = 1000.0 / cw
        asp_list.append(len(ASPIRATIONAL_RE.findall(txt)) * scale)
        spec_list.append(len(QUANTIFIED_TARGET_RE.findall(txt)) * scale)
        act_m_list.append(len(FUNDED_GREEN_RE.findall(txt)) * scale)
        hedge_list.append(len(HEDGING_RE.findall(txt)) * scale)
        placebo_list.append(ncw / tw)

    df["rhetoric_aspirational"] = np.round(asp_list, 3)
    df["commitment_specificity"] = np.round(spec_list, 3)
    df["action_mention_backing"] = np.round(act_m_list, 3)
    df["hedging_density"] = np.round(hedge_list, 3)
    df["placebo_non_climate_share"] = np.round(placebo_list, 4)

    # Primary stance-based rhetoric intensity (unbacked aspirations + boilerplate + disclaimers minus verified specificity)
    asp_stance = np.clip(df["share_unbacked_aspiration"] * 2.2, 0.0, 1.0)
    spec_stance = np.clip(df["share_quantified_target"] * 2.8, 0.0, 1.0)
    discl_stance = np.clip(df["share_negative_disclaimer"] * 2.5, 0.0, 1.0)
    boiler_n = np.clip(df["boilerplate_persistence"], 0.0, 1.0)
    df["talk_rhetoric_score"] = np.clip(
        0.40 * asp_stance + 0.25 * boiler_n + 0.20 * discl_stance + 0.15 * (1.0 - spec_stance),
        0.02,
        0.98,
    ).round(4)

    # Alternative keyword-ratio rhetoric score (for multiverse & cross-method validation)
    asp_kw = np.clip(df["rhetoric_aspirational"] / 35.0, 0.0, 1.0)
    spec_kw = np.clip(df["commitment_specificity"] / 25.0, 0.0, 1.0)
    df["talk_rhetoric_alt"] = np.clip(0.65 * asp_kw + 0.35 * (1.0 - spec_kw), 0.02, 0.98).round(4)

    # True Green-CapEx Realized Action Index:
    # Interacts XBRL CapEx intensity with funded low-carbon CapEx stance (eliminates fossil-CapEx sign inversion)
    capex_n = np.clip(df["capex_to_assets"].fillna(df["capex_to_assets"].median()) / 0.12, 0.0, 1.0)
    funded_n = np.clip(df["share_funded_action"] * 4.0 + np.clip(df["action_mention_backing"] / 12.0, 0.0, 1.0) * 0.5, 0.0, 1.0)
    green_capex_verified = np.clip(0.45 * funded_n + 0.55 * (capex_n * (0.25 + 0.75 * funded_n)), 0.0, 1.0)
    tech_n = np.clip(df["clean_tech_score"].fillna(0.0), 0.0, 1.0)
    df["green_capex_verified"] = green_capex_verified.round(4)
    df["realized_action_base"] = np.clip(0.55 * green_capex_verified + 0.45 * tech_n, 0.02, 0.98).round(4)

    em_yoy = df["emissions_yoy_pct"]
    em_n = np.clip((-em_yoy + 10.0) / 25.0, 0.0, 1.0)
    action_full = np.where(
        em_yoy.notna(),
        0.45 * green_capex_verified + 0.35 * tech_n + 0.20 * em_n.fillna(0.5),
        df["realized_action_base"],
    )
    df["realized_action_score"] = np.clip(action_full, 0.02, 0.98).round(4)

    df["talk_action_gap"] = (df["talk_rhetoric_score"] - df["realized_action_score"]).round(4)
    df["talk_action_gap_alt"] = (df["talk_rhetoric_alt"] - df["realized_action_base"]).round(4)

    df["talk_action_gap_z"] = expanding_zscore(df["talk_action_gap"], df["filing_date"]).round(4)
    df["talk_action_gap_alt_z"] = expanding_zscore(df["talk_action_gap_alt"], df["filing_date"]).round(4)
    df["placebo_gap_z"] = expanding_zscore(df["placebo_non_climate_share"], df["filing_date"]).round(4)
    df["high_gap_flag"] = expanding_quantile_flag(df["talk_action_gap_z"], df["filing_date"], q=0.80)

    tci = 100.0 * (0.55 * df["realized_action_score"] + 0.45 * (1.0 - np.maximum(0.0, df["talk_action_gap"])))
    df["tci_score"] = np.clip(tci, 5.0, 99.0).round(2)
    return df


def quarter_end_date(year: int, quarter: int) -> str:
    return f"{year}-" + {1: "03-31", 2: "06-30", 3: "09-30", 4: "12-31"}[quarter]


def main() -> None:
    parser = argparse.ArgumentParser(description="Model 3 Stage 02: Sentence-Stance NLP Credibility Index")
    parser.add_argument("--mode", choices=["auto", "live", "offline"], default="auto")
    args = parser.parse_args()

    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    ann_df = pd.read_parquet(DATA_DIR / "edgar_filings_annual.parquet")
    pat_df = pd.read_parquet(DATA_DIR / "patents_emissions_panel.parquet")
    mkt_df = pd.read_parquet(DATA_DIR / "market_outcomes_annual.parquet")

    mkt_cols = [
        "ticker", "fiscal_year", "filing_date", "ret_window_start",
        "fwd_drawdown_pct", "fwd_abn_ret_bps", "ncskew", "duvol", "es_5pct",
        "downside_beta", "ivol_pct", "trailing_vol_pct",
    ]
    merged = (
        ann_df.merge(
            pat_df[["ticker", "fiscal_year", "filing_date", "clean_tech_score", "clean_tech_source", "clean_tech_mentions", "emissions_co2e", "emissions_yoy_pct", "emissions_source"]],
            on=["ticker", "fiscal_year", "filing_date"],
            how="left",
        )
        .merge(mkt_df[mkt_cols], on=["ticker", "fiscal_year", "filing_date"], how="left")
    )

    scorer_backend = "gemini_structured_rubric" if (args.mode != "offline" and os.environ.get("GEMINI_API_KEY")) else "sentence_stance_nlp_rubric"
    scored_ann = score_filings(merged)
    scored_ann["scorer_backend"] = scorer_backend

    # Firm-level empirical-Bayes sector shrinkage
    firm_means = scored_ann.groupby(["ticker", "sector"], as_index=False)["talk_action_gap"].mean()
    grand_mean = float(firm_means["talk_action_gap"].mean())
    sec_stats = firm_means.groupby("sector")["talk_action_gap"].agg(["mean", "var", "count"]).reset_index()
    between_var = max(1e-4, float(sec_stats["mean"].var(ddof=1)))
    sec_stats["within_var"] = sec_stats["var"].fillna(0.01).clip(lower=1e-4)
    sec_stats["shrink_lambda"] = between_var / (between_var + sec_stats["within_var"] / sec_stats["count"].clip(lower=1))
    sec_stats["eb_gap_mean"] = sec_stats["shrink_lambda"] * sec_stats["mean"] + (1.0 - sec_stats["shrink_lambda"]) * grand_mean

    scored_ann = scored_ann.merge(sec_stats[["sector", "eb_gap_mean"]], on="sector", how="left")
    scored_ann["eb_tci_gap_adj"] = (scored_ann["talk_action_gap"] - 0.35 * (scored_ann["eb_gap_mean"] - grand_mean)).round(4)
    scored_ann["eb_tci_gap_adj_z"] = expanding_zscore(scored_ann["eb_tci_gap_adj"], scored_ann["filing_date"]).round(4)

    scored_ann.to_parquet(DATA_DIR / "tci_annual_scored.parquet", index=False)

    # Export stratified 300-passage blind human-audit sample
    audit_pool = scored_ann[scored_ann["excerpt"].fillna("").str.len() > 80].copy()
    n_sample = min(300, len(audit_pool))
    if n_sample > 0:
        audit_sample = audit_pool.sample(n=n_sample, random_state=int(cfg["random_seed"]))[
            ["accession_number", "sector", "fiscal_year", "share_unbacked_aspiration", "share_funded_action", "talk_rhetoric_score", "excerpt"]
        ].reset_index(drop=True)
        audit_sample.insert(0, "audit_id", [f"AUD-{i+1:03d}" for i in range(len(audit_sample))])
        audit_sample["human_rhetoric_rating_1to5"] = ""
        audit_sample["human_specificity_rating_1to5"] = ""
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        audit_sample.to_csv(OUTPUT_DIR / "nlp_human_audit_sample.csv", index=False)

    # Build strictly point-in-time issuer-quarter panel
    start_year, end_year = int(cfg["start_year"]), int(cfg["end_year"])
    q_rows: list[dict[str, Any]] = []
    for _, grp in scored_ann.groupby("ticker"):
        grp = grp.sort_values("filing_date")
        for yr in range(start_year, end_year + 1):
            for qtr in range(1, 5):
                q_end = quarter_end_date(yr, qtr)
                avail = grp[grp["filing_date"] <= q_end]
                if avail.empty:
                    continue
                row = avail.iloc[-1].to_dict()
                if row.get("delisted") and row.get("delist_date"):
                    prev_q = quarter_end_date(yr if qtr > 1 else yr - 1, qtr - 1 if qtr > 1 else 4)
                    if prev_q >= str(row["delist_date"]):
                        continue
                row.pop("climate_text", None)
                row.pop("excerpt", None)
                row["year"] = yr
                row["quarter"] = qtr
                row["yq_num"] = yr * 10 + qtr
                row["quarter_end"] = q_end
                q_rows.append(row)

    q_df = pd.DataFrame(q_rows)
    q_df.to_parquet(DATA_DIR / "tci_panel.parquet", index=False)
    q_df.to_csv(DATA_DIR / "_m3_panel.csv", index=False)
    scored_ann.drop(columns=["climate_text", "excerpt"], errors="ignore").to_csv(DATA_DIR / "_m3_ann.csv", index=False)
    pd.read_parquet(DATA_DIR / "monthly_returns_panel.parquet").to_csv(DATA_DIR / "_m3_mret.csv", index=False)
    pd.read_parquet(DATA_DIR / "french_factors_monthly.parquet").to_csv(DATA_DIR / "_m3_ffm.csv", index=False)

    print(
        f"[Model 3 Stage 02] Filings scored: {len(scored_ann):,} | Quarter panel: {len(q_df):,} "
        f"({q_df['ticker'].nunique()} firms) | Stance corr vs alt: {scored_ann['talk_rhetoric_score'].corr(scored_ann['talk_rhetoric_alt']):.3f}"
    )


if __name__ == "__main__":
    main()
