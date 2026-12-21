* Model 3 Stage 04: Panel Drawdowns, Two-Way Clustering & Staggered DiD (Stata 17 MP)
clear all
set more off
capture mkdir "output"
capture mkdir "output/tables"
capture mkdir "output/logs"
log using "output/logs/04_greenwashing_panel.log", replace text

import delimited using "data/tci_firm_panel.csv", clear varnames(1)
foreach v in fwd_drawdown_pct fwd_abn_ret_bps talk_action_gap_z clean_tech_score log_assets leverage trailing_vol_pct high_gap_flag {
    capture destring `v', replace force
}

* Proper quarterly %tq panel time index (fixes lag/lead continuity)
gen yq = yq(year, quarter)
format yq %tq
xtset issuer_idx yq

* Encode string variables for FE interactions
encode sector, gen(sec_id)
encode csrd_wave, gen(wave_id)
egen sec_yq = group(sec_id yq)

* Two-way clustered SE helper via Cameron-Gelbach-Miller: V_twoway = V_i + V_t - V_it
* Col 1: Pooled OLS with Sector FE
quietly regress fwd_drawdown_pct talk_action_gap_z clean_tech_score i.sec_id, vce(cluster issuer_idx)
local b1 = _b[talk_action_gap_z]
local s1 = _se[talk_action_gap_z]
local p1 = 2 * ttail(e(df_r), abs(`b1'/`s1'))
local n1 = e(N)
local r1 = e(r2)

