# Model 3 Stage 03: FF5+Mom, Double Sorts, Fama-MacBeth, GRS, Sun-Abraham DiD & FE Parity (R 4.5.2)
user_r_lib <- "C:/Users/asuma/AppData/Local/R/win-library/4.5"
if (dir.exists(user_r_lib)) {
  .libPaths(c(user_r_lib, .libPaths()))
}

suppressPackageStartupMessages({
  library(dplyr)
  library(sandwich)
  library(boot)
  library(fixest)
  library(jsonlite)
})

panel <- utils::read.csv("data/_m3_panel.csv", stringsAsFactors = FALSE)
ann <- utils::read.csv("data/_m3_ann.csv", stringsAsFactors = FALSE)
mret <- utils::read.csv("data/_m3_mret.csv", stringsAsFactors = FALSE, check.names = FALSE)
ffm <- utils::read.csv("data/_m3_ffm.csv", stringsAsFactors = FALSE, check.names = FALSE)

panel <- panel[order(panel$issuer_idx, panel$yq_num), ]
panel$sector_num <- as.integer(factor(panel$sector))

# 1. Empirical-Bayes Sector Shrinkage (firm-level)
firm_means <- aggregate(talk_action_gap ~ ticker + sector, data = ann, FUN = mean, na.rm = TRUE)
grand_mean <- mean(firm_means$talk_action_gap, na.rm = TRUE)
sec_raw <- aggregate(talk_action_gap ~ sector, data = firm_means, FUN = function(x) c(m = mean(x), v = stats::var(x), n = length(x)))
sec_df <- data.frame(
  sector = sec_raw$sector,
  raw_mean = round(sec_raw$talk_action_gap[, "m"], 4),
  within_var = round(pmax(1e-4, ifelse(is.na(sec_raw$talk_action_gap[, "v"]), 0.01, sec_raw$talk_action_gap[, "v"])), 4),
  n_firms = as.integer(sec_raw$talk_action_gap[, "n"]),
  stringsAsFactors = FALSE
)
between_var <- max(1e-4, stats::var(sec_df$raw_mean, na.rm = TRUE))
sec_df$shrink_lambda <- round(between_var / (between_var + sec_df$within_var / sec_df$n_firms), 4)
sec_df$eb_gap_mean <- round(sec_df$shrink_lambda * sec_df$raw_mean + (1 - sec_df$shrink_lambda) * grand_mean, 4)

# 2. Strictly lagged monthly quintile portfolios + Double Sorts + Fama-MacBeth
ann$avail_ym <- as.integer(format(as.Date(ann$filing_date) + 32, "%Y%m"))
ann_clean <- ann[!is.na(ann$talk_action_gap_z), c("ticker", "avail_ym", "talk_action_gap_z", "eb_tci_gap_adj_z", "log_assets", "sector")]
ann_clean <- ann_clean[order(ann_clean$ticker, ann_clean$avail_ym), ]
high_carbon_sectors <- c("Energy Infrastructure", "Utilities", "Steel & Metals", "Cement & Materials")

mret <- mret[!is.na(mret$excess_ret), ]
yms <- sort(unique(mret$ym))

port_rows <- list()
fmb_slopes <- numeric(0)
prev_q1 <- character(0)
prev_q5 <- character(0)

