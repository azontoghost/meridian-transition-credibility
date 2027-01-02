"""
Model 3 Stage 01a: Real SEC EDGAR 10-K / 20-F Filing Text & XBRL Panel (Python)
Pulls live SEC EDGAR submissions, full-text Item 1A / MD&A climate passages,
and multi-taxonomy XBRL companyfacts (us-gaap + ifrs-full) across 110 verified
corporate issuers (2019-2026), strictly aligned by filing_date (zero look-ahead).

Outputs:
  - data/edgar_filings_annual.parquet
  - data/edgar_corporate_panel.parquet
  - output/stage01_provenance.json
"""

from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import time
from typing import Any

from bs4 import BeautifulSoup  # noqa: F401
import html as html_lib
from dotenv import load_dotenv
import numpy as np
import pandas as pd
import requests


ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")

DATA_DIR = ROOT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
SUB_CACHE_DIR = RAW_DIR / "edgar_submissions"
XBRL_CACHE_DIR = RAW_DIR / "edgar_xbrl"
TEXT_CACHE_DIR = RAW_DIR / "edgar_text"
OUTPUT_DIR = ROOT_DIR / "output"
CONFIG_PATH = ROOT_DIR / "pipeline" / "config.json"
UNIVERSE_PATH = ROOT_DIR / "pipeline" / "issuer_universe.json"

SEC_USER_AGENT = os.environ.get(
    "SEC_USER_AGENT",
    "MeridianTransitionCredibility/2.0 (samuel.sarkodie@el99link.com)",
)

CLIMATE_KEYWORDS = re.compile(
    r"\b(climate|carbon|co2|emissions?|ghg|greenhouse|net[- ]zero|decarboniz\w*|"
    r"renewable|solar|wind|hydrogen|ccs|ccus|methane|transition\s+risk|"
    r"scope\s+[123]|paris\s+agreement|sbti|tcfd|csrd|sustainability|clean\s+energy|"
    r"electrif\w*|energy\s+transition|capex|capital\s+expenditure)\b",
    re.IGNORECASE,
)

NON_CLIMATE_KEYWORDS = re.compile(
    r"\b(cybersecurity|ransomware|data\s+breach|litigation|antitrust|"
    r"intellectual\s+property|patent\s+infringement|interest\s+rate|foreign\s+exchange|"
    r"labor\s+union|collective\s+bargaining|pandemic|supply\s+chain)\b",
    re.IGNORECASE,
)

