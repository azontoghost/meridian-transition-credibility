* Model 3 Stage 04: Talk-Action Gap Equity Drawdown & Penalty Panel (Stata 17 MP)
clear all
set more off
capture mkdir "output"
capture mkdir "output/tables"
capture mkdir "output/logs"
log using "output/logs/04_greenwashing_panel.log", replace text

import delimited using "data/_m3_s4.csv", clear varnames(1)
xtset issuer_idx yq_num

* Col 1: Pooled OLS with Sector FE
quietly regress fwd_drawdown_pct talk_action_gap_z clean_patent_share i.sector_num, vce(cluster issuer_idx)
local b1 = _b[talk_action_gap_z]
local s1 = _se[talk_action_gap_z]
local p1 = 2 * ttail(e(df_r), abs(`b1'/`s1'))
local n1 = e(N)
local r1 = e(r2)

* Col 2: Issuer + Sector-Quarter High-Dim FE Equivalent
quietly regress fwd_drawdown_pct talk_action_gap_z clean_patent_share i.issuer_idx i.yq_num, vce(cluster issuer_idx)
local b2 = _b[talk_action_gap_z]
local s2 = _se[talk_action_gap_z]
local p2 = 2 * ttail(e(df_r), abs(`b2'/`s2'))
local n2 = e(N)
local r2 = e(r2)

* Col 3: High-Gap Greenwashing Tail Indicator (>80th pct)
quietly regress fwd_drawdown_pct high_gap_flag clean_patent_share i.issuer_idx i.yq_num, vce(cluster issuer_idx)
local b3 = _b[high_gap_flag]
local s3 = _se[high_gap_flag]
local p3 = 2 * ttail(e(df_r), abs(`b3'/`s3'))
local n3 = e(N)
local r3 = e(r2)

* Col 4: Forward Abnormal Returns (bps)
quietly regress fwd_abn_ret_bps talk_action_gap_z clean_patent_share i.issuer_idx i.yq_num, vce(cluster issuer_idx)
local b4 = _b[talk_action_gap_z]
local s4 = _se[talk_action_gap_z]
local p4 = 2 * ttail(e(df_r), abs(`b4'/`s4'))
local n4 = e(N)
local r4 = e(r2)

file open fm using "output/tables/stata_tci_main.csv", write replace
file write fm "spec,outcome,beta,se,p_value,n_obs,r2" _n
file write fm "col1_sector_fe,fwd_drawdown_pct," %10.4f (`b1') "," %10.4f (`s1') "," %10.6f (`p1') ",`n1'," %8.4f (`r1') _n
file write fm "col2_issuer_yq_fe,fwd_drawdown_pct," %10.4f (`b2') "," %10.4f (`s2') "," %10.6f (`p2') ",`n2'," %8.4f (`r2') _n
file write fm "col3_high_gap_tail,fwd_drawdown_pct," %10.4f (`b3') "," %10.4f (`s3') "," %10.6f (`p3') ",`n3'," %8.4f (`r3') _n
file write fm "col4_abn_ret_bps,fwd_abn_ret_bps," %10.4f (`b4') "," %10.4f (`s4') "," %10.6f (`p4') ",`n4'," %8.4f (`r4') _n
file close fm

local fb1 : display %6.2f `b1'
local fs1 : display %5.2f `s1'
local fb2 : display %6.2f `b2'
local fs2 : display %5.2f `s2'
local fb4 : display %6.1f `b4'
local fs4 : display %5.1f `s4'

file open ftex using "output/tables/tab_tci_main.tex", write replace
file write ftex "\begin{table}[htbp]" _n
file write ftex "\centering" _n
file write ftex "\caption{Decarbonization Talk--Action Gaps, Equity Drawdowns, and Abnormal Returns}" _n
file write ftex "\begin{tabular}{lccc}" _n
file write ftex "\toprule" _n
file write ftex " & (1) Drawdown (\%) & (2) Issuer+Time FE & (3) Abn. Ret (bps) \\" _n
file write ftex "\midrule" _n
file write ftex "Talk--Action Gap ($Z$) & `fb1' (`fs1') & `fb2' (`fs2') & `fb4' (`fs4') \\" _n
file write ftex "Issuer \& Year-Quarter FE & No & Yes & Yes \\" _n
file write ftex "Observations & `n1' & `n2' & `n4' \\" _n
file write ftex "\bottomrule" _n
file write ftex "\end{tabular}" _n
file write ftex "\end{table}" _n
file close ftex

di "=== Model 3 Stage 04 Complete | Drawdown FE beta = " %6.2f (`b2') "% | Abn Ret = " %6.1f (`b4') " bps ==="
log close