for (k in seq_along(yms)) {
  ym_k <- yms[k]
  sub_m <- mret[mret$ym == ym_k, ]
  avail_f <- ann_clean[ann_clean$avail_ym <= ym_k, ]
  if (nrow(avail_f) == 0) next
  avail_f <- avail_f[!duplicated(avail_f$ticker, fromLast = TRUE), ]

  merged <- merge(sub_m, avail_f[, c("ticker", "talk_action_gap_z", "eb_tci_gap_adj_z", "log_assets")], by = "ticker")
  if (nrow(merged) < 25) next
  merged <- merged[order(merged$talk_action_gap_z), ]
  m_leg <- max(5L, floor(nrow(merged) * 0.20))

  q1_df <- merged[1:m_leg, ]
  q5_df <- merged[(nrow(merged) - m_leg + 1):nrow(merged), ]

  ew_q1 <- mean(q1_df$excess_ret, na.rm = TRUE)
  ew_q5 <- mean(q5_df$excess_ret, na.rm = TRUE)

  w1 <- exp(pmin(25, pmax(15, ifelse(is.na(q1_df$log_assets), 22, q1_df$log_assets))))
  w5 <- exp(pmin(25, pmax(15, ifelse(is.na(q5_df$log_assets), 22, q5_df$log_assets))))
  vw_q1 <- stats::weighted.mean(q1_df$excess_ret, w1, na.rm = TRUE)
  vw_q5 <- stats::weighted.mean(q5_df$excess_ret, w5, na.rm = TRUE)

  to_q1 <- if (length(prev_q1) == 0) 0 else mean(!(q1_df$ticker %in% prev_q1))
  to_q5 <- if (length(prev_q5) == 0) 0 else mean(!(q5_df$ticker %in% prev_q5))
  prev_q1 <- q1_df$ticker
  prev_q5 <- q5_df$ticker

  qs <- dplyr::ntile(merged$talk_action_gap_z, 5)
  q_means <- sapply(1:5, function(q) mean(merged$excess_ret[qs == q], na.rm = TRUE))

  # 2x3 Double sort: High-carbon vs Other x Terciles of Gap
  hc_flag <- merged$sector %in% high_carbon_sectors
  hc_sub <- merged[hc_flag, ]
  ds_hc_ls <- if (nrow(hc_sub) >= 12) {
    t_hc <- dplyr::ntile(hc_sub$talk_action_gap_z, 3)
    mean(hc_sub$excess_ret[t_hc == 1], na.rm = TRUE) - mean(hc_sub$excess_ret[t_hc == 3], na.rm = TRUE)
  } else NA_real_

  # Cross-sectional Fama-MacBeth slope
  if (sum(!is.na(merged$log_assets)) >= 15) {
    fmb_fit <- stats::lm(I(excess_ret * 10000) ~ talk_action_gap_z + log_assets, data = merged)
    fmb_slopes <- c(fmb_slopes, unname(stats::coef(fmb_fit)["talk_action_gap_z"]))
  }

  port_rows[[length(port_rows) + 1]] <- data.frame(
    ym = ym_k, n_firms = nrow(merged),
    ew_q1 = q_means[1], ew_q2 = q_means[2], ew_q3 = q_means[3], ew_q4 = q_means[4], ew_q5 = q_means[5],
    ew_ls = ew_q1 - ew_q5, vw_ls = vw_q1 - vw_q5, ds_hc_ls = ds_hc_ls,
    turnover_two_sided = to_q1 + to_q5
  )
}

port_df <- dplyr::bind_rows(port_rows)
port_df <- merge(port_df, ffm, by = "ym", all.x = TRUE)
port_df <- port_df[order(port_df$ym), ]

eval_factor_model <- function(ret_vec, df_f, cost_bps = 0, to_vec = rep(0, length(ret_vec))) {
  net_ret <- ret_vec - (cost_bps / 10000.0) * to_vec
  tmp <- data.frame(y = net_ret * 100.0, mkt = df_f$`Mkt-RF` * 100.0, smb = df_f$SMB * 100.0, hml = df_f$HML * 100.0, rmw = df_f$RMW * 100.0, cma = df_f$CMA * 100.0, mom = df_f$Mom * 100.0)
  tmp <- tmp[stats::complete.cases(tmp), ]
  fit_capm <- stats::lm(y ~ mkt, data = tmp)
  fit_ff3 <- stats::lm(y ~ mkt + smb + hml, data = tmp)
  fit_ff5m <- stats::lm(y ~ mkt + smb + hml + rmw + cma + mom, data = tmp)
  nw_se <- sqrt(diag(sandwich::NeweyWest(fit_ff5m, lag = 4, prewhite = FALSE)))[1]
  alpha_m <- unname(stats::coef(fit_ff5m)[1])
  tsb <- boot::tsboot(tmp$y, statistic = function(x) mean(x), R = 499, l = 4, sim = "fixed")
  boot_p <- mean(abs(tsb$t - mean(tsb$t)) >= abs(mean(tmp$y)))
  list(
    cost_bps = cost_bps, n_months = nrow(tmp),
    mean_ann_pct = round(mean(tmp$y) * 12.0, 3),
    capm_alpha_ann_pct = round(unname(stats::coef(fit_capm)[1]) * 12.0, 3),
    ff3_alpha_ann_pct = round(unname(stats::coef(fit_ff3)[1]) * 12.0, 3),
    ff5m_alpha_ann_pct = round(alpha_m * 12.0, 3),
    ff5m_t_nw = round(unname(alpha_m / nw_se), 3),
    boot_p_value = round(boot_p, 4),
    loadings = as.list(round(stats::coef(fit_ff5m)[-1], 4))
  )
}

