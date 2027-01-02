# Meridian Transition Credibility (Model #3)

[![Software DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25772444.svg)](https://doi.org/10.5281/zenodo.25772444)
[![Dataset DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25772305.svg)](https://doi.org/10.5281/zenodo.25772305)

**Talk–Action Gaps in Corporate Decarbonization: Sentence-Level Transition Credibility, Mandatory Assurance, and Left-Tail Equity Crash Risk**

**Live Interactive Workbench:** [https://azontoghost.github.io/meridian-transition-credibility/](https://azontoghost.github.io/meridian-transition-credibility/)  
**Zenodo Software Archive (`AGPL-3.0-or-later`):** [https://doi.org/10.5281/zenodo.25772444](https://doi.org/10.5281/zenodo.25772444)  
**Zenodo Dataset Archive (`CC BY-NC 4.0`):** [https://doi.org/10.5281/zenodo.25772305](https://doi.org/10.5281/zenodo.25772305)

Reproducible polyglot research pipeline (**Python 3.10 + R 4.5.2 + Stata 17 MP + Quarto**) linking SEC EDGAR `10-K`/`20-F` climate disclosures, multi-taxonomy XBRL capital expenditures (`us-gaap` and `ifrs-full`), clean-technology innovation (PatentsView / EPO OPS with XBRL R&D fallback), realized facility emissions (Climate TRACE and EPA GHGRP), and Kenneth French 5-Factor + Momentum equity returns across 568 matched SEC-filing global listed issuers (4,013 annual `10-K`/`20-F` filings, 2019–2026).

## Pipeline Architecture
1. **Stage 01a–01c (Python):** Live SEC EDGAR filing text + XBRL extraction, PatentsView/Climate TRACE/EPA ingestion, and daily/monthly equity returns + French 5F+Mom factors.
2. **Stage 02 (Python):** Point-in-time multi-dimensional NLP scoring (aspirational rhetoric, quantified specificity, funded action backing, TF-IDF boilerplate persistence) with strictly expanding-window standardization (zero look-ahead leakage).
3. **Stage 03 (R 4.5.2):** Lagged calendar-time quintile portfolios, net-of-turnover FF5+Mom alphas, Newey–West HAC & moving-block bootstrap inference, firm-level empirical-Bayes shrinkage, and `fixest` two-way FE parity.
4. **Stage 04 & 04b (Stata 17 MP + Python):** Two-way clustered panel drawdown regressions, staggered difference-in-differences around EU CSRD Wave 1 vs. SEC climate-rule milestones, 32-specification multiverse curve, and 4 placebo/falsification tests.
5. **Stage 05–07 (Python, Quarto, React, Pytest):** 4 main + 2 SI 300 DPI figures, Quarto/XeLaTeX manuscript + SI Appendix, 6-tab interactive Talk–Action Gap Explorer, and 6-test automated integrity suite.

## Quickstart

```powershell
Copy-Item .env.example .env
pip install -r requirements.txt
.\run_pipeline.ps1 -Mode auto
```

## Interactive Explorer

```powershell
npm install
npm run dev
```

## Author, Licensing & Citation

- **Corresponding Author:** Samuel Asumadu Sarkodie (`El99Link Research and Technologies LTD, Kumasi, Ghana`)
- **Email:** [samuel.sarkodie@el99link.com](mailto:samuel.sarkodie@el99link.com)
- **ORCID:** [https://orcid.org/0000-0001-5035-5983](https://orcid.org/0000-0001-5035-5983)
- **Zenodo Software DOI (v4.0.1):** [10.5281/zenodo.25772444](https://doi.org/10.5281/zenodo.25772444) (Concept DOI: `10.5281/zenodo.25772443`)
- **Zenodo Dataset DOI (v4.0.1):** [10.5281/zenodo.25772305](https://doi.org/10.5281/zenodo.25772305) (Concept DOI: `10.5281/zenodo.25647632`)
- **License:** Dual-licensed under `AGPL-3.0-or-later` + **El99Link Commercial Enterprise License** (core workbench and modeling engine); harmonized academic replication datasets licensed under `CC BY-NC 4.0`. Copyright (c) 2026 El99Link Research and Technologies LTD, Kumasi, Ghana.

```bibtex
@article{sarkodie_2026_meridian_tci,
  author       = {Sarkodie, Samuel Asumadu},
  institution  = {El99Link Research and Technologies LTD, Kumasi, Ghana},
  title        = {Talk--Action Gaps in Corporate Decarbonization: Sentence-Level Transition Credibility, Mandatory Assurance, and Left-Tail Equity Crash Risk},
  year         = {2026},
  version      = {4.0.1},
  doi          = {10.5281/zenodo.25772444},
  note         = {Replication Dataset DOI: 10.5281/zenodo.25772305},
  url          = {https://doi.org/10.5281/zenodo.25772444},
  orcid        = {0000-0001-5035-5983},
  email        = {samuel.sarkodie@el99link.com}
}
```
