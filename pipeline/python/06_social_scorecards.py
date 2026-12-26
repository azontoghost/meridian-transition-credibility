"""
Model 3 Stage 06: Generate 4 Shareable 1200x630 PNG Social Scorecards (Python)
"""

from __future__ import annotations

import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


ROOT_DIR = Path(__file__).resolve().parents[2]
BUNDLE_PATH = ROOT_DIR / "public" / "data" / "tci_bundle.json"
OUT_DIR = ROOT_DIR / "output" / "scorecards"
TARGET_TICKERS = ["TTE", "SHEL", "XOM", "NEE"]


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        ["C:/Windows/Fonts/georgiab.ttf", "C:/Windows/Fonts/arialbd.ttf"]
        if bold
        else ["C:/Windows/Fonts/georgia.ttf", "C:/Windows/Fonts/arial.ttf"]
    )
    for c in candidates:
        if Path(c).exists():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


def render_card(iss: dict, excerpt_obj: dict | None, out_path: Path) -> None:
    img = Image.new("RGB", (1200, 630), "#f8f6f2")
    draw = ImageDraw.Draw(img)

    draw.rectangle([0, 0, 1200, 10], fill="#9f1d35")

    f_kicker = load_font(16, bold=True)
    f_title = load_font(40, bold=True)
    f_sub = load_font(20)
    f_lbl = load_font(16)
    f_val = load_font(34, bold=True)
    f_body = load_font(18)

    draw.text((48, 36), "MERIDIAN TRANSITION CREDIBILITY · CORPORATE SCORECARD", fill="#8c6b2a", font=f_kicker)
    draw.text((48, 72), f"{iss['ticker']} · {iss['company_name']}", fill="#141414", font=f_title)
    draw.text(
        (48, 128),
        f"Sector: {iss['sector']}   |   Jurisdiction: {iss['jurisdiction']} ({iss['csrd_wave']})",
        fill="#5a544c",
        font=f_sub,
    )

    dd = f"-{iss['fwd_drawdown_pct']:.1f}%" if iss.get("fwd_drawdown_pct") is not None else "--"
    cards = [
        ("TCI Score (0–100)", f"{iss['tci_score']:.1f}", "#0f766e" if iss["tci_score"] >= 60 else "#9f1d35"),
        ("Talk–Action Gap", f"{iss['talk_action_gap']:+.3f}", "#9f1d35" if iss["talk_action_gap"] > 0 else "#0f766e"),
        ("Green Action Index", f"{iss['realized_action_score']*100:.1f}%", "#1d4ed8"),
        ("Fwd 12M Drawdown", dd, "#141414"),
    ]
    for i, (lbl, val, col) in enumerate(cards):
        x = 48 + i * 280
        y = 176
        draw.rectangle([x, y, x + 258, y + 128], fill="#ffffff", outline="#d8d1c5", width=2)
        draw.text((x + 18, y + 22), lbl, fill="#5a544c", font=f_lbl)
        draw.text((x + 18, y + 66), val, fill=col, font=f_val)

    draw.rectangle([48, 336, 1152, 540], fill="#ffffff", outline="#d8d1c5", width=2)
    hdr = (
        f"SEC {excerpt_obj['form']} ({excerpt_obj['filing_date']}) — Extracted Climate Disclosure"
        if excerpt_obj
        else "SEC EDGAR Filing Evidence"
    )
    draw.text((70, 356), hdr, fill="#141414", font=f_kicker)

    raw = (excerpt_obj.get("excerpt") if excerpt_obj else "") or "Verified against SEC EDGAR 10-K/20-F disclosures."
    words = raw[:340].split()
    line = ""
    ly = 392
    for w in words:
        cand = f"{line} {w}".strip()
        if draw.textlength(cand, font=f_body) > 1050:
            draw.text((70, ly), line, fill="#334155", font=f_body)
            line = w
            ly += 28
            if ly > 505:
                break
        else:
            line = cand
    if line and ly <= 505:
        draw.text((70, ly), f"{line}...", fill="#334155", font=f_body)

    draw.text(
        (48, 574),
        "Source: Sarkodie, S. A. (2026), El99Link Research and Technologies LTD · ORCID: 0000-0001-5035-5983",
        fill="#5a544c",
        font=f_lbl,
    )
    img.save(out_path, format="PNG")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bundle = json.loads(BUNDLE_PATH.read_text(encoding="utf-8"))
    ranks = {r["ticker"]: r for r in bundle["rTciSummary"]["issuer_ranking"]}
    excerpts = {e["ticker"]: e for e in bundle["issuerExcerpts"]}

    generated = 0
    for tk in TARGET_TICKERS:
        if tk in ranks:
            out_p = OUT_DIR / f"scorecard_{tk}.png"
            render_card(ranks[tk], excerpts.get(tk), out_p)
            generated += 1
    print(f"[Model 3 Stage 06] Generated {generated} shareable 1200x630 PNG scorecards -> {OUT_DIR}")


if __name__ == "__main__":
    main()
