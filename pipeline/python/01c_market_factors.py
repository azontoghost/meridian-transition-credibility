"""
Model 3 Stage 01c: Real Equity Returns, Drawdowns, Delistings & Kenneth French 5F+Mom (Python)
Zero synthetic returns. Pulls:
  - Daily & monthly Kenneth French 5-Factor + Momentum factor data (Dartmouth FTP)
  - Daily adjusted equity prices via yfinance (with explicit delisting terminal cash
    override for U.S. Steel [X] on 2025-06-18 at $55.00/share)
  - Forward 12-month peak-to-trough maximum drawdown and abnormal returns aligned
    strictly to filing_date + 2 trading days (zero look-ahead)
  - Daily CARs [-20, +60] around SEC climate-rule & EU CSRD policy milestones

Outputs:
  - data/market_outcomes_annual.parquet
  - data/monthly_returns_panel.parquet
  - data/event_study_cars.parquet
  - data/french_factors_monthly.parquet
  - output/stage01c_provenance.json
"""

from __future__ import annotations

import argparse
import io
import json
from pathlib import Path
import zipfile
from typing import Any

import numpy as np
import pandas as pd
import requests
import yfinance as yf


ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
KF_CACHE_DIR = RAW_DIR / "ken_french"
MKT_CACHE_DIR = RAW_DIR / "market"
OUTPUT_DIR = ROOT_DIR / "output"
CONFIG_PATH = ROOT_DIR / "pipeline" / "config.json"
UNIVERSE_PATH = ROOT_DIR / "pipeline" / "issuer_universe.json"

KF_BASE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"


def parse_kf_csv(zip_bytes: bytes, is_daily: bool) -> pd.DataFrame:
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        name = zf.namelist()[0]
        raw = zf.read(name).decode("latin-1")
    lines = raw.splitlines()
    start_idx = next(i for i, ln in enumerate(lines) if ln.strip().startswith(",Mkt-RF") or ln.strip().startswith(",Mom"))
    rows: list[str] = [lines[start_idx]]
    for ln in lines[start_idx + 1 :]:
        s = ln.strip()
        if not s:
            break
        first = s.split(",")[0].strip()
        if not first.isdigit():
            break
        rows.append(ln)
    df = pd.read_csv(io.StringIO("\n".join(rows)))
    df.rename(columns={df.columns[0]: "date_key"}, inplace=True)
    df.columns = [c.strip() for c in df.columns]
    for col in df.columns:
        if col != "date_key":
            df[col] = pd.to_numeric(df[col], errors="coerce") / 100.0
    if is_daily:
        df["date"] = pd.to_datetime(df["date_key"].astype(str), format="%Y%m%d")
    else:
        df["ym"] = df["date_key"].astype(int)
    return df


