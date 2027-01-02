#!/usr/bin/env python3
"""
Expand `pipeline/issuer_universe.json` from 125 baseline issuers to ~500+ global
SEC-filing issuers (S&P 500 + major EU/UK/Global 20-F ADRs) using live SEC
company_tickers.json CIK mappings.

Preserves all existing baseline issuers (issuer_idx 1..125) verbatim.
"""

from __future__ import annotations

import csv
import io
import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
import requests

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
UNIVERSE_PATH = ROOT / "pipeline" / "issuer_universe.json"

SEC_USER_AGENT = os.environ.get(
    "SEC_USER_AGENT",
    "MeridianTransitionCredibility/2.0 (samuel.sarkodie@el99link.com)",
)

GLOBAL_ADRS: dict[str, tuple[str, str, str]] = {
    # ticker: (sector, jurisdiction, csrd_wave)
    "ASML": ("Tech / Hyperscalers", "EU", "EU_Wave1"),
    "NVO": ("Healthcare", "EU", "EU_Wave1"),
    "SAP": ("Tech / Hyperscalers", "EU", "EU_Wave1"),
    "UL": ("Consumer", "UK", "UK_TCFD"),
    "DEO": ("Consumer", "UK", "UK_TCFD"),
    "GSK": ("Healthcare", "UK", "UK_TCFD"),
    "AZN": ("Healthcare", "UK", "UK_TCFD"),
    "SNY": ("Healthcare", "EU", "EU_Wave1"),
    "NVS": ("Healthcare", "NonEU", "NonEU_Wave4"),
    "HSBC": ("Financials", "UK", "UK_TCFD"),
    "BCS": ("Financials", "UK", "UK_TCFD"),
    "LYG": ("Financials", "UK", "UK_TCFD"),
    "NWG": ("Financials", "UK", "UK_TCFD"),
    "UBS": ("Financials", "NonEU", "NonEU_Wave4"),
    "ING": ("Financials", "EU", "EU_Wave1"),
    "BBVA": ("Financials", "EU", "EU_Wave1"),
    "SAN": ("Financials", "EU", "EU_Wave1"),
    "DB": ("Financials", "EU", "EU_Wave1"),
    "BTI": ("Consumer", "UK", "UK_TCFD"),
    "RELX": ("Industrials", "UK", "UK_TCFD"),
    "NGG": ("Utilities", "UK", "UK_TCFD"),
    "CRH": ("Materials", "EU", "EU_Wave1"),
    "LIN": ("Materials", "EU", "EU_Wave1"),
    "ETN": ("Industrials", "EU", "EU_Wave1"),
    "TT": ("Industrials", "EU", "EU_Wave1"),
    "JCI": ("Industrials", "EU", "EU_Wave1"),
    "STM": ("Tech / Hyperscalers", "EU", "EU_Wave1"),
    "NXPI": ("Tech / Hyperscalers", "EU", "EU_Wave1"),
    "ERIC": ("Tech / Hyperscalers", "EU", "EU_Wave1"),
    "NOK": ("Tech / Hyperscalers", "EU", "EU_Wave1"),
    "SPOT": ("Tech / Hyperscalers", "EU", "EU_Wave1"),
    "TSM": ("Tech / Hyperscalers", "NonEU", "NonEU_Wave4"),
    "SONY": ("Tech / Hyperscalers", "NonEU", "NonEU_Wave4"),
    "HMC": ("Autos & Mobility", "NonEU", "NonEU_Wave4"),
    "TM": ("Autos & Mobility", "NonEU", "NonEU_Wave4"),
    "MUFG": ("Financials", "NonEU", "NonEU_Wave4"),
    "SMFG": ("Financials", "NonEU", "NonEU_Wave4"),
    "MFG": ("Financials", "NonEU", "NonEU_Wave4"),
    "BHP": ("Metals & Mining", "NonEU", "NonEU_Wave4"),
    "RIO": ("Metals & Mining", "UK", "UK_TCFD"),
    "VALE": ("Metals & Mining", "NonEU", "NonEU_Wave4"),
    "PBR": ("Oil & Gas", "NonEU", "NonEU_Wave4"),
    "EC": ("Oil & Gas", "NonEU", "NonEU_Wave4"),
    "SU": ("Oil & Gas", "NonEU", "NonEU_Wave4"),
    "CNQ": ("Oil & Gas", "NonEU", "NonEU_Wave4"),
    "CVE": ("Oil & Gas", "NonEU", "NonEU_Wave4"),
    "ENB": ("Oil & Gas", "NonEU", "NonEU_Wave4"),
    "TRP": ("Oil & Gas", "NonEU", "NonEU_Wave4"),
    "NTR": ("Materials", "NonEU", "NonEU_Wave4"),
    "CP": ("Industrials", "NonEU", "NonEU_Wave4"),
    "CNI": ("Industrials", "NonEU", "NonEU_Wave4"),
    "RY": ("Financials", "NonEU", "NonEU_Wave4"),
    "TD": ("Financials", "NonEU", "NonEU_Wave4"),
    "BMO": ("Financials", "NonEU", "NonEU_Wave4"),
    "BNS": ("Financials", "NonEU", "NonEU_Wave4"),
    "CM": ("Financials", "NonEU", "NonEU_Wave4"),
    "SHOP": ("Tech / Hyperscalers", "NonEU", "NonEU_Wave4"),
    "SE": ("Tech / Hyperscalers", "NonEU", "NonEU_Wave4"),
    "BABA": ("Tech / Hyperscalers", "NonEU", "NonEU_Wave4"),
    "JD": ("Consumer", "NonEU", "NonEU_Wave4"),
    "BIDU": ("Tech / Hyperscalers", "NonEU", "NonEU_Wave4"),
    "INFY": ("Tech / Hyperscalers", "NonEU", "NonEU_Wave4"),
    "WIT": ("Tech / Hyperscalers", "NonEU", "NonEU_Wave4"),
    "HDB": ("Financials", "NonEU", "NonEU_Wave4"),
    "IBN": ("Financials", "NonEU", "NonEU_Wave4"),
    "MELI": ("Consumer", "NonEU", "NonEU_Wave4"),
    "ITUB": ("Financials", "NonEU", "NonEU_Wave4"),
    "ABEV": ("Consumer", "NonEU", "NonEU_Wave4"),
    "AMX": ("Telecom", "NonEU", "NonEU_Wave4"),
    "FMX": ("Consumer", "NonEU", "NonEU_Wave4"),
    "CX": ("Materials", "NonEU", "NonEU_Wave4"),
    "KOF": ("Consumer", "NonEU", "NonEU_Wave4"),
    "ORAN": ("Telecom", "EU", "EU_Wave1"),
    "TEF": ("Telecom", "EU", "EU_Wave1"),
    "VOD": ("Telecom", "UK", "UK_TCFD"),
    "PHG": ("Healthcare", "EU", "EU_Wave1"),
    "RACE": ("Autos & Mobility", "EU", "EU_Wave1"),
    "STLA": ("Autos & Mobility", "EU", "EU_Wave1"),
    "E": ("Oil & Gas", "EU", "EU_Wave1"),
    "EQNR": ("Oil & Gas", "EU", "EU_Wave1"),
    "TTE": ("Oil & Gas", "EU", "EU_Wave1"),
    "BP": ("Oil & Gas", "UK", "UK_TCFD"),
    "SHEL": ("Oil & Gas", "UK", "UK_TCFD"),
}

