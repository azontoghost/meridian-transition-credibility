PYTHON ?= python
RSCRIPT ?= "C:/Program Files/R/R-4.5.2/bin/x64/Rscript.exe"
STATA ?= "C:/Program Files/Stata17/StataMP-64.exe"

.PHONY: all stage1 stage2 stage3 stage4 figures test

all: stage1 stage2 stage3 stage4 figures test

stage1:
	$(PYTHON) pipeline/python/01_edgar_filings.py --mode auto

stage2: stage1
	$(PYTHON) pipeline/python/02_llm_credibility_index.py --mode auto

stage3: stage2
	$(PYTHON) -c "import pandas as pd; pd.read_parquet('data/tci_panel.parquet').to_csv('data/_m3_tci.csv', index=False)"
	$(RSCRIPT) --vanilla pipeline/r/03_portfolio_bayesian.R
	$(PYTHON) -c "import pandas as pd; pd.read_csv('data/tci_firm_panel.csv').to_parquet('data/tci_firm_panel.parquet', index=False)"

stage4: stage3
	$(PYTHON) -c "import pandas as pd; pd.read_parquet('data/tci_firm_panel.parquet').to_csv('data/_m3_s4.csv', index=False)"
	$(STATA) /e do pipeline/stata/04_greenwashing_panel.do

figures: stage4
	$(PYTHON) pipeline/python/05_figures.py

test:
	pytest -v
