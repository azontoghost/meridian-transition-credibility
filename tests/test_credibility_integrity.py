from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess

import pandas as pd
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]

PROHIBITED_BRANDING = re.compile(
    r"(White-Background\s+Luxury\s+Editorial|Luxury\s+Editorial\s+Design\s+System)",
    re.IGNORECASE,
)


def test_data_provenance_and_live_coverage() -> None:
    prov = json.loads((ROOT / "output" / "stage01_provenance.json").read_text(encoding="utf-8"))
    prov_c = json.loads((ROOT / "output" / "stage01c_provenance.json").read_text(encoding="utf-8"))
    assert prov["n_issuers_with_filings"] >= 100
    assert prov["n_annual_filings"] >= 600
    assert prov["capex_coverage_share"] >= 0.70
    assert prov_c["n_issuers_with_prices"] >= 100

    ann = pd.read_parquet(ROOT / "data" / "edgar_filings_annual.parquet")
    assert (ann["n_filings_total"] > 0).all()
    assert ann["csrd_wave"].isin(["EU_Wave1", "UK_TCFD", "US_Domestic", "NonEU_Wave4"]).all()
    x_rows = ann[ann["ticker"] == "X"]
    assert not x_rows.empty and bool(x_rows["delisted"].all())
    assert str(x_rows["delist_date"].iloc[0]) == "2025-06-18"


def test_point_in_time_zero_leakage() -> None:
    ann = pd.read_parquet(ROOT / "data" / "tci_annual_scored.parquet")
    valid = ann.dropna(subset=["filing_date", "ret_window_start"])
    assert len(valid) >= 400
    f_dt = pd.to_datetime(valid["filing_date"])
    r_dt = pd.to_datetime(valid["ret_window_start"])
    assert (r_dt >= f_dt + pd.Timedelta(days=2)).all()

    panel = pd.read_parquet(ROOT / "data" / "tci_firm_panel.parquet")
    assert (pd.to_datetime(panel["filing_date"]) <= pd.to_datetime(panel["quarter_end"])).all()


def test_accounting_innovation_and_crash_risk_reconciliation() -> None:
    ann = pd.read_parquet(ROOT / "data" / "tci_annual_scored.parquet")
    cap = ann["capex_to_assets"].dropna()
    assert ((cap >= 0.0) & (cap <= 1.0)).all()
    assert ann["green_capex_verified"].between(0.0, 1.0).all()
    assert ann["clean_tech_score"].between(0.0, 1.0).all()
    assert ann["tci_score"].between(5.0, 99.0).all()
    for col in ("ncskew", "duvol", "es_5pct", "downside_beta"):
        assert col in ann.columns and ann[col].notna().sum() >= 500


def test_cross_language_parity_and_latex_integrity() -> None:
    r_sum = json.loads((ROOT / "output" / "r_tci_summary.json").read_text(encoding="utf-8"))
    st = pd.read_csv(ROOT / "output" / "tables" / "stata_tci_main.csv")
    assert len(st) == 7
    assert not st["beta"].isna().any()

    stata_fe_beta = float(st.loc[st["spec"] == "col2_issuer_yq_twoway", "beta"].iloc[0])
    r_fe_beta = float(r_sum["fixest_fe_parity"]["beta"])
    assert abs(stata_fe_beta - r_fe_beta) < 0.05

    tex = (ROOT / "output" / "tables" / "tab_tci_main.tex").read_text(encoding="utf-8")
    assert r"\(Z\)" in tex
    assert "($)" not in tex


def test_portfolio_did_dml_multiverse_invariants() -> None:
    r_sum = json.loads((ROOT / "output" / "r_tci_summary.json").read_text(encoding="utf-8"))
    assert len(r_sum["quintile_alphas"]) == 5
    if r_sum["mean_monthly_turnover"] > 0:
        assert r_sum["ew_gross"]["mean_ann_pct"] >= r_sum["ew_net25"]["mean_ann_pct"]

    mv64 = pd.read_csv(ROOT / "output" / "tables" / "multiverse_64specs.csv")
    assert len(mv64) == 64
    assert not mv64[["beta", "se", "ci_low", "ci_high"]].isna().any().any()

    dml = pd.read_csv(ROOT / "output" / "tables" / "dml_estimates.csv")
    assert len(dml) == 4
    pl = pd.read_csv(ROOT / "output" / "tables" / "placebo_tests.csv")
    assert len(pl) == 6
    lp = pd.read_csv(ROOT / "output" / "tables" / "stata_local_projections.csv")
    assert len(lp) == 10


def test_artifacts_web_bundle_and_code_only_git_policy() -> None:
    stems = [
        "fig01_talk_action_frontier",
        "fig02_event_study_did",
        "fig03_portfolio_factor_alphas",
        "fig04_multiverse_spec_curve",
        "figS1_nlp_emissions_validation",
        "figS2_coverage_shrinkage_diagnostics",
    ]
    for s in stems:
        png = ROOT / "output" / "figures" / f"{s}.png"
        pdf = ROOT / "output" / "figures" / f"{s}.pdf"
        assert png.exists() and pdf.exists()
        with Image.open(png) as im:
            dpi = im.info.get("dpi", (0, 0))
            assert round(dpi[0]) >= 300

    bundle_txt = (ROOT / "public" / "data" / "tci_bundle.json").read_text(encoding="utf-8")
    assert not PROHIBITED_BRANDING.search(bundle_txt)
    bundle = json.loads(bundle_txt)
    for k in ("rTciSummary", "stataMain", "didEventStudy", "localProjections", "dmlEstimates", "heterogeneityCates", "multiverse32", "placeboTests", "issuerExcerpts"):
        assert k in bundle and len(bundle[k]) > 0

    ls_out = subprocess.check_output(
        ["git", "-C", str(ROOT), "ls-tree", "-r", "--name-only", "HEAD"],
        text=True,
    ).splitlines()
    for p in ls_out:
        assert not p.startswith(("paper/", "docs/", "submission/", "output/", "data/", "public/data/"))
        assert not p.endswith((".pdf", ".tex", ".bib", ".parquet", ".dta", ".jsonl"))