ew_gross <- eval_factor_model(port_df$ew_ls, port_df, 0, port_df$turnover_two_sided)
ew_net25 <- eval_factor_model(port_df$ew_ls, port_df, 25, port_df$turnover_two_sided)
ew_net50 <- eval_factor_model(port_df$ew_ls, port_df, 50, port_df$turnover_two_sided)
vw_gross <- eval_factor_model(port_df$vw_ls, port_df, 0, port_df$turnover_two_sided)
vw_net25 <- eval_factor_model(port_df$vw_ls, port_df, 25, port_df$turnover_two_sided)
hc_double_sort <- eval_factor_model(port_df$ds_hc_ls, port_df, 0, port_df$turnover_two_sided)

q_alphas <- lapply(1:5, function(q) {
  res <- eval_factor_model(port_df[[paste0("ew_q", q)]], port_df, 0)
  res$quintile <- paste0("Q", q)
  res
})

# GRS F-test across Q1..Q5 excess returns
grs_df <- port_df[stats::complete.cases(port_df[, c("ew_q1","ew_q2","ew_q3","ew_q4","ew_q5","Mkt-RF","SMB","HML","RMW","CMA","Mom")]), ]
T_obs <- nrow(grs_df); N_p <- 5; K_f <- 6
R_mat <- as.matrix(grs_df[, c("ew_q1","ew_q2","ew_q3","ew_q4","ew_q5")]) * 100
F_mat <- as.matrix(grs_df[, c("Mkt-RF","SMB","HML","RMW","CMA","Mom")]) * 100
fit_mv <- stats::lm(R_mat ~ F_mat)
alphas_vec <- stats::coef(fit_mv)[1, ]
Sigma_e <- crossprod(stats::resid(fit_mv)) / (T_obs - K_f - 1)
mu_f <- colMeans(F_mat)
Omega_f <- stats::cov(F_mat) * (T_obs - 1) / T_obs
grs_f <- as.numeric(((T_obs - N_p - K_f) / N_p) * (t(alphas_vec) %*% solve(Sigma_e) %*% alphas_vec) / (1 + t(mu_f) %*% solve(Omega_f) %*% mu_f))
grs_p <- stats::pf(grs_f, N_p, T_obs - N_p - K_f, lower.tail = FALSE)

# Fama-MacBeth summary
fmb_mean_bps <- mean(fmb_slopes, na.rm = TRUE)
fmb_se <- stats::sd(fmb_slopes, na.rm = TRUE) / sqrt(length(fmb_slopes))
fmb_t <- fmb_mean_bps / fmb_se

# 3. Sun-Abraham (2021) Staggered DiD via fixest::sunab (UK_TCFD 2022q2=13, EU_Wave1 2025q1=25)
panel$t_idx <- (panel$year - 2019) * 4 + panel$quarter
panel$cohort_t <- ifelse(panel$csrd_wave == "UK_TCFD", 14, ifelse(panel$csrd_wave == "EU_Wave1", 25, 10000))
sunab_fit <- fixest::feols(talk_action_gap_z ~ sunab(cohort_t, t_idx) | issuer_idx + t_idx, data = panel, cluster = ~ issuer_idx)
sunab_tbl <- as.data.frame(summary(sunab_fit)$coeftable)
sunab_tbl$term <- rownames(sunab_tbl)
dir.create("output/tables", showWarnings = FALSE, recursive = TRUE)
utils::write.csv(sunab_tbl, "output/tables/r_sunab_did.csv", row.names = FALSE)

