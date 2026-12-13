param([ValidateSet("auto","live","offline")][string]$Mode = "auto")
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root
python pipeline/python/01_edgar_filings.py --mode $Mode
python pipeline/python/02_llm_credibility_index.py --mode $Mode
python -c "import pandas as pd; pd.read_parquet('data/tci_panel.parquet').to_csv('data/_m3_tci.csv', index=False)"
& "C:\Program Files\R\R-4.5.2\bin\x64\Rscript.exe" --vanilla pipeline/r/03_portfolio_bayesian.R
python -c "import pandas as pd; pd.read_csv('data/tci_firm_panel.csv').to_parquet('data/tci_firm_panel.parquet', index=False); pd.read_csv('data/tci_firm_panel.csv').to_csv('data/_m3_s4.csv', index=False)"
Remove-Item 'data\_m3_tci.csv' -ErrorAction SilentlyContinue
$proc = Start-Process -FilePath "C:\Program Files\Stata17\StataMP-64.exe" -ArgumentList '/e','do','pipeline/stata/04_greenwashing_panel.do' -WorkingDirectory $Root -Wait -PassThru
Remove-Item 'data\_m3_s4.csv' -ErrorAction SilentlyContinue
python pipeline/python/05_figures.py
pytest -v
