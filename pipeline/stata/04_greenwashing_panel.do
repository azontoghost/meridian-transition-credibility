* Model 3 Stage 04: Crash-Risk Panel, Two-Way Clustering, Staggered DiD & Jorda Local Projections (Stata 17 MP)
clear all
set more off
capture mkdir "output"
capture mkdir "output/tables"
capture mkdir "output/logs"
log using "output/logs/04_greenwashing_panel.log", replace text

import delimited using "data/tci_firm_panel.csv", clear varnames(1)
foreach v in fwd_drawdown_pct fwd_abn_ret_bps ncskew duvol es_5pct downside_beta ivol_pct talk_action_gap_z clean_tech_score log_assets leverage trailing_vol_pct high_gap_flag {
    capture destring `v', replace force
}

gen yq = yq(year, quarter)
format yq %tq
xtset issuer_idx yq

encode sector, gen(sec_id)
encode csrd_wave, gen(wave_id)
egen sec_yq = group(sec_id yq)

* Col 1: Pooled OLS with Sector FE (Drawdown)
quietly regress fwd_drawdown_pct talk_action_gap_z clean_tech_score i.sec_id, vce(cluster issuer_idx)
local b1 = _b[talk_action_gap_z]
local s1 = _se[talk_action_gap_z]
local p1 = 2 * ttail(e(df_r), abs(`b1'/`s1'))
local n1 = e(N)
local r1 = e(r2)

* Col 2: Issuer + Year-Quarter FE (Two-Way Clustered, Drawdown)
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

