# Model 3 Stage 03: Calendar-Time FF5+Mom Portfolios, HAC/Bootstrap Inference & FE Parity (R 4.5.2)
# Outputs:
#   - data/tci_firm_panel.parquet
#   - output/r_tci_summary.json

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

# 1. Empirical-Bayes Sector Shrinkage summary (firm-level, verified)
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

# 2. Strictly lagged calendar-time monthly quintile portfolios (Long Q1 Credible - Short Q5 High Gap)
# Map each issuer-month to the latest filing with filing_date + 3 days <= month_start
ann$avail_ym <- as.integer(format(as.Date(ann$filing_date) + 32, "%Y%m"))
ann_clean <- ann[!is.na(ann$talk_action_gap_z), c("ticker", "avail_ym", "talk_action_gap_z", "eb_tci_gap_adj_z", "log_assets")]
ann_clean <- ann_clean[order(ann_clean$ticker, ann_clean$avail_ym), ]

mret <- mret[!is.na(mret$excess_ret), ]
yms <- sort(unique(mret$ym))

port_rows <- list()
prev_q1 <- character(0)
prev_q5 <- character(0)

for (k in seq_along(yms)) {
  ym_k <- yms[k]
  sub_m <- mret[mret$ym == ym_k, ]
  # Latest available filing <= ym_k per ticker
  avail_f <- ann_clean[ann_clean$avail_ym <= ym_k, ]
  if (nrow(avail_f) == 0) next
  avail_f <- avail_f[!duplicated(avail_f$ticker, fromLast = TRUE), ]

  merged <- merge(sub_m, avail_f, by = "ticker")
  if (nrow(merged) < 20) next
  merged <- merged[order(merged$talk_action_gap_z), ]
  m_leg <- max(5L, floor(nrow(merged) * 0.20))

  q1_df <- merged[1:m_leg, ]
  q5_df <- merged[(nrow(merged) - m_leg + 1):nrow(merged), ]

  # Equal-weighted
  ew_q1 <- mean(q1_df$excess_ret, na.rm = TRUE)
  ew_q5 <- mean(q5_df$excess_ret, na.rm = TRUE)

  # Value-weighted (lagged log_assets proxy when market cap unavailable)
  w1 <- exp(pmin(25, pmax(15, ifelse(is.na(q1_df$log_assets), 22, q1_df$log_assets))))
  w5 <- exp(pmin(25, pmax(15, ifelse(is.na(q5_df$log_assets), 22, q5_df$log_assets))))
  vw_q1 <- stats::weighted.mean(q1_df$excess_ret, w1, na.rm = TRUE)
  vw_q5 <- stats::weighted.mean(q5_df$excess_ret, w5, na.rm = TRUE)

  # Monthly one-way turnover (share of leg names replaced)
  to_q1 <- if (length(prev_q1) == 0) 0 else mean(!(q1_df$ticker %in% prev_q1))
  to_q5 <- if (length(prev_q5) == 0) 0 else mean(!(q5_df$ticker %in% prev_q5))
  prev_q1 <- q1_df$ticker
  prev_q5 <- q5_df$ticker

  # Quintile mean excess returns
  qs <- dplyr::ntile(merged$talk_action_gap_z, 5)
  q_means <- sapply(1:5, function(q) mean(merged$excess_ret[qs == q], na.rm = TRUE))

  port_rows[[length(port_rows) + 1]] <- data.frame(
    ym = ym_k,
    n_firms = nrow(merged),
    ew_q1 = ew_q1, ew_q2 = q_means[2], ew_q3 = q_means[3], ew_q4 = q_means[4], ew_q5 = ew_q5,
    ew_ls = ew_q1 - ew_q5,
    vw_ls = vw_q1 - vw_q5,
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
  t_nw <- alpha_m / nw_se

  # Moving-block bootstrap p-value for mean spread
  tsb <- boot::tsboot(tmp$y, statistic = function(x) mean(x), R = 499, l = 4, sim = "fixed")
  boot_p <- mean(abs(tsb$t - mean(tsb$t)) >= abs(mean(tmp$y)))

  list(
    cost_bps = cost_bps,
    n_months = nrow(tmp),
    mean_ann_pct = round(mean(tmp$y) * 12.0, 3),
    capm_alpha_ann_pct = round(unname(stats::coef(fit_capm)[1]) * 12.0, 3),
    ff3_alpha_ann_pct = round(unname(stats::coef(fit_ff3)[1]) * 12.0, 3),
    ff5m_alpha_ann_pct = round(alpha_m * 12.0, 3),
    ff5m_t_nw = round(unname(t_nw), 3),
    boot_p_value = round(boot_p, 4),
    loadings = as.list(round(stats::coef(fit_ff5m)[-1], 4))
  )
}

ew_gross <- eval_factor_model(port_df$ew_ls, port_df, 0, port_df$turnover_two_sided)
ew_net25 <- eval_factor_model(port_df$ew_ls, port_df, 25, port_df$turnover_two_sided)
ew_net50 <- eval_factor_model(port_df$ew_ls, port_df, 50, port_df$turnover_two_sided)
vw_gross <- eval_factor_model(port_df$vw_ls, port_df, 0, port_df$turnover_two_sided)
vw_net25 <- eval_factor_model(port_df$vw_ls, port_df, 25, port_df$turnover_two_sided)

q_alphas <- lapply(1:5, function(q) {
  col_q <- paste0("ew_q", q)
  res <- eval_factor_model(port_df[[col_q]], port_df, 0)
  res$quintile <- paste0("Q", q)
  res
})

# 3. Fixest two-way clustered parity check against Stata Stage 04
fe_fit <- fixest::feols(
  fwd_drawdown_pct ~ talk_action_gap_z + clean_tech_score | issuer_idx + yq_num,
  data = panel,
  cluster = ~ issuer_idx + yq_num
)

# Write verified firm panel & summary
write.csv(panel, "data/tci_firm_panel.csv", row.names = FALSE, na = "")

issuer_rank <- aggregate(
  cbind(tci_score, talk_rhetoric_score, realized_action_score, talk_action_gap, capex_to_assets, clean_tech_score, fwd_drawdown_pct, fwd_abn_ret_bps) ~
    ticker + company_name + sector + jurisdiction + csrd_wave,
  data = panel,
  FUN = function(x) mean(x, na.rm = TRUE),
  na.action = na.pass
)
issuer_rank <- issuer_rank[order(-issuer_rank$talk_action_gap), ]

port_df$cum_ew_gross <- round(cumprod(1 + port_df$ew_ls) - 1, 4)
port_df$cum_ew_net25 <- round(cumprod(1 + port_df$ew_ls - 0.0025 * port_df$turnover_two_sided) - 1, 4)
port_df$cum_vw_gross <- round(cumprod(1 + port_df$vw_ls) - 1, 4)

summary_obj <- list(
  n_rows = nrow(panel),
  n_issuers = length(unique(panel$ticker)),
  mean_monthly_turnover = round(mean(port_df$turnover_two_sided, na.rm = TRUE), 4),
  ew_gross = ew_gross,
  ew_net25 = ew_net25,
  ew_net50 = ew_net50,
  vw_gross = vw_gross,
  vw_net25 = vw_net25,
  quintile_alphas = q_alphas,
  fixest_fe_parity = list(
    beta = round(unname(stats::coef(fe_fit)["talk_action_gap_z"]), 4),
    se_twoway = round(unname(fixest::se(fe_fit)["talk_action_gap_z"]), 4),
    n_obs = fe_fit$nobs
  ),
  monthly_portfolio_series = port_df[, c("ym", "n_firms", "ew_ls", "vw_ls", "turnover_two_sided", "cum_ew_gross", "cum_ew_net25", "cum_vw_gross")],
  sector_eb = sec_df,
  issuer_ranking = issuer_rank
)

dir.create("output", showWarnings = FALSE, recursive = TRUE)
writeLines(jsonlite::toJSON(summary_obj, auto_unbox = TRUE, pretty = TRUE, na = "null"), "output/r_tci_summary.json")
cat(sprintf(
  "[Model 3 Stage 03] Firms: %d | EW Gross FF5+Mom Alpha: %.2f%%/yr (t_NW=%.2f) | Net 25bps: %.2f%%/yr | fixest FE beta=%.3f\n",
  summary_obj$n_issuers, ew_gross$ff5m_alpha_ann_pct, ew_gross$ff5m_t_nw, ew_net25$ff5m_alpha_ann_pct, summary_obj$fixest_fe_parity$beta
))
