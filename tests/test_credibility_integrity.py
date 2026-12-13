from pathlib import Path
import json
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def test_credibility_pipeline_and_outputs() -> None:
    edgar = pd.read_parquet(ROOT / "data" / "edgar_corporate_panel.parquet")
    tci = pd.read_parquet(ROOT / "data" / "tci_firm_panel.parquet")
    assert edgar["ticker"].nunique() == 40
    assert len(edgar) == 960
    assert len(tci) == 960
    assert tci["tci_score"].between(5, 99).all()

    r_sum = json.loads((ROOT / "output" / "r_tci_summary.json").read_text(encoding="utf-8"))
    assert r_sum["n_issuers"] == 40
    assert r_sum["annualized_ls_spread_pct"] > 0.0

    st = pd.read_csv(ROOT / "output" / "tables" / "stata_tci_main.csv")
    assert len(st) == 4
    assert not st["beta"].isna().any()

    assert (ROOT / "output" / "figures" / "fig01_talk_action_gap.png").exists()
    assert (ROOT / "output" / "figures" / "fig02_drawdown_event_study.png").exists()
    assert (ROOT / "public" / "data" / "tci_bundle.json").exists()