# 4. Fixest two-way clustered parity checks (Drawdown & NCSKEW)
fe_dd <- fixest::feols(fwd_drawdown_pct ~ talk_action_gap_z + clean_tech_score | issuer_idx + yq_num, data = panel, cluster = ~ issuer_idx + yq_num)
fe_nc <- fixest::feols(ncskew ~ talk_action_gap_z + clean_tech_score | issuer_idx + yq_num, data = panel, cluster = ~ issuer_idx + yq_num)

write.csv(panel, "data/tci_firm_panel.csv", row.names = FALSE, na = "")

issuer_rank <- aggregate(
  cbind(tci_score, talk_rhetoric_score, realized_action_score, green_capex_verified, talk_action_gap, capex_to_assets, clean_tech_score, fwd_drawdown_pct, ncskew, duvol, es_5pct, fwd_abn_ret_bps) ~
    ticker + company_name + sector + jurisdiction + csrd_wave,
  data = panel, FUN = function(x) mean(x, na.rm = TRUE), na.action = na.pass
)
issuer_rank <- issuer_rank[order(-issuer_rank$talk_action_gap), ]

port_df$cum_ew_gross <- round(cumprod(1 + port_df$ew_ls) - 1, 4)
port_df$cum_ew_net25 <- round(cumprod(1 + port_df$ew_ls - 0.0025 * port_df$turnover_two_sided) - 1, 4)
port_df$cum_vw_gross <- round(cumprod(1 + port_df$vw_ls) - 1, 4)

summary_obj <- list(
  n_rows = nrow(panel),
  n_issuers = length(unique(panel$ticker)),
  mean_monthly_turnover = round(mean(port_df$turnover_two_sided, na.rm = TRUE), 4),
  ew_gross = ew_gross, ew_net25 = ew_net25, ew_net50 = ew_net50,
  vw_gross = vw_gross, vw_net25 = vw_net25, hc_double_sort = hc_double_sort,
  quintile_alphas = q_alphas,
  grs_test = list(f_stat = round(grs_f, 4), p_value = round(grs_p, 4)),
  fama_macbeth = list(mean_slope_bps = round(fmb_mean_bps, 2), se_bps = round(fmb_se, 2), t_stat = round(fmb_t, 3), n_months = length(fmb_slopes)),
  fixest_fe_parity = list(
    beta = round(unname(stats::coef(fe_dd)["talk_action_gap_z"]), 4),
    se_twoway = round(unname(fixest::se(fe_dd)["talk_action_gap_z"]), 4),
    ncskew_beta = round(unname(stats::coef(fe_nc)["talk_action_gap_z"]), 4),
    n_obs = fe_dd$nobs
  ),
  monthly_portfolio_series = port_df[, c("ym", "n_firms", "ew_ls", "vw_ls", "turnover_two_sided", "cum_ew_gross", "cum_ew_net25", "cum_vw_gross")],
  sector_eb = sec_df,
  issuer_ranking = issuer_rank
)

writeLines(jsonlite::toJSON(summary_obj, auto_unbox = TRUE, pretty = TRUE, na = "null"), "output/r_tci_summary.json")
cat(sprintf(
  "[Model 3 Stage 03] Firms: %d | EW Net25 FF5+Mom: %.2f%%/yr | GRS p=%.3f | FMB t=%.2f | fixest dd=%.3f, ncskew=%.3f\n",
  summary_obj$n_issuers, ew_net25$ff5m_alpha_ann_pct, grs_p, fmb_t, summary_obj$fixest_fe_parity$beta, summary_obj$fixest_fe_parity$ncskew_beta
))