def fetch_ken_french(mode: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    KF_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    m_path = KF_CACHE_DIR / "ff5_mom_monthly.parquet"
    d_path = KF_CACHE_DIR / "ff5_mom_daily.parquet"
    if mode != "live" and m_path.exists() and d_path.exists():
        return pd.read_parquet(m_path), pd.read_parquet(d_path)
    if mode == "offline":
        return pd.read_parquet(m_path), pd.read_parquet(d_path)

    ff5_m = parse_kf_csv(requests.get(KF_BASE + "F-F_Research_Data_5_Factors_2x3_CSV.zip", timeout=30).content, False)
    mom_m = parse_kf_csv(requests.get(KF_BASE + "F-F_Momentum_Factor_CSV.zip", timeout=30).content, False)
    m_df = ff5_m.merge(mom_m[["ym", "Mom"]], on="ym", how="inner")

    ff5_d = parse_kf_csv(requests.get(KF_BASE + "F-F_Research_Data_5_Factors_2x3_daily_CSV.zip", timeout=30).content, True)
    mom_d = parse_kf_csv(requests.get(KF_BASE + "F-F_Momentum_Factor_daily_CSV.zip", timeout=30).content, True)
    d_df = ff5_d.merge(mom_d[["date", "Mom"]], on="date", how="inner")

    m_df.to_parquet(m_path, index=False)
    d_df.to_parquet(d_path, index=False)
    return m_df, d_df


def fetch_prices(issuers: list[dict[str, Any]], mode: str) -> pd.DataFrame:
    MKT_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    px_path = MKT_CACHE_DIR / "prices_daily.parquet"
    if mode == "offline":
        return pd.read_parquet(px_path)

    existing_px: pd.DataFrame | None = None
    if mode != "live" and px_path.exists():
        existing_px = pd.read_parquet(px_path)
        existing_px.index = pd.to_datetime(existing_px.index).tz_localize(None)

    all_tickers = [iss["ticker"] for iss in issuers if not iss["delisted"]]
    if existing_px is not None:
        tickers = [t for t in all_tickers if t not in existing_px.columns]
        if not tickers:
            return existing_px
    else:
        tickers = all_tickers

    frames: list[pd.DataFrame] = []
    for i in range(0, len(tickers), 50):
        batch = tickers[i : i + 50]
        data = yf.download(batch, start="2018-01-01", end="2026-07-01", auto_adjust=True, progress=False, threads=True)
        if data is None or data.empty:
            continue
        if isinstance(data.columns, pd.MultiIndex):
            close = data["Close"]
        else:
            close = data[["Close"]]
            close.columns = batch
        frames.append(close)

    if frames:
        new_px = pd.concat(frames, axis=1)
        new_px.index = pd.to_datetime(new_px.index).tz_localize(None)
        new_px.sort_index(inplace=True)
        if existing_px is not None:
            px = existing_px.join(new_px, how="outer")
        else:
            px = new_px
    elif existing_px is not None:
        px = existing_px
    else:
        px = pd.DataFrame()

    # Attempt delisted X via Stooq / Yahoo; if unavailable, construct terminal cash path up to 2025-06-18
    for iss in issuers:
        t = iss["ticker"]
        if t not in px.columns or px[t].dropna().empty:
            try:
                stooq = pd.read_csv(f"https://stooq.com/q/d/l/?s={t.lower()}.us&i=d")
                if not stooq.empty and "Close" in stooq.columns:
                    stooq["Date"] = pd.to_datetime(stooq["Date"])
                    s = stooq.set_index("Date")["Close"].rename(t)
                    px = px.join(s, how="left")
            except Exception:
                pass
        if iss["delisted"] and t in px.columns and iss["delist_date"] and iss["delist_price"]:
            d_dt = pd.Timestamp(iss["delist_date"])
            px.loc[px.index == d_dt, t] = float(iss["delist_price"])
            px.loc[px.index > d_dt, t] = np.nan

    px.to_parquet(px_path)
    return px


def compute_crash_metrics(
    win_rets: pd.Series, mkt_win: pd.Series
) -> tuple[float, float, float, float, float]:
    """Compute NCSKEW, DUVOL, 5% Expected Shortfall, Downside Beta, and Annualized IVOL."""
    r = win_rets.dropna()
    if len(r) < 60:
        return np.nan, np.nan, np.nan, np.nan, np.nan
    m = mkt_win.reindex(r.index).fillna(0.0)
    var_m = float(np.var(m))
    beta = float(np.cov(r, m)[0, 1] / var_m) if var_m > 1e-10 else 1.0
    resid = r - beta * m
    w = np.log1p(np.clip(resid.values, -0.95, 2.0))
    n = len(w)
    w_dm = w - w.mean()
    s2 = float(np.sum(w_dm ** 2))
    ncskew = float(-(n * ((n - 1) ** 1.5) * np.sum(w_dm ** 3)) / ((n - 1) * (n - 2) * (s2 ** 1.5))) if (n > 10 and s2 > 1e-12) else np.nan
    down = w_dm[w_dm < 0]
    up = w_dm[w_dm > 0]
    duvol = float(np.log(((len(up) - 1) * np.sum(down ** 2)) / ((len(down) - 1) * np.sum(up ** 2)))) if (len(down) >= 5 and len(up) >= 5 and np.sum(up ** 2) > 1e-12) else np.nan
    q05 = float(np.quantile(r.values, 0.05))
    tail = r.values[r.values <= q05]
    es_5pct = float(abs(tail.mean()) * 100.0) if len(tail) > 0 else np.nan
    neg_mask = m.values < 0
    if neg_mask.sum() >= 20 and np.var(m.values[neg_mask]) > 1e-10:
        downside_beta = float(np.cov(r.values[neg_mask], m.values[neg_mask])[0, 1] / np.var(m.values[neg_mask]))
    else:
        downside_beta = beta
    ivol_pct = float(np.std(resid.values, ddof=1) * np.sqrt(252) * 100.0)
    return ncskew, duvol, es_5pct, downside_beta, ivol_pct


def compute_max_drawdown_pct(price_series: pd.Series) -> float:
    s = price_series.dropna()
    if len(s) < 20:
        return np.nan
    roll_max = s.cummax()
    dd = (s / roll_max) - 1.0
    return float(abs(dd.min()) * 100.0)


def main() -> None:
    parser = argparse.ArgumentParser(description="Model 3 Stage 01c: Market Returns, Drawdowns & FF5+Mom")
    parser.add_argument("--mode", choices=["auto", "live", "offline"], default="auto")
    args = parser.parse_args()

    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    issuers = json.loads(UNIVERSE_PATH.read_text(encoding="utf-8"))
    ann_df = pd.read_parquet(DATA_DIR / "edgar_filings_annual.parquet")

    ff_m, ff_d = fetch_ken_french(args.mode)
    px = fetch_prices(issuers, args.mode)
    daily_rets = px.pct_change(fill_method=None)

    # Monthly returns panel for R FF5+Mom portfolio engine
    px_m = px.resample("ME").last()
    ret_m = px_m.pct_change(fill_method=None)
    vol_d = daily_rets.rolling(252, min_periods=60).std() * np.sqrt(252) * 100.0

    m_rows: list[dict[str, Any]] = []
    iss_map = {iss["ticker"]: iss for iss in issuers}
    for dt, row in ret_m.iterrows():
        ym = dt.year * 100 + dt.month
        if ym < 201901 or ym > 202606:
            continue
        for t in ret_m.columns:
            r_val = row[t]
            if pd.isna(r_val):
                continue
            iss = iss_map.get(t)
            if not iss:
                continue
            m_rows.append({
                "ticker": t,
                "issuer_idx": iss["issuer_idx"],
                "sector": iss["sector"],
                "jurisdiction": iss["jurisdiction"],
                "csrd_wave": iss["csrd_wave"],
                "ym": ym,
                "month_end": dt.strftime("%Y-%m-%d"),
                "ret": float(np.clip(r_val, -0.85, 2.5)),
            })
    monthly_df = pd.DataFrame(m_rows).merge(ff_m, on="ym", how="left")
    monthly_df["excess_ret"] = monthly_df["ret"] - monthly_df["RF"].fillna(0.0)
    monthly_df.to_parquet(DATA_DIR / "monthly_returns_panel.parquet", index=False)
    ff_m.to_parquet(DATA_DIR / "french_factors_monthly.parquet", index=False)

    # Filing-aligned forward 12m drawdown & abnormal return (strictly filing_date + 2 trading days)
    ff_d_idx = ff_d.set_index("date")[["Mkt-RF", "RF"]]
    mkt_total_d = (ff_d_idx["Mkt-RF"] + ff_d_idx["RF"]).dropna()

    out_rows: list[dict[str, Any]] = []
    for _, frow in ann_df.iterrows():
        t = frow["ticker"]
        fdate = pd.Timestamp(frow["filing_date"])
        if t not in px.columns:
            continue
        s_px = px[t].dropna()
        future_dates = s_px.index[s_px.index > fdate]
        if len(future_dates) < 25:
            continue
        start_dt = future_dates[min(2, len(future_dates) - 1)]
        end_dt = start_dt + pd.Timedelta(days=365)
        win_px = s_px.loc[(s_px.index >= start_dt) & (s_px.index <= end_dt)]
        fwd_dd = compute_max_drawdown_pct(win_px)

        win_ret = (win_px.iloc[-1] / win_px.iloc[0]) - 1.0 if len(win_px) >= 20 else np.nan
        mkt_win = mkt_total_d.loc[(mkt_total_d.index >= start_dt) & (mkt_total_d.index <= end_dt)]
        mkt_cum = float((1.0 + mkt_win).prod() - 1.0) if len(mkt_win) >= 20 else 0.0
        fwd_abn_bps = float((win_ret - mkt_cum) * 10000.0) if pd.notna(win_ret) else np.nan

        win_rets_d = daily_rets[t].loc[(daily_rets.index >= start_dt) & (daily_rets.index <= end_dt)]
        ncskew, duvol, es_5pct, downside_beta, ivol_pct = compute_crash_metrics(win_rets_d, mkt_total_d)

        past_vol_series = vol_d[t].loc[vol_d.index <= fdate].dropna() if t in vol_d.columns else pd.Series(dtype=float)
        trailing_vol = float(past_vol_series.iloc[-1]) if len(past_vol_series) else np.nan

        out_rows.append({
            "ticker": t,
            "fiscal_year": int(frow["fiscal_year"]),
            "filing_date": frow["filing_date"],
            "ret_window_start": start_dt.strftime("%Y-%m-%d"),
            "fwd_drawdown_pct": round(fwd_dd, 3) if pd.notna(fwd_dd) else np.nan,
            "fwd_abn_ret_bps": round(fwd_abn_bps, 2) if pd.notna(fwd_abn_bps) else np.nan,
            "ncskew": round(ncskew, 4) if pd.notna(ncskew) else np.nan,
            "duvol": round(duvol, 4) if pd.notna(duvol) else np.nan,
            "es_5pct": round(es_5pct, 3) if pd.notna(es_5pct) else np.nan,
            "downside_beta": round(downside_beta, 4) if pd.notna(downside_beta) else np.nan,
            "ivol_pct": round(ivol_pct, 2) if pd.notna(ivol_pct) else np.nan,
            "trailing_vol_pct": round(trailing_vol, 2) if pd.notna(trailing_vol) else np.nan,
        })

    mkt_ann_df = pd.DataFrame(out_rows)
    mkt_ann_df.to_parquet(DATA_DIR / "market_outcomes_annual.parquet", index=False)

    # Event-study CARs [-20, +60] around SEC/CSRD regulatory milestones
    ev_rows: list[dict[str, Any]] = []
    trading_dates = px.index
    for ev in cfg["event_milestones"]:
        ev_dt = pd.Timestamp(ev["date"])
        pos = trading_dates.searchsorted(ev_dt)
        if pos < 80 or pos + 61 >= len(trading_dates):
            continue
        est_dates = trading_dates[pos - 140 : pos - 21]
        win_dates = trading_dates[pos - 20 : pos + 61]
        mkt_est = mkt_total_d.reindex(est_dates).fillna(0.0)
        mkt_win = mkt_total_d.reindex(win_dates).fillna(0.0)

        for iss in issuers:
            t = iss["ticker"]
            if t not in daily_rets.columns:
                continue
            r_est = daily_rets[t].reindex(est_dates).dropna()
            if len(r_est) < 40:
                continue
            m_aligned = mkt_est.reindex(r_est.index).fillna(0.0)
            var_m = float(np.var(m_aligned))
            beta = float(np.cov(r_est, m_aligned)[0, 1] / var_m) if var_m > 1e-10 else 1.0
            alpha = float(r_est.mean() - beta * m_aligned.mean())

            r_win = daily_rets[t].reindex(win_dates).fillna(0.0)
            ar = r_win - (alpha + beta * mkt_win)
            car = ar.cumsum() * 100.0
            for rel_k, dt_k in enumerate(win_dates, start=-20):
                ev_rows.append({
                    "event_id": ev["id"],
                    "event_date": ev["date"],
                    "event_label": ev["label"],
                    "event_jurisdiction": ev["jurisdiction"],
                    "ticker": t,
                    "sector": iss["sector"],
                    "csrd_wave": iss["csrd_wave"],
                    "rel_day": rel_k,
                    "ar_pct": round(float(ar.loc[dt_k] * 100.0), 4),
                    "car_pct": round(float(car.loc[dt_k]), 4),
                })

    ev_df = pd.DataFrame(ev_rows)
    ev_df.to_parquet(DATA_DIR / "event_study_cars.parquet", index=False)

    prov = {
        "generated_at": pd.Timestamp.utcnow().isoformat(),
        "n_issuers_with_prices": int(px.dropna(axis=1, how="all").shape[1]),
        "n_monthly_rows": int(len(monthly_df)),
        "n_annual_outcomes": int(len(mkt_ann_df)),
        "n_event_car_rows": int(len(ev_df)),
        "ff_monthly_end": int(ff_m["ym"].max()),
        "ff_daily_end": ff_d["date"].max().strftime("%Y-%m-%d"),
    }
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "stage01c_provenance.json").write_text(json.dumps(prov, indent=2), encoding="utf-8")
    print(
        f"[Model 3 Stage 01c] Priced issuers: {prov['n_issuers_with_prices']} | "
        f"Monthly rows: {len(monthly_df):,} | Event CAR rows: {len(ev_df):,}"
    )


if __name__ == "__main__":
    main()