XBRL_TAGS: dict[str, list[tuple[str, str]]] = {
    "capex": [
        ("us-gaap", "PaymentsToAcquirePropertyPlantAndEquipment"),
        ("us-gaap", "PaymentsToAcquireProductiveAssets"),
        ("us-gaap", "CapitalExpendituresIncurredButNotYetPaid"),
        ("us-gaap", "AdditionsToPropertyPlantAndEquipment"),
        ("ifrs-full", "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities"),
        ("ifrs-full", "AdditionsOtherThanThroughBusinessCombinationsPropertyPlantAndEquipment"),
        ("ifrs-full", "AcquisitionsOfPropertyPlantAndEquipment"),
    ],
    "rd": [
        ("us-gaap", "ResearchAndDevelopmentExpense"),
        ("us-gaap", "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost"),
        ("ifrs-full", "ResearchAndDevelopmentExpense"),
    ],
    "assets": [
        ("us-gaap", "Assets"),
        ("ifrs-full", "Assets"),
    ],
    "revenue": [
        ("us-gaap", "RevenueFromContractWithCustomerExcludingAssessedTax"),
        ("us-gaap", "Revenues"),
        ("us-gaap", "SalesRevenueNet"),
        ("ifrs-full", "Revenue"),
    ],
    "ppe": [
        ("us-gaap", "PropertyPlantAndEquipmentNet"),
        ("ifrs-full", "PropertyPlantAndEquipment"),
    ],
    "lt_debt": [
        ("us-gaap", "LongTermDebtNoncurrent"),
        ("us-gaap", "LongTermDebt"),
        ("ifrs-full", "NoncurrentPortionOfNoncurrentBorrowings"),
    ],
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sec_get(session: requests.Session, url: str, timeout: int = 25) -> requests.Response | None:
    for attempt in range(4):
        try:
            resp = session.get(url, headers={"User-Agent": SEC_USER_AGENT}, timeout=timeout)
            if resp.status_code == 200:
                time.sleep(0.13)
                return resp
            if resp.status_code in (429, 500, 502, 503, 504):
                time.sleep(0.6 * (2 ** attempt))
                continue
            return None
        except requests.RequestException:
            time.sleep(0.5 * (2 ** attempt))
    return None


def fetch_json_cached(
    session: requests.Session, url: str, cache_path: Path, mode: str
) -> tuple[dict[str, Any] | None, str]:
    if mode != "live" and cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8")), "cached"
    if mode == "offline":
        if cache_path.exists():
            return json.loads(cache_path.read_text(encoding="utf-8")), "cached"
        return None, "missing_offline"
    resp = sec_get(session, url)
    if resp is not None:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_bytes(resp.content)
        return resp.json(), "live"
    if cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8")), "cached_fallback"
    return None, "failed"


def extract_annual_filings(submissions: dict[str, Any], min_date: str = "2019-01-01", max_date: str = "2026-06-30") -> list[dict[str, str]]:
    recent = submissions.get("filings", {}).get("recent", {})
    forms = recent.get("form", [])
    accs = recent.get("accessionNumber", [])
    fdates = recent.get("filingDate", [])
    rdates = recent.get("reportDate", [])
    docs = recent.get("primaryDocument", [])

    rows: list[dict[str, str]] = []
    seen_rdate: set[str] = set()
    for form, acc, fdate, rdate, doc in zip(forms, accs, fdates, rdates, docs):
        if form not in ("10-K", "20-F"):
            continue
        if not fdate or fdate < min_date or fdate > max_date:
            continue
        rkey = rdate or fdate[:4]
        if rkey in seen_rdate:
            continue
        seen_rdate.add(rkey)
        rows.append({
            "form": form,
            "accession_number": acc,
            "filing_date": fdate,
            "report_date": rdate or fdate,
            "fiscal_year": int((rdate or fdate)[:4]),
            "primary_document": doc,
        })
    rows.sort(key=lambda x: x["filing_date"])
    return rows


SCRIPT_STYLE_RE = re.compile(r"<(script|style|ix:header|ix:hidden)\b[^>]*>.*?</\1>", re.IGNORECASE | re.DOTALL)
TAG_RE = re.compile(r"<[^>]+>")


def parse_filing_climate_text(html_bytes: bytes) -> dict[str, Any]:
    raw_html = html_bytes[:18_000_000].decode("utf-8", errors="ignore")
    cleaned = SCRIPT_STYLE_RE.sub(" ", raw_html)
    text_only = html_lib.unescape(TAG_RE.sub("\n", cleaned))
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text_only.splitlines()]
    paragraphs = [ln for ln in lines if len(ln) >= 60]
    total_words = sum(len(p.split()) for p in paragraphs)

    climate_paras: list[str] = []
    non_climate_words = 0
    for p in paragraphs:
        if CLIMATE_KEYWORDS.search(p):
            climate_paras.append(p)
        elif NON_CLIMATE_KEYWORDS.search(p):
            non_climate_words += len(p.split())

    climate_text = "\n".join(climate_paras[:120])
    climate_words = sum(len(p.split()) for p in climate_paras)
    excerpt = " ".join(climate_paras[:3])[:1200] if climate_paras else ""

    return {
        "total_words": int(total_words),
        "climate_words": int(climate_words),
        "climate_para_count": len(climate_paras),
        "non_climate_words": int(non_climate_words),
        "climate_text": climate_text,
        "excerpt": excerpt,
    }


def fetch_or_load_filing_text(
    session: requests.Session,
    cik: str,
    ticker: str,
    filing: dict[str, Any],
    mode: str,
) -> tuple[dict[str, Any], str]:
    acc = filing["accession_number"]
    acc_nodash = acc.replace("-", "")
    safe_ticker = ticker.replace(".", "_")
    cache_path = TEXT_CACHE_DIR / f"{safe_ticker}_{filing['fiscal_year']}_{acc_nodash}.json"
    if mode != "live" and cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8")), "cached"
    if mode == "offline":
        if cache_path.exists():
            return json.loads(cache_path.read_text(encoding="utf-8")), "cached"
        return {"total_words": 0, "climate_words": 0, "climate_para_count": 0, "non_climate_words": 0, "climate_text": "", "excerpt": ""}, "missing_offline"

    doc = filing["primary_document"]
    url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc_nodash}/{doc}"
    resp = sec_get(session, url, timeout=30)
    if resp is not None:
        parsed = parse_filing_climate_text(resp.content)
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(parsed), encoding="utf-8")
        return parsed, "live"
    if cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8")), "cached_fallback"
    return {"total_words": 0, "climate_words": 0, "climate_para_count": 0, "non_climate_words": 0, "climate_text": "", "excerpt": ""}, "failed"


