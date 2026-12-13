# Model 3 Stage 03: Quintile Portfolio Sorts & Empirical-Bayes Sector Shrinkage (R 4.5.2)
# Outputs:
#   - data/tci_firm_panel.csv (converted to data/tci_firm_panel.parquet)
#   - output/r_tci_summary.json

has_jsonlite <- requireNamespace("jsonlite", quietly = TRUE)
sibling_r_lib <- file.path(dirname(getwd()), "meridian-spatial-finance", ".r_lib")
if (!has_jsonlite && dir.exists(sibling_r_lib)) {
  .libPaths(c(sibling_r_lib, .libPaths()))
  has_jsonlite <- requireNamespace("jsonlite", quietly = TRUE)
}
if (!has_jsonlite) stop("jsonlite is required.")

df <- utils::read.csv("data/_m3_tci.csv", stringsAsFactors = FALSE)
df <- df[order(df$issuer_idx, df$yq_num), ]

# 1. Empirical-Bayes Sector Shrinkage on Talk-Action Gap
grand_mean <- mean(df$talk_action_gap, na.rm = TRUE)
sec_stats <- aggregate(talk_action_gap ~ sector, data = df, FUN = function(x) c(m = mean(x), v = stats::var(x), n = length(x)))
sec_df <- data.frame(
  sector = sec_stats$sector,
  raw_mean = sec_stats$talk_action_gap[, "m"],
  within_var = pmax(1e-4, sec_stats$talk_action_gap[, "v"]),
  n = sec_stats$talk_action_gap[, "n"],
  stringsAsFactors = FALSE
)
between_var <- max(1e-4, stats::var(sec_df$raw_mean, na.rm = TRUE))
sec_df$shrink_lambda <- between_var / (between_var + sec_df$within_var / sec_df$n)
sec_df$eb_gap_mean <- sec_df$shrink_lambda * sec_df$raw_mean + (1 - sec_df$shrink_lambda) * grand_mean

df <- merge(df, sec_df[, c("sector", "eb_gap_mean")], by = "sector", all.x = TRUE)
df$eb_tci_gap_adj <- round(df$talk_action_gap - 0.35 * (df$eb_gap_mean - grand_mean), 4)

# 2. Lagged Quintile Portfolio Sort (Long Credible Q1, Short Greenwashing Gap Q5)
yqs <- sort(unique(df$yq_num))
q1_ret <- numeric(length(yqs))
q5_ret <- numeric(length(yqs))
ls_spread <- numeric(length(yqs))
for (k in seq_along(yqs)) {
  sub <- df[df$yq_num == yqs[k], ]
  sub <- sub[order(sub$talk_action_gap_z), ]
  m <- max(4L, floor(nrow(sub) * 0.20))
  q1_ret[k] <- mean(sub$fwd_abn_ret_bps[1:m], na.rm = TRUE)
  q5_ret[k] <- mean(sub$fwd_abn_ret_bps[(nrow(sub) - m + 1):nrow(sub)], na.rm = TRUE)
  ls_spread[k] <- q1_ret[k] - q5_ret[k]
}

df$sector_num <- as.integer(factor(df$sector))
utils::write.csv(df, "data/tci_firm_panel.csv", row.names = FALSE)

issuer_rank <- aggregate(cbind(tci_score, talk_action_gap, green_capex_share, fwd_drawdown_pct) ~ ticker + company_name + sector, data = df, FUN = mean)
issuer_rank <- issuer_rank[order(-issuer_rank$talk_action_gap), ]

summary_obj <- list(
  n_rows = nrow(df),
  n_issuers = length(unique(df$ticker)),
  mean_ls_spread_bps_qtr = round(mean(ls_spread, na.rm = TRUE), 2),
  annualized_ls_spread_pct = round(mean(ls_spread, na.rm = TRUE) * 4.0 / 100.0, 2),
  ls_t_stat = round(mean(ls_spread, na.rm = TRUE) / (stats::sd(ls_spread, na.rm = TRUE) / sqrt(length(ls_spread))), 2),
  sector_eb = sec_df,
  issuer_ranking = issuer_rank
)
dir.create("output", showWarnings = FALSE, recursive = TRUE)
writeLines(jsonlite::toJSON(summary_obj, auto_unbox = TRUE, pretty = TRUE), "output/r_tci_summary.json")
cat(sprintf("[Model 3 Stage 03] Rows: %d | Q1-Q5 Credibility Spread: %.2f%% / yr (t=%.2f)\n",
            nrow(df), summary_obj$annualized_ls_spread_pct, summary_obj$ls_t_stat))