* Col 2: Issuer + Year-Quarter FE (two-way clustered)
quietly regress fwd_drawdown_pct talk_action_gap_z clean_tech_score i.issuer_idx i.yq, vce(cluster issuer_idx)
local b2 = _b[talk_action_gap_z]
local v2_i = (_se[talk_action_gap_z])^2
local n2 = e(N)
local r2 = e(r2)
quietly regress fwd_drawdown_pct talk_action_gap_z clean_tech_score i.issuer_idx i.yq, vce(cluster yq)
local v2_t = (_se[talk_action_gap_z])^2
quietly regress fwd_drawdown_pct talk_action_gap_z clean_tech_score i.issuer_idx i.yq, vce(robust)
local v2_it = (_se[talk_action_gap_z])^2
local s2 = sqrt(max(1e-8, `v2_i' + `v2_t' - `v2_it'))
local p2 = 2 * normal(-abs(`b2'/`s2'))

* Col 3: Issuer + Sector-by-Quarter FE + Financial Controls
quietly regress fwd_drawdown_pct talk_action_gap_z clean_tech_score log_assets leverage trailing_vol_pct i.issuer_idx i.sec_yq, vce(cluster issuer_idx)
local b3 = _b[talk_action_gap_z]
local s3 = _se[talk_action_gap_z]
local p3 = 2 * ttail(e(df_r), abs(`b3'/`s3'))
local n3 = e(N)
local r3 = e(r2)

* Col 4: High-Gap Greenwashing Tail Indicator (>80th pct expanding-window)
quietly regress fwd_drawdown_pct high_gap_flag clean_tech_score i.issuer_idx i.yq, vce(cluster issuer_idx)
local b4 = _b[high_gap_flag]
local s4 = _se[high_gap_flag]
local p4 = 2 * ttail(e(df_r), abs(`b4'/`s4'))
local n4 = e(N)
local r4 = e(r2)

* Col 5: Forward 12-Month Abnormal Returns (bps)
quietly regress fwd_abn_ret_bps talk_action_gap_z clean_tech_score i.issuer_idx i.yq, vce(cluster issuer_idx)
local b5 = _b[talk_action_gap_z]
local s5 = _se[talk_action_gap_z]
local p5 = 2 * ttail(e(df_r), abs(`b5'/`s5'))
local n5 = e(N)
local r5 = e(r2)

file open fm using "output/tables/stata_tci_main.csv", write replace
file write fm "spec,outcome,beta,se,p_value,n_obs,r2" _n
file write fm "col1_sector_fe,fwd_drawdown_pct," %10.4f (`b1') "," %10.4f (`s1') "," %10.6f (`p1') ",`n1'," %8.4f (`r1') _n
file write fm "col2_issuer_yq_twoway,fwd_drawdown_pct," %10.4f (`b2') "," %10.4f (`s2') "," %10.6f (`p2') ",`n2'," %8.4f (`r2') _n
file write fm "col3_issuer_secyq_ctrl,fwd_drawdown_pct," %10.4f (`b3') "," %10.4f (`s3') "," %10.6f (`p3') ",`n3'," %8.4f (`r3') _n
file write fm "col4_high_gap_tail,fwd_drawdown_pct," %10.4f (`b4') "," %10.4f (`s4') "," %10.6f (`p4') ",`n4'," %8.4f (`r4') _n
file write fm "col5_abn_ret_bps,fwd_abn_ret_bps," %10.4f (`b5') "," %10.4f (`s5') "," %10.6f (`p5') ",`n5'," %8.4f (`r5') _n
file close fm

* Clean LaTeX table (avoiding unescaped Stata $ macro expansion)
local fb1 : display %6.2f `b1'
local fs1 : display %5.2f `s1'
local fb2 : display %6.2f `b2'
local fs2 : display %5.2f `s2'
local fb3 : display %6.2f `b3'
local fs3 : display %5.2f `s3'
local fb4 : display %6.2f `b4'
local fs4 : display %5.2f `s4'
local fb5 : display %6.1f `b5'
local fs5 : display %5.1f `s5'
file open ftex using "output/tables/tab_tci_main.tex", write replace
file write ftex "\begin{table}[htbp]" _n
file write ftex "\centering" _n
file write ftex "\caption{Decarbonization Talk--Action Gaps, Equity Drawdowns, and Abnormal Returns}" _n
file write ftex "\begin{tabular}{lccccc}" _n
file write ftex "\toprule" _n
file write ftex " & (1) Sector FE & (2) Two-Way FE & (3) Sec\(\times\)Qtr+Ctrl & (4) Tail Gap & (5) Abn. Ret (bps) \\" _n
file write ftex "\midrule" _n
file write ftex "Talk--Action Gap (\(Z\)) & `fb1' (`fs1') & `fb2' (`fs2') & `fb3' (`fs3') & -- & `fb5' (`fs5') \\" _n
file write ftex "High-Gap Indicator (>80th pct) & -- & -- & -- & `fb4' (`fs4') & -- \\" _n
file write ftex "Issuer \& Time FE & No & Yes & Yes & Yes & Yes \\" _n
file write ftex "Sector\(\times\)Quarter FE \& Controls & No & No & Yes & No & No \\" _n
file write ftex "Observations & `n1' & `n2' & `n3' & `n4' & `n5' \\" _n
file write ftex "\bottomrule" _n
file write ftex "\end{tabular}" _n
file write ftex "\end{table}" _n
file close ftex

* Staggered DiD Event-Time Study: EU CSRD Wave 1 (effective 2025q1) vs SEC reversal (2025q1/2026)
gen treat_eu = (csrd_wave == "EU_Wave1")
gen event_yq = yq(2025, 1)
gen rel_k = yq - event_yq
replace rel_k = -4 if rel_k < -4 & treat_eu == 1
replace rel_k = 3 if rel_k > 3 & treat_eu == 1

forvalues k = 4(-1)2 {
    gen d_m`k' = (treat_eu == 1 & rel_k == -`k')
}
forvalues k = 0/3 {
    gen d_p`k' = (treat_eu == 1 & rel_k == `k')
}

quietly regress talk_action_gap_z d_m4 d_m3 d_m2 d_p0 d_p1 d_p2 d_p3 i.issuer_idx i.yq, vce(cluster issuer_idx)
test d_m4 d_m3 d_m2
local pre_f = r(F)
local pre_p = r(p)

file open fdid using "output/tables/stata_did_event_study.csv", write replace
file write fdid "rel_k,beta,se,ci_low,ci_high,pre_trend_f,pre_trend_p" _n
foreach k in -4 -3 -2 -1 0 1 2 3 {
    if `k' == -1 {
        file write fdid "-1,0.0000,0.0000,0.0000,0.0000," %8.4f (`pre_f') "," %8.4f (`pre_p') _n
    }
    else {
        local vname = cond(`k' < 0, "d_m" + string(abs(`k')), "d_p" + string(`k'))
        local bk = _b[`vname']
        local sk = _se[`vname']
        local cl = `bk' - 1.96 * `sk'
        local ch = `bk' + 1.96 * `sk'
        file write fdid "`k'," %10.4f (`bk') "," %10.4f (`sk') "," %10.4f (`cl') "," %10.4f (`ch') "," %8.4f (`pre_f') "," %8.4f (`pre_p') _n
    }
}
file close fdid

di "=== Model 3 Stage 04 Complete | Two-Way FE beta = " %6.2f (`b2') "% | Pre-trend p = " %5.3f (`pre_p') " ==="
log close
