#!/usr/bin/env python3
"""
Meridian Transition Credibility (Model #3) — Enterprise Watchlist & Filing Alert Engine.

Reads `data/tci_annual_scored.parquet`, computes year-over-year Talk-Action Gap shifts
across consecutive SEC 10-K/20-F filings, flags material wideners, improvers, and
EU/UK mandatory-assurance high-gap issuers, and writes `output/watchlist_alerts.json`.

Copyright (c) 2026 El99Link Research and Technologies LTD, Kumasi, Ghana
Dual-licensed under AGPL-3.0-or-later and El99Link Commercial Enterprise License.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PARQUET_PATH = ROOT / "data" / "tci_annual_scored.parquet"
OUT_PATH = ROOT / "output" / "watchlist_alerts.json"

WIDENER_THRESHOLD = 0.04
IMPROVER_THRESHOLD = -0.04
HIGH_GAP_THRESHOLD = 0.15


def build_watchlist(df: pd.DataFrame) -> dict[str, Any]:
    """Compute YoY filing shifts and structured enterprise alert flags."""
    df_sorted = df.sort_values(["ticker", "fiscal_year"]).copy()

    alerts: list[dict[str, Any]] = []
    movers: list[dict[str, Any]] = []

    for ticker, grp in df_sorted.groupby("ticker", sort=True):
        grp = grp.dropna(subset=["talk_rhetoric_score", "realized_action_score"]).reset_index(drop=True)
        if grp.empty:
            continue

        latest = grp.iloc[-1]
        curr_gap = float(latest.get("talk_action_gap", latest["talk_rhetoric_score"] - latest["realized_action_score"]))
        curr_year = int(latest["fiscal_year"])
        jurisdiction = str(latest.get("jurisdiction", ""))
        csrd_wave = str(latest.get("csrd_wave", ""))

        delta_gap = 0.0
        delta_talk = 0.0
        delta_action = 0.0
        prev_year: int | None = None

        if len(grp) >= 2:
            prev = grp.iloc[-2]
            prev_year = int(prev["fiscal_year"])
            prev_gap = float(prev.get("talk_action_gap", prev["talk_rhetoric_score"] - prev["realized_action_score"]))
            delta_gap = curr_gap - prev_gap
            delta_talk = float(latest["talk_rhetoric_score"]) - float(prev["talk_rhetoric_score"])
            delta_action = float(latest["realized_action_score"]) - float(prev["realized_action_score"])

        flags: list[str] = []
        if prev_year is not None and delta_gap >= WIDENER_THRESHOLD:
            flags.append("WIDENER_ALERT")
        if prev_year is not None and delta_gap <= IMPROVER_THRESHOLD:
            flags.append("IMPROVER_SIGNAL")
        if (jurisdiction in {"EU", "UK"} or "EU" in csrd_wave or "UK" in csrd_wave) and curr_gap >= HIGH_GAP_THRESHOLD:
            flags.append("EU_UK_HIGH_GAP")

        row_obj = {
            "ticker": str(ticker),
            "company_name": str(latest.get("company_name", ticker)),
            "sector": str(latest.get("sector", "")),
            "jurisdiction": jurisdiction,
            "csrd_wave": csrd_wave,
            "prev_year": prev_year,
            "curr_year": curr_year,
            "curr_gap": round(curr_gap, 4),
            "delta_gap_yoy": round(delta_gap, 4),
            "delta_talk_yoy": round(delta_talk, 4),
            "delta_action_yoy": round(delta_action, 4),
            "tci_score": round(float(latest.get("tci_score", 0.0)), 2),
            "fwd_drawdown_pct": None if pd.isna(latest.get("fwd_drawdown_pct")) else round(float(latest["fwd_drawdown_pct"]), 2),
            "ncskew": None if pd.isna(latest.get("ncskew")) else round(float(latest["ncskew"]), 4),
            "flags": flags,
        }
        movers.append(row_obj)
        if flags:
            alerts.append(row_obj)

    alerts.sort(key=lambda r: (len(r["flags"]), abs(r["delta_gap_yoy"]), r["curr_gap"]), reverse=True)
    top_wideners = sorted(movers, key=lambda r: r["delta_gap_yoy"], reverse=True)[:10]
    top_improvers = sorted(movers, key=lambda r: r["delta_gap_yoy"])[:10]

    return {
        "schema_version": "4.0.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_parquet": PARQUET_PATH.name,
        "thresholds": {
            "widener_yoy_delta_min": WIDENER_THRESHOLD,
            "improver_yoy_delta_max": IMPROVER_THRESHOLD,
            "eu_uk_high_gap_min": HIGH_GAP_THRESHOLD,
        },
        "summary": {
            "n_issuers_evaluated": len(movers),
            "n_total_alerts": len(alerts),
            "n_widener_alerts": sum(1 for r in alerts if "WIDENER_ALERT" in r["flags"]),
            "n_improver_signals": sum(1 for r in alerts if "IMPROVER_SIGNAL" in r["flags"]),
            "n_eu_uk_high_gap": sum(1 for r in alerts if "EU_UK_HIGH_GAP" in r["flags"]),
        },
        "alerts": alerts,
        "top_wideners_yoy": top_wideners,
        "top_improvers_yoy": top_improvers,
    }


def main() -> None:
    if not PARQUET_PATH.exists():
        raise FileNotFoundError(f"Missing scored panel: {PARQUET_PATH}")

    df = pd.read_parquet(PARQUET_PATH)
    payload = build_watchlist(df)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    s = payload["summary"]
    print(
        f"[watchlist] Evaluated {s['n_issuers_evaluated']} issuers -> "
        f"{s['n_total_alerts']} alerts "
        f"(Wideners={s['n_widener_alerts']}, Improvers={s['n_improver_signals']}, EU/UK High-Gap={s['n_eu_uk_high_gap']})"
    )
    print(f"[watchlist] Saved: {OUT_PATH}")


if __name__ == "__main__":
    main()
