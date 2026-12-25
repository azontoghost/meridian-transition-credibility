export interface IssuerRank {
  ticker: string;
  company_name: string;
  sector: string;
  jurisdiction: string;
  csrd_wave: string;
  tci_score: number;
  talk_rhetoric_score: number;
  realized_action_score: number;
  green_capex_verified: number;
  talk_action_gap: number;
  capex_to_assets: number | null;
  clean_tech_score: number;
  fwd_drawdown_pct: number | null;
  ncskew: number | null;
  duvol: number | null;
  es_5pct: number | null;
  fwd_abn_ret_bps: number | null;
}

export interface FactorEval {
  cost_bps: number;
  n_months: number;
  mean_ann_pct: number;
  capm_alpha_ann_pct: number;
  ff3_alpha_ann_pct: number;
  ff5m_alpha_ann_pct: number;
  ff5m_t_nw: number;
  boot_p_value: number;
  loadings: Record<string, number>;
}

export interface MonthlyPortPoint {
  ym: number;
  n_firms: number;
  ew_ls: number;
  vw_ls: number;
  turnover_two_sided: number;
  cum_ew_gross: number;
  cum_ew_net25: number;
  cum_vw_gross: number;
}

export interface DidPoint {
  rel_k: number;
  beta: number;
  se: number;
  ci_low: number;
  ci_high: number;
  pre_trend_f: number;
  pre_trend_p: number;
}

export interface LocalProjectionPoint {
  horizon: number;
  outcome: string;
  beta: number;
  se: number;
  ci_low: number;
  ci_high: number;
  n_obs: number;
}

export interface DmlEstimate {
  outcome: string;
  theta_dml: number;
  se_clustered: number;
  p_value: number;
  n_obs: number;
}

export interface HeterogeneityCate {
  subgroup: string;
  n_obs: number;
  dd_beta: number;
  dd_se: number;
  dd_p: number;
  ncskew_beta: number;
  ncskew_se: number;
  ncskew_p: number;
}

export interface EventCarPoint {
  tier: string;
  rel_day: number;
  mean: number;
  sem: number;
}

export interface MultiverseSpec {
  spec_id: number;
  rank: number;
  outcome?: string;
  rhetoric: string;
  action_proxy: string;
  shrinkage: string;
  weighting: string;
  fe_controls: string;
  beta: number;
  se: number;
  p_value: number;
  ci_low: number;
  ci_high: number;
  n_obs: number;
  r2: number;
}

export interface PlaceboTest {
  test_id: string;
  description: string;
  estimate: number;
  se_or_sd: number;
  p_value: number;
  n_obs: number;
}

export interface IssuerExcerpt {
  ticker: string;
  filing_date: string;
  form: string;
  fiscal_year: number;
  sec_filing_url: string;
  share_unbacked_aspiration: number;
  share_quantified_target: number;
  share_funded_action: number;
  share_negative_disclaimer: number;
  boilerplate_persistence: number;
  emissions_source: string;
  clean_tech_source: string;
  excerpt: string;
}

export interface IssuerHistoryRow {
  fiscal_year: number;
  talk_rhetoric_score: number;
  realized_action_score: number;
  green_capex_verified: number;
  clean_tech_score: number;
  fwd_drawdown_pct: number;
  ncskew: number;
}

export interface AuditPassage {
  audit_id: string;
  accession_number: string;
  sector: string;
  fiscal_year: number;
  talk_rhetoric_score: number;
  excerpt: string;
}

export interface TciBundle {
  generatedAt: string;
  version: string;
  author: {
    name: string;
    role: string;
    affiliation: string;
    email: string;
    orcid: string;
  };
  provenance: {
    stage01: {
      n_issuers_universe: number;
      n_issuers_with_filings: number;
      n_annual_filings: number;
      n_panel_rows: number;
      capex_coverage_share: number;
    };
    stage01b: {
      emissions_matched_share: number;
    };
    stage01c: {
      n_issuers_with_prices: number;
      n_monthly_rows: number;
    };
  };
  rTciSummary: {
    n_rows: number;
    n_issuers: number;
    mean_monthly_turnover: number;
    ew_gross: FactorEval;
    ew_net25: FactorEval;
    ew_net50: FactorEval;
    vw_gross: FactorEval;
    vw_net25: FactorEval;
    hc_double_sort: FactorEval;
    quintile_alphas: Array<FactorEval & { quintile: string }>;
    grs_test: { f_stat: number; p_value: number };
    fama_macbeth: { mean_slope_bps: number; se_bps: number; t_stat: number; n_months: number };
    fixest_fe_parity: { beta: number; se_twoway: number; ncskew_beta: number; n_obs: number };
    monthly_portfolio_series: MonthlyPortPoint[];
    issuer_ranking: IssuerRank[];
  };
  stataMain: Array<{
    spec: string;
    outcome: string;
    beta: number;
    se: number;
    p_value: number;
    n_obs: number;
    r2: number;
  }>;
  didEventStudy: DidPoint[];
  localProjections: LocalProjectionPoint[];
  dmlEstimates: DmlEstimate[];
  heterogeneityCates: HeterogeneityCate[];
  eventCarsSummary: EventCarPoint[];
  multiverse32: MultiverseSpec[];
  placeboTests: PlaceboTest[];
  placeboPermDraws: number[];
  issuerExcerpts: IssuerExcerpt[];
  issuerHistory: Record<string, IssuerHistoryRow[]>;
  auditPassages: AuditPassage[];
}
