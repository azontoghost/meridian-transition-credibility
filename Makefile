PYTHON ?= python
RSCRIPT ?= Rscript
STATA ?= StataMP-64
QUARTO ?= quarto
MODE ?= auto

.PHONY: all stage1 stage2 stage3 stage4 multiverse figures paper test

all: stage1 stage2 stage3 stage4 multiverse figures test

stage1:
	$(PYTHON) pipeline/python/01_edgar_filings.py --mode $(MODE)
	$(PYTHON) pipeline/python/01b_patents_emissions.py --mode $(MODE)
	$(PYTHON) pipeline/python/01c_market_factors.py --mode $(MODE)

stage2: stage1
	$(PYTHON) pipeline/python/02_llm_credibility_index.py --mode $(MODE)

stage3: stage2
	$(RSCRIPT) --vanilla pipeline/r/03_portfolio_bayesian.R

stage4: stage3
	$(STATA) /e do pipeline/stata/04_greenwashing_panel.do
	rm -f 04_greenwashing_panel.log

multiverse: stage4
	$(PYTHON) pipeline/python/04b_multiverse_placebo.py

figures: multiverse
	$(PYTHON) pipeline/python/05_figures.py

paper: figures
	$(QUARTO) render paper/manuscript.qmd --to pdf
	$(QUARTO) render paper/si_appendix.qmd --to pdf

test:
	$(PYTHON) -m pytest tests/test_credibility_integrity.py -v