def extract_xbrl_annual_series(xbrl: dict[str, Any] | None) -> dict[int, dict[str, float]]:
    if not xbrl:
        return {}
    facts = xbrl.get("facts", {})
    by_year: dict[int, dict[str, float]] = {}

    for metric, tag_list in XBRL_TAGS.items():
        is_flow = metric in ("capex", "rd", "revenue")
        for taxonomy, tag in tag_list:
            units = facts.get(taxonomy, {}).get(tag, {}).get("units", {})
            items = None
            for unit_key in ("USD", "EUR", "GBP", "BRL", "KRW", "TWD", "NOK"):
                if unit_key in units:
                    items = units[unit_key]
                    break
            if not items:
                continue
            for it in items:
                form = it.get("form", "")
                if form not in ("10-K", "20-F", "10-K/A", "20-F/A"):
                    continue
                end_s = it.get("end", "")
                if not end_s or len(end_s) < 4:
                    continue
                yr = int(end_s[:4])
                if yr < 2018 or yr > 2026:
                    continue
                if is_flow and it.get("start"):
                    try:
                        d0 = datetime.strptime(it["start"], "%Y-%m-%d")
                        d1 = datetime.strptime(end_s, "%Y-%m-%d")
                        days = (d1 - d0).days
                        if days < 320 or days > 385:
                            continue
                    except ValueError:
                        continue
                val = it.get("val")
                if val is None:
                    continue
                by_year.setdefault(yr, {})
                if metric not in by_year[yr]:
                    by_year[yr][metric] = float(val)
            if any(metric in by_year.get(y, {}) for y in range(2019, 2026)):
                break
    return by_year