GICS_MAP = {
    "Energy": "Oil & Gas",
    "Utilities": "Utilities",
    "Industrials": "Industrials",
    "Materials": "Materials",
    "Information Technology": "Tech / Hyperscalers",
    "Communication Services": "Telecom",
    "Financials": "Financials",
    "Health Care": "Healthcare",
    "Consumer Discretionary": "Consumer",
    "Consumer Staples": "Consumer",
    "Real Estate": "Real Estate",
}


def fetch_sec_tickers() -> dict[str, tuple[str, str]]:
    r = requests.get(
        "https://www.sec.gov/files/company_tickers.json",
        headers={"User-Agent": SEC_USER_AGENT},
        timeout=30,
    )
    r.raise_for_status()
    data = r.json()
    out: dict[str, tuple[str, str]] = {}
    for item in data.values():
        tk = str(item.get("ticker", "")).strip().upper()
        cik = str(item.get("cik_str", "")).zfill(10)
        title = str(item.get("title", tk)).strip()
        if tk and cik != "0000000000":
            out[tk] = (cik, title)
    return out


def fetch_sp500_constituents() -> list[tuple[str, str, str]]:
    url = "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv"
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    rows: list[tuple[str, str, str]] = []
    reader = csv.DictReader(io.StringIO(r.text))
    for row in reader:
        sym = str(row.get("Symbol", "")).strip().upper().replace(".", "-")
        name = str(row.get("Security", sym)).strip()
        gics = str(row.get("GICS Sector", "Industrials")).strip()
        rows.append((sym, name, GICS_MAP.get(gics, "Industrials")))
    return rows


def main() -> None:
    existing: list[dict[str, Any]] = json.loads(UNIVERSE_PATH.read_text(encoding="utf-8"))
    seen_tickers = {str(x["ticker"]).upper() for x in existing}
    seen_ciks = {str(x["cik"]).zfill(10) for x in existing}
    next_idx = max(int(x["issuer_idx"]) for x in existing) + 1

    sec_map = fetch_sec_tickers()
    sp500 = fetch_sp500_constituents()

    added_sp = 0
    for sym, name, sector in sp500:
        cand = sec_map.get(sym) or sec_map.get(sym.replace("-", ".")) or sec_map.get(sym.replace("-", ""))
        if not cand:
            continue
        cik, sec_title = cand
        if sym in seen_tickers or cik in seen_ciks:
            continue
        seen_tickers.add(sym)
        seen_ciks.add(cik)
        existing.append(
            {
                "issuer_idx": next_idx,
                "ticker": sym,
                "company_name": sec_title or name,
                "cik": cik,
                "sector": sector,
                "jurisdiction": "US",
                "csrd_wave": "US_Domestic",
                "delisted": False,
                "delist_date": None,
                "delist_price": None,
            }
        )
        next_idx += 1
        added_sp += 1

    added_adr = 0
    for sym, (sector, jur, wave) in GLOBAL_ADRS.items():
        cand = sec_map.get(sym)
        if not cand:
            continue
        cik, sec_title = cand
        if sym in seen_tickers or cik in seen_ciks:
            continue
        seen_tickers.add(sym)
        seen_ciks.add(cik)
        existing.append(
            {
                "issuer_idx": next_idx,
                "ticker": sym,
                "company_name": sec_title or sym,
                "cik": cik,
                "sector": sector,
                "jurisdiction": jur,
                "csrd_wave": wave,
                "delisted": False,
                "delist_date": None,
                "delist_price": None,
            }
        )
        next_idx += 1
        added_adr += 1

    UNIVERSE_PATH.write_text(json.dumps(existing, indent=2), encoding="utf-8")
    print(f"[universe] Preserved 125 baseline + added {added_sp} S&P 500 + {added_adr} global ADRs -> Total={len(existing)} issuers")


if __name__ == "__main__":
    main()