* Col 3: Issuer + Sector-by-Quarter FE + Financial Controls (Drawdown)
quietly regress fwd_drawdown_pct talk_action_gap_z clean_tech_score log_assets leverage trailing_vol_pct i.issuer_idx i.sec_yq, vce(cluster issuer_idx)
local b3 = _b[talk_action_gap_z]
local s3 = _se[talk_action_gap_z]
local p3 = 2 * ttail(e(df_r), abs(`b3'/`s3'))
local n3 = e(N)
local r3 = e(r2)

* Col 4: Crash Risk NCSKEW (Issuer + Year-Quarter FE, Two-Way Clustered)
quietly regress ncskew talk_action_gap_z clean_tech_score i.issuer_idx i.yq, vce(cluster issuer_idx)
local b4 = _b[talk_action_gap_z]
local v4_i = (_se[talk_action_gap_z])^2
local n4 = e(N)
local r4 = e(r2)
quietly regress ncskew talk_action_gap_z clean_tech_score i.issuer_idx i.yq, vce(cluster yq)
local v4_t = (_se[talk_action_gap_z])^2
quietly regress ncskew talk_action_gap_z clean_tech_score i.issuer_idx i.yq, vce(robust)
local v4_it = (_se[talk_action_gap_z])^2
local s4 = sqrt(max(1e-8, `v4_i' + `v4_t' - `v4_it'))
local p4 = 2 * normal(-abs(`b4'/`s4'))

* Col 5: Crash Risk DUVOL (Issuer + Year-Quarter FE)
quietly regress duvol talk_action_gap_z clean_tech_score i.issuer_idx i.yq, vce(cluster issuer_idx)
local b5 = _b[talk_action_gap_z]
local s5 = _se[talk_action_gap_z]
local p5 = 2 * ttail(e(df_r), abs(`b5'/`s5'))
local n5 = e(N)
local r5 = e(r2)

* Col 6: 5% Expected Shortfall & Forward Abnormal Returns
quietly regress es_5pct talk_action_gap_z clean_tech_score i.issuer_idx i.yq, vce(cluster issuer_idx)
local b6 = _b[talk_action_gap_z]
local s6 = _se[talk_action_gap_z]
local p6 = 2 * ttail(e(df_r), abs(`b6'/`s6'))
local n6 = e(N)
local r6 = e(r2)

quietly regress fwd_abn_ret_bps talk_action_gap_z clean_tech_score i.issuer_idx i.yq, vce(cluster issuer_idx)
local b7 = _b[talk_action_gap_z]
local s7 = _se[talk_action_gap_z]
local p7 = 2 * ttail(e(df_r), abs(`b7'/`s7'))
local n7 = e(N)
local r7 = e(r2)

file open fm using "output/tables/stata_tci_main.csv", write replace
file write fm "spec,outcome,beta,se,p_value,n_obs,r2" _n
file write fm "col1_sector_fe,fwd_drawdown_pct," %10.4f (`b1') "," %10.4f (`s1') "," %10.6f (`p1') ",`n1'," %8.4f (`r1') _n
file write fm "col2_issuer_yq_twoway,fwd_drawdown_pct," %10.4f (`b2') "," %10.4f (`s2') "," %10.6f (`p2') ",`n2'," %8.4f (`r2') _n
file write fm "col3_issuer_secyq_ctrl,fwd_drawdown_pct," %10.4f (`b3') "," %10.4f (`s3') "," %10.6f (`p3') ",`n3'," %8.4f (`r3') _n
file write fm "col4_ncskew_twoway,ncskew," %10.4f (`b4') "," %10.4f (`s4') "," %10.6f (`p4') ",`n4'," %8.4f (`r4') _n
file write fm "col5_duvol,duvol," %10.4f (`b5') "," %10.4f (`s5') "," %10.6f (`p5') ",`n5'," %8.4f (`r5') _n
file write fm "col6_es_5pct,es_5pct," %10.4f (`b6') "," %10.4f (`s6') "," %10.6f (`p6') ",`n6'," %8.4f (`r6') _n
file write fm "col7_abn_ret_bps,fwd_abn_ret_bps," %10.4f (`b7') "," %10.4f (`s7') "," %10.6f (`p7') ",`n7'," %8.4f (`r7') _n
file close fm

local fb1 : display %6.3f `b1'
local fs1 : display %5.3f `s1'
local fb2 : display %6.3f `b2'
local fs2 : display %5.3f `s2'
local fb3 : display %6.3f `b3'
local fs3 : display %5.3f `s3'
local fb4 : display %6.3f `b4'
local fs4 : display %5.3f `s4'
local fb5 : display %6.3f `b5'
local fs5 : display %5.3f `s5'
local fb6 : display %6.3f `b6'
local fs6 : display %5.3f `s6'
local fb7 : display %6.1f `b7'
local fs7 : display %5.1f `s7'

local fr1 : display %5.3f `r1'
local fr2 : display %5.3f `r2'
local fr3 : display %5.3f `r3'
local fr4 : display %5.3f `r4'
local fr5 : display %5.3f `r5'
local fr6 : display %5.3f `r6'

file open ftex using "output/tables/tab_tci_main.tex", write replace
file write ftex "\begin{table}[htbp]" _n
file write ftex "\centering" _n
file write ftex "\caption{Talk--Action Gaps, Left-Tail Crash Risk, and Equity Drawdowns}" _n
file write ftex "\setlength{\tabcolsep}{5pt}" _n
file write ftex "\resizebox{\textwidth}{!}{%" _n
file write ftex "\begin{tabular}{lcccccc}" _n
file write ftex "\toprule" _n
file write ftex " & (1) Drawdown & (2) Two-Way FE & (3) Sec\(\times\)Qtr+Ctrl & (4) NCSKEW & (5) DUVOL & (6) ES (5\%) \\" _n
file write ftex "\midrule" _n
file write ftex "Talk--Action Gap (\(Z\)) & `fb1' & `fb2' & `fb3' & `fb4' & `fb5' & `fb6' \\" _n
file write ftex " & (`fs1') & (`fs2') & (`fs3') & (`fs4') & (`fs5') & (`fs6') \\" _n
file write ftex "\addlinespace" _n
file write ftex "Issuer \& Time FE & No & Yes & Yes & Yes & Yes & Yes \\" _n
file write ftex "Sector\(\times\)Qtr \& Controls & No & No & Yes & No & No & No \\" _n
file write ftex "\(R^2\) & `fr1' & `fr2' & `fr3' & `fr4' & `fr5' & `fr6' \\" _n
file write ftex "Observations & `n1' & `n2' & `n3' & `n4' & `n5' & `n6' \\" _n
file write ftex "\bottomrule" _n
file write ftex "\end{tabular}%" _n
file write ftex "}" _n
file write ftex "\end{table}" _n
file close ftex

* Staggered DiD Event-Time Study: EU CSRD Wave 1 (2025q1)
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
        file write fdid "`k'," %10.4f (`bk') "," %10.4f (`sk') "," %10.4f (`bk' - 1.96 * `sk') "," %10.4f (`bk' + 1.96 * `sk') "," %8.4f (`pre_f') "," %8.4f (`pre_p') _n
    }
}
file close fdid

* Jorda (2005) Local Projections (h = 0..4 quarters)
file open flp using "output/tables/stata_local_projections.csv", write replace
file write flp "horizon,outcome,beta,se,ci_low,ci_high,n_obs" _n
forvalues h = 0/4 {
    quietly gen f`h'_dd = F`h'.fwd_drawdown_pct
    quietly regress f`h'_dd talk_action_gap_z clean_tech_score i.issuer_idx i.yq, vce(cluster issuer_idx)
    local bh = _b[talk_action_gap_z]
    local sh = _se[talk_action_gap_z]
    local nh = e(N)
    file write flp "`h',fwd_drawdown_pct," %10.4f (`bh') "," %10.4f (`sh') "," %10.4f (`bh' - 1.96 * `sh') "," %10.4f (`bh' + 1.96 * `sh') ",`nh'" _n

    quietly gen f`h'_nc = F`h'.ncskew
    quietly regress f`h'_nc talk_action_gap_z clean_tech_score i.issuer_idx i.yq, vce(cluster issuer_idx)
    local bnh = _b[talk_action_gap_z]
    local snh = _se[talk_action_gap_z]
    local nnh = e(N)
    file write flp "`h',ncskew," %10.4f (`bnh') "," %10.4f (`snh') "," %10.4f (`bnh' - 1.96 * `snh') "," %10.4f (`bnh' + 1.96 * `snh') ",`nnh'" _n
}
file close flp

di "=== Model 3 Stage 04 Complete | DD beta = " %6.3f (`b2') " | NCSKEW beta = " %6.3f (`b4') " | Pre-trend p = " %5.3f (`pre_p') " ==="
log close
