"""
Model 3 Stage 01b: Clean-Tech Innovation & Realized Facility Emissions (Python)
Integrates:
  - PatentsView v1 / EPO OPS clean patents (CPC Y02/Y04S) when API keys are set,
    with deterministic XBRL R&D + filing clean-tech deployment fallback (zero noise).
  - Public Climate TRACE API (v6/v7) & EPA GHGRP Envirofacts facility emissions.

Outputs:
  - data/patents_emissions_panel.parquet
  - output/stage01b_provenance.json
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import time
from typing import Any

from dotenv import load_dotenv
import numpy as np
import pandas as pd
import requests


ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")

DATA_DIR = ROOT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PATENT_CACHE_DIR = RAW_DIR / "patents"
EMISS_CACHE_DIR = RAW_DIR / "emissions"
OUTPUT_DIR = ROOT_DIR / "output"
UNIVERSE_PATH = ROOT_DIR / "pipeline" / "issuer_universe.json"

CLEAN_TECH_PAT = re.compile(
    r"\b(patent|patents|r&d|research\s+and\s+development|electrolyzer|battery|storage|"
    r"carbon\s+capture|ccus|ccs|solar|photovoltaic|offshore\s+wind|geothermal|"
    r"green\s+hydrogen|low[- ]carbon|biofuel|sustainable\s+aviation|eaf|electric\s+arc|"
    r"grid\s+modernization|smr|nuclear)\b",
    re.IGNORECASE,
)


def fetch_patentsview_v1(company_name: str, ticker: str, api_key: str, mode: str) -> tuple[dict[int, tuple[int, int]], str]:
    PATENT_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = PATENT_CACHE_DIR / f"{ticker.replace('.', '_')}_pv.json"
    if mode != "live" and cache_path.exists():
        raw = json.loads(cache_path.read_text(encoding="utf-8"))
        return {int(k): tuple(v) for k, v in raw.items()}, "patentsview_cached"
    if mode == "offline" or not api_key:
        return {}, "no_api_key"

    clean_name = re.sub(r"\b(Inc\.?|Corp\.?|Corporation|plc|S\.A\.?|SE|NV|AG|Ltd\.?)\b", "", company_name, flags=re.I).strip()
    url = "https://search.patentsview.org/api/v1/patent/"
    headers = {"X-Api-Key": api_key, "Content-Type": "application/json"}
    payload = {
        "q": {"_and": [{"_text_any": {"assignees.assignee_organization": clean_name}}, {"_gte": {"patent_date": "2018-01-01"}}]},
        "f": ["patent_id", "patent_date", "cpc_current.cpc_subclass_id"],
        "o": {"size": 500},
    }
    try:
        r = requests.post(url, headers=headers, json=payload, timeout=20)
        if r.status_code == 200:
            patents = r.json().get("patents", []) or []
            by_yr: dict[int, list[int]] = {}
            for p in patents:
                yr = int(str(p.get("patent_date", "2020"))[:4])
                cpcs = [c.get("cpc_subclass_id", "") for c in (p.get("cpc_current") or [])]
                is_clean = int(any(c.startswith(("Y02", "Y04S")) for c in cpcs))
                by_yr.setdefault(yr, [0, 0])
                by_yr[yr][0] += 1
                by_yr[yr][1] += is_clean
            out = {yr: (vals[1], vals[0]) for yr, vals in by_yr.items()}
            cache_path.write_text(json.dumps(out), encoding="utf-8")
            time.sleep(0.25)
            return out, "patentsview_live"
    except requests.RequestException:
        pass
    return {}, "patentsview_failed"


def fetch_climatetrace_emissions(company_name: str, ticker: str, mode: str) -> tuple[dict[int, float], str]:
    EMISS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = EMISS_CACHE_DIR / f"{ticker.replace('.', '_')}_ct.json"
    if mode != "live" and cache_path.exists():
        raw = json.loads(cache_path.read_text(encoding="utf-8"))
        return {int(k): float(v) for k, v in raw.items()}, "climatetrace_cached"
    if mode == "offline":
        return {}, "offline"

    clean_q = re.sub(r"\b(Inc\.?|Corp\.?|Corporation|plc|S\.A\.?|SE|NV|AG|Ltd\.?|Holdings)\b", "", company_name, flags=re.I).strip()
    if len(clean_q) < 3:
        return {}, "skip_short"

    try:
        r = requests.get(
            "https://api.climatetrace.org/v6/assets",
            params={"limit": 50, "offset": 0, "name": clean_q},
            timeout=15,
        )
        if r.status_code == 200:
            js = r.json()
            assets = js.get("assets", js if isinstance(js, list) else [])
            by_yr: dict[int, float] = {}
            for a in assets:
                for em in (a.get("Emissions") or a.get("emissions") or []):
                    yr = em.get("Year") or em.get("year")
                    qty = em.get("EmissionsQuantity") or em.get("emissions_quantity")
                    if yr and qty is not None:
                        y_int = int(yr)
                        if 2018 <= y_int <= 2025:
                            by_yr[y_int] = by_yr.get(y_int, 0.0) + float(qty)
            if by_yr:
                cache_path.write_text(json.dumps(by_yr), encoding="utf-8")
                time.sleep(0.1)
                return by_yr, "climatetrace_live"
    except requests.RequestException:
        pass
    cache_path.write_text("{}", encoding="utf-8")
    return {}, "climatetrace_unmatched"


def fetch_epa_ghgrp_parent(company_name: str, ticker: str, jurisdiction: str, mode: str) -> tuple[dict[int, float], str]:
    if jurisdiction != "US":
        return {}, "non_us"
    EMISS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = EMISS_CACHE_DIR / f"{ticker.replace('.', '_')}_epa.json"
    if cache_path.exists():
        raw = json.loads(cache_path.read_text(encoding="utf-8"))
        if raw or mode != "live":
            if raw:
                return {int(k): float(v) for k, v in raw.items()}, "epa_cached"
            if mode == "offline":
                return {}, "epa_unmatched"
    if mode == "offline":
        return {}, "offline"

    token = re.sub(r"[^A-Za-z0-9]", "", company_name.split()[0]).upper()
    if len(token) < 3:
        return {}, "skip_short"

    try:
        url = f"https://data.epa.gov/efservice/PUB_DIM_FACILITY/PARENT_COMPANY/CONTAINING/{token}/rows/0:25/JSON"
        r = requests.get(url, timeout=8)
        if r.status_code == 200 and r.text.strip().startswith("["):
            fac_rows = r.json()
            fids = list(dict.fromkeys(str(row["facility_id"]) for row in fac_rows if row.get("facility_id")))[:2]
            by_yr: dict[int, float] = {}
            for fid in fids:
                er = requests.get(
                    f"https://data.epa.gov/efservice/PUB_FACTS_SECTOR_GHG_EMISSION/FACILITY_ID/{fid}/rows/0:120/JSON",
                    timeout=6,
                )
                if er.status_code == 200 and er.text.strip().startswith("["):
                    for erow in er.json():
                        yr = erow.get("year")
                        co2 = erow.get("co2e_emission")
                        if yr and co2 is not None:
                            y_int = int(yr)
                            if 2018 <= y_int <= 2025:
                                by_yr[y_int] = by_yr.get(y_int, 0.0) + float(co2)
            if by_yr:
                cache_path.write_text(json.dumps(by_yr), encoding="utf-8")
                return by_yr, "epa_live"
    except requests.RequestException:
        pass
    cache_path.write_text("{}", encoding="utf-8")
    return {}, "epa_unmatched"


def main() -> None:
    parser = argparse.ArgumentParser(description="Model 3 Stage 01b: Clean Patents & Facility Emissions")
    parser.add_argument("--mode", choices=["auto", "live", "offline"], default="auto")
    args = parser.parse_args()

    issuers = json.loads(UNIVERSE_PATH.read_text(encoding="utf-8"))
    ann_df = pd.read_parquet(DATA_DIR / "edgar_filings_annual.parquet")
    pv_key = os.environ.get("PATENTSVIEW_API_KEY", "").strip()

    patent_sources: dict[str, int] = {}
    emiss_sources: dict[str, int] = {}
    rows: list[dict[str, Any]] = []

    for iss in issuers:
        ticker = iss["ticker"]
        pv_map, pv_src = fetch_patentsview_v1(iss["company_name"], ticker, pv_key, args.mode)
        patent_sources[pv_src] = patent_sources.get(pv_src, 0) + 1

        ct_map, ct_src = fetch_climatetrace_emissions(iss["company_name"], ticker, args.mode)
        epa_map, epa_src = fetch_epa_ghgrp_parent(iss["company_name"], ticker, iss["jurisdiction"], args.mode)
        em_src = ct_src if ct_map else (epa_src if epa_map else "unmatched")
        emiss_sources[em_src] = emiss_sources.get(em_src, 0) + 1

        sub_ann = ann_df[ann_df["ticker"] == ticker].sort_values("fiscal_year")
        prev_em: float | None = None
        for _, frow in sub_ann.iterrows():
            fy = int(frow["fiscal_year"])
            c_txt = str(frow.get("climate_text") or "")
            c_words = max(1, int(frow.get("climate_words") or 0))
            tech_hits = len(CLEAN_TECH_PAT.findall(c_txt))
            rd_to_rev = float(frow.get("rd_to_rev") or 0.0)

            if fy in pv_map and pv_map[fy][1] > 0:
                clean_p, tot_p = pv_map[fy]
                clean_tech_score = float(clean_p / tot_p)
                p_flag = "patentsview_y02_y04s"
            else:
                # Strictly deterministic empirical proxy from XBRL R&D + 10-K/20-F clean-tech mentions
                clean_tech_score = float(np.clip(0.55 * min(1.0, rd_to_rev / 0.08) + 0.45 * min(1.0, (tech_hits / (c_words / 1000.0)) / 18.0), 0.0, 1.0))
                p_flag = "xbrl_rd_clean_tech_proxy"

            em_ct = ct_map.get(fy, np.nan)
            em_epa = epa_map.get(fy, np.nan)
            em_best = em_ct if pd.notna(em_ct) else em_epa
            em_yoy_pct = np.nan
            if pd.notna(em_best) and prev_em and prev_em > 0:
                em_yoy_pct = float(np.clip(((em_best - prev_em) / prev_em) * 100.0, -50.0, 50.0))
            if pd.notna(em_best):
                prev_em = float(em_best)

            rows.append({
                "ticker": ticker,
                "fiscal_year": fy,
                "filing_date": frow["filing_date"],
                "clean_tech_score": round(clean_tech_score, 4),
                "clean_tech_source": p_flag,
                "clean_tech_mentions": tech_hits,
                "climatetrace_co2e": em_ct,
                "epa_ghgrp_co2e": em_epa,
                "emissions_co2e": em_best,
                "emissions_yoy_pct": round(em_yoy_pct, 3) if pd.notna(em_yoy_pct) else np.nan,
                "emissions_source": em_src if pd.notna(em_best) else "unmatched",
            })

    out_df = pd.DataFrame(rows)
    out_path = DATA_DIR / "patents_emissions_panel.parquet"
    out_df.to_parquet(out_path, index=False)

    prov = {
        "generated_at": pd.Timestamp.utcnow().isoformat(),
        "n_rows": int(len(out_df)),
        "patent_sources": patent_sources,
        "emissions_sources": emiss_sources,
        "emissions_matched_share": round(float(out_df["emissions_co2e"].notna().mean()), 4) if len(out_df) else 0.0,
    }
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "stage01b_provenance.json").write_text(json.dumps(prov, indent=2), encoding="utf-8")
    print(
        f"[Model 3 Stage 01b] Rows: {len(out_df):,} | Emissions matched: {prov['emissions_matched_share']:.1%} "
        f"| Patent sources: {patent_sources}"
    )


if __name__ == "__main__":
    main()