def quarter_end_date(year: int, quarter: int) -> str:
    month_day = {1: "03-31", 2: "06-30", 3: "09-30", 4: "12-31"}[quarter]
    return f"{year}-{month_day}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Model 3 Stage 01a: Real SEC EDGAR 10-K/20-F & XBRL Panel")
    parser.add_argument("--mode", choices=["auto", "live", "offline"], default="auto")
    args = parser.parse_args()

    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    issuers = json.loads(UNIVERSE_PATH.read_text(encoding="utf-8"))
    start_year = int(cfg["start_year"])
    end_year = int(cfg["end_year"])

    session = requests.Session()
    annual_rows: list[dict[str, Any]] = []
    source_counts: dict[str, int] = {}
    text_counts: dict[str, int] = {}

    for iss in issuers:
        ticker = iss["ticker"]
        cik = iss["cik"]
        safe_t = ticker.replace(".", "_")

        sub_url = f"https://data.sec.gov/submissions/CIK{cik}.json"
        sub_json, sub_src = fetch_json_cached(session, sub_url, SUB_CACHE_DIR / f"{safe_t}.json", args.mode)
        source_counts[sub_src] = source_counts.get(sub_src, 0) + 1

        xbrl_url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
        xbrl_json, _ = fetch_json_cached(session, xbrl_url, XBRL_CACHE_DIR / f"{safe_t}.json", args.mode)
        xbrl_by_yr = extract_xbrl_annual_series(xbrl_json)

        filings = extract_annual_filings(sub_json) if sub_json else []
        for f in filings:
            txt_info, txt_src = fetch_or_load_filing_text(session, cik, ticker, f, args.mode)
            text_counts[txt_src] = text_counts.get(txt_src, 0) + 1

            fy = f["fiscal_year"]
            fin = xbrl_by_yr.get(fy) or xbrl_by_yr.get(fy - 1) or {}
            assets = fin.get("assets")
            capex = fin.get("capex")
            rd = fin.get("rd")
            rev = fin.get("revenue")
            ppe = fin.get("ppe")
            lt_debt = fin.get("lt_debt")

            capex = abs(capex) if capex is not None else None
            capex_to_assets = (capex / assets) if (capex is not None and assets and assets > 0) else np.nan
            rd_to_rev = (rd / rev) if (rd is not None and rev and rev > 0) else 0.0
            leverage = (lt_debt / assets) if (lt_debt is not None and assets and assets > 0) else np.nan
            log_assets = float(np.log(assets)) if (assets and assets > 0) else np.nan

            annual_rows.append({
                "issuer_idx": iss["issuer_idx"],
                "ticker": ticker,
                "company_name": iss["company_name"],
                "cik": cik,
                "sector": iss["sector"],
                "jurisdiction": iss["jurisdiction"],
                "csrd_wave": iss["csrd_wave"],
                "delisted": bool(iss["delisted"]),
                "delist_date": iss["delist_date"],
                "delist_price": iss["delist_price"],
                "form": f["form"],
                "accession_number": f["accession_number"],
                "sec_filing_url": f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{f['accession_number'].replace('-', '')}/{f['primary_document']}",
                "filing_date": f["filing_date"],
                "report_date": f["report_date"],
                "fiscal_year": fy,
                "total_words": txt_info["total_words"],
                "climate_words": txt_info["climate_words"],
                "climate_para_count": txt_info["climate_para_count"],
                "non_climate_words": txt_info["non_climate_words"],
                "climate_text": txt_info["climate_text"],
                "excerpt": txt_info["excerpt"],
                "assets": assets,
                "capex": capex,
                "rd": rd,
                "revenue": rev,
                "ppe": ppe,
                "lt_debt": lt_debt,
                "capex_to_assets": capex_to_assets,
                "rd_to_rev": rd_to_rev,
                "leverage": leverage,
                "log_assets": log_assets,
                "n_filings_total": len(filings),
            })

    ann_df = pd.DataFrame(annual_rows)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    ann_path = DATA_DIR / "edgar_filings_annual.parquet"
    ann_df.to_parquet(ann_path, index=False)

    # Expand strictly point-in-time to issuer-quarter panel (each quarter sees latest filing_date <= quarter_end)
    q_rows: list[dict[str, Any]] = []
    for iss in issuers:
        sub_ann = ann_df[ann_df["ticker"] == iss["ticker"]].sort_values("filing_date")
        if sub_ann.empty:
            continue
        for yr in range(start_year, end_year + 1):
            for qtr in range(1, 5):
                q_end = quarter_end_date(yr, qtr)
                if iss["delisted"] and iss["delist_date"] and q_end > iss["delist_date"]:
                    # Allow final quarter containing delist_date, stop afterwards
                    prev_q_end = quarter_end_date(yr if qtr > 1 else yr - 1, qtr - 1 if qtr > 1 else 4)
                    if prev_q_end >= iss["delist_date"]:
                        continue
                avail = sub_ann[sub_ann["filing_date"] <= q_end]
                if avail.empty:
                    continue
                latest = avail.iloc[-1]
                q_rows.append({
                    "issuer_idx": iss["issuer_idx"],
                    "ticker": iss["ticker"],
                    "company_name": iss["company_name"],
                    "cik": iss["cik"],
                    "sector": iss["sector"],
                    "jurisdiction": iss["jurisdiction"],
                    "csrd_wave": iss["csrd_wave"],
                    "delisted": bool(iss["delisted"]),
                    "delist_date": iss["delist_date"],
                    "year": yr,
                    "quarter": qtr,
                    "yq_num": yr * 10 + qtr,
                    "quarter_end": q_end,
                    "filing_date": latest["filing_date"],
                    "fiscal_year": int(latest["fiscal_year"]),
                    "accession_number": latest["accession_number"],
                    "form": latest["form"],
                    "n_filings_total": int(latest["n_filings_total"]),
                    "total_words": int(latest["total_words"]),
                    "climate_words": int(latest["climate_words"]),
                    "climate_para_count": int(latest["climate_para_count"]),
                    "non_climate_words": int(latest["non_climate_words"]),
                    "capex_to_assets": float(latest["capex_to_assets"]) if pd.notna(latest["capex_to_assets"]) else np.nan,
                    "rd_to_rev": float(latest["rd_to_rev"]) if pd.notna(latest["rd_to_rev"]) else 0.0,
                    "leverage": float(latest["leverage"]) if pd.notna(latest["leverage"]) else np.nan,
                    "log_assets": float(latest["log_assets"]) if pd.notna(latest["log_assets"]) else np.nan,
                    "revenue": float(latest["revenue"]) if pd.notna(latest["revenue"]) else np.nan,
                    "ppe": float(latest["ppe"]) if pd.notna(latest["ppe"]) else np.nan,
                })

    q_df = pd.DataFrame(q_rows)
    panel_path = DATA_DIR / "edgar_corporate_panel.parquet"
    q_df.to_parquet(panel_path, index=False)

    capex_cov = float(q_df["capex_to_assets"].notna().mean()) if len(q_df) else 0.0
    prov = {
        "generated_at": pd.Timestamp.utcnow().isoformat(),
        "mode": args.mode,
        "n_issuers_universe": len(issuers),
        "n_issuers_with_filings": int(q_df["ticker"].nunique()) if len(q_df) else 0,
        "n_annual_filings": int(len(ann_df)),
        "n_panel_rows": int(len(q_df)),
        "capex_coverage_share": round(capex_cov, 4),
        "submissions_sources": source_counts,
        "text_sources": text_counts,
        "sha256_annual_parquet": sha256_file(ann_path),
        "sha256_panel_parquet": sha256_file(panel_path),
    }
    (OUTPUT_DIR / "stage01_provenance.json").write_text(json.dumps(prov, indent=2), encoding="utf-8")
    print(
        f"[Model 3 Stage 01a] Filings: {len(ann_df):,} | Panel rows: {len(q_df):,} "
        f"({prov['n_issuers_with_filings']} firms) | CapEx cov: {capex_cov:.1%}"
    )


if __name__ == "__main__":
    main()
