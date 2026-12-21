import { ChangeEvent, useEffect, useMemo, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  Activity,
  BarChart3,
  BookOpen,
  Copy,
  FileText,
  Layers,
  Search,
  ShieldCheck,
  TrendingUp,
  Upload,
} from 'lucide-react';
import type { IssuerRank, TciBundle } from './types';

type TabId = 'overview' | 'issuers' | 'events' | 'portfolios' | 'multiverse' | 'methodology';

const TABS: Array<{ id: TabId; label: string }> = [
  { id: 'overview', label: 'Overview & Frontier' },
  { id: 'issuers', label: 'Issuer Evidence' },
  { id: 'events', label: 'Event Studies & DiD' },
  { id: 'portfolios', label: 'Factor Portfolios' },
  { id: 'multiverse', label: '32-Spec Multiverse' },
  { id: 'methodology', label: 'Methodology & Citation' },
];

export default function App() {
  const [bundle, setBundle] = useState<TciBundle | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [activeTab, setActiveTab] = useState<TabId>('overview');
  const [sectorFilter, setSectorFilter] = useState<string>('ALL');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [selectedTicker, setSelectedTicker] = useState<string | null>(null);
  const [costBps, setCostBps] = useState<number>(25);
  const [mvFilter, setMvFilter] = useState<string>('ALL');
  const [copiedBib, setCopiedBib] = useState<boolean>(false);

  useEffect(() => {
    const base = import.meta.env.BASE_URL || './';
    fetch(`${base}data/tci_bundle.json`)
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((d: TciBundle) => {
        setBundle(d);
        if (d.rTciSummary.issuer_ranking.length > 0) {
          setSelectedTicker(d.rTciSummary.issuer_ranking[0].ticker);
        }
        setLoading(false);
      })
      .catch((err) => {
        setLoadError(err instanceof Error ? err.message : 'Unable to load summary bundle');
        setLoading(false);
      });
  }, []);

  const handleUploadBundle = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      try {
        const parsed = JSON.parse(String(reader.result)) as TciBundle;
        setBundle(parsed);
        setLoadError(null);
      } catch {
        setLoadError('Uploaded file is not valid JSON.');
      }
    };
    reader.readAsText(file);
  };

  const sectors = useMemo(() => {
    if (!bundle) return ['ALL'];
    const set = new Set(bundle.rTciSummary.issuer_ranking.map((r) => r.sector));
    return ['ALL', ...Array.from(set).sort()];
  }, [bundle]);

  const filteredIssuers = useMemo(() => {
    if (!bundle) return [];
    const q = searchQuery.trim().toLowerCase();
    return bundle.rTciSummary.issuer_ranking.filter((r) => {
      const okSec = sectorFilter === 'ALL' || r.sector === sectorFilter;
      const okQ =
        !q ||
        r.ticker.toLowerCase().includes(q) ||
        r.company_name.toLowerCase().includes(q) ||
        r.sector.toLowerCase().includes(q);
      return okSec && okQ;
    });
  }, [bundle, sectorFilter, searchQuery]);

  const selectedIssuer: IssuerRank | null = useMemo(() => {
    if (!bundle || !selectedTicker) return null;
    return bundle.rTciSummary.issuer_ranking.find((r) => r.ticker === selectedTicker) ?? null;
  }, [bundle, selectedTicker]);

  const selectedExcerpt = useMemo(() => {
    if (!bundle || !selectedTicker) return null;
    return bundle.issuerExcerpts.find((x) => x.ticker === selectedTicker) ?? null;
  }, [bundle, selectedTicker]);

  const dynamicNetSeries = useMemo(() => {
    if (!bundle) return [];
    let cumDyn = 1.0;
    return bundle.rTciSummary.monthly_portfolio_series.map((pt) => {
      const netR = pt.ew_ls - (costBps / 10000) * pt.turnover_two_sided;
      cumDyn *= 1 + netR;
      return {
        ym: String(pt.ym),
        grossPct: Number((pt.cum_ew_gross * 100).toFixed(2)),
        netDynPct: Number(((cumDyn - 1) * 100).toFixed(2)),
        vwGrossPct: Number((pt.cum_vw_gross * 100).toFixed(2)),
      };
    });
  }, [bundle, costBps]);

  const carPivot = useMemo(() => {
    if (!bundle) return [];
    const byDay = new Map<number, { rel_day: number; credible?: number; highGap?: number }>();
    for (const row of bundle.eventCarsSummary) {
      const cur = byDay.get(row.rel_day) ?? { rel_day: row.rel_day };
      if (row.tier.startsWith('Credible')) cur.credible = Number(row.mean.toFixed(3));
      if (row.tier.startsWith('High-Gap')) cur.highGap = Number(row.mean.toFixed(3));
      byDay.set(row.rel_day, cur);
    }
    return Array.from(byDay.values()).sort((a, b) => a.rel_day - b.rel_day);
  }, [bundle]);

  const filteredMultiverse = useMemo(() => {
    if (!bundle) return [];
    if (mvFilter === 'ALL') return bundle.multiverse32;
    if (mvFilter === 'SIG') return bundle.multiverse32.filter((m) => m.p_value < 0.05);
    if (mvFilter === 'SECYQ') return bundle.multiverse32.filter((m) => m.fe_controls === 'secyq_ctrl');
    return bundle.multiverse32.filter((m) => m.shrinkage === 'eb_shrunk');
  }, [bundle, mvFilter]);

  const bibtexText = `@software{sarkodie_2026_meridian_tci,
  author       = {Sarkodie, Samuel Asumadu},
  title        = {Meridian Transition Credibility: Talk--Action Gaps in Corporate Decarbonization},
  year         = {2026},
  version      = {2.0.0},
  orcid        = {0000-0001-5035-5983},
  email        = {asumadusarkodiesamuel@yahoo.com}
}`;

  const copyBibtex = () => {
    navigator.clipboard.writeText(bibtexText);
    setCopiedBib(true);
    setTimeout(() => setCopiedBib(false), 1800);
  };

  return (
    <div style={{ maxWidth: 1180, margin: '0 auto', padding: '24px 20px 48px' }}>
      <header style={{ borderBottom: '2px solid #9f1d35', paddingBottom: 14, marginBottom: 18 }}>
        <div style={{ fontSize: 11, fontWeight: 700, color: '#8c6b2a', letterSpacing: '0.08em' }}>
          MERIDIAN TRANSITION CREDIBILITY · MODEL #3 RESEARCH WORKBENCH
        </div>
        <h1 style={{ margin: '6px 0 4px', fontSize: 24, lineHeight: 1.25 }}>
          Talk–Action Gaps in Corporate Decarbonization &amp; Equity Drawdown Risk
        </h1>
        <div style={{ fontSize: 13, color: '#4a4640', display: 'flex', flexWrap: 'wrap', gap: 12 }}>
          <span>Samuel Asumadu Sarkodie · Independent Researcher</span>
          <a href="mailto:asumadusarkodiesamuel@yahoo.com" style={{ color: '#1d4ed8' }}>
            asumadusarkodiesamuel@yahoo.com
          </a>
          <a
            href="https://orcid.org/0000-0001-5035-5983"
            target="_blank"
            rel="noreferrer"
            style={{ color: '#0f766e' }}
          >
            ORCID: 0000-0001-5035-5983
          </a>
        </div>
      </header>

      <nav
        role="tablist"
        aria-label="Explorer sections"
        style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginBottom: 20 }}
      >
        {TABS.map((t) => {
          const active = activeTab === t.id;
          return (
            <button
              key={t.id}
              role="tab"
              aria-selected={active}
              onClick={() => setActiveTab(t.id)}
              style={{
                padding: '8px 14px',
                borderRadius: 6,
                border: active ? '1px solid #9f1d35' : '1px solid #d8d1c5',
                background: active ? '#9f1d35' : '#ffffff',
                color: active ? '#ffffff' : '#1e293b',
                fontWeight: active ? 700 : 500,
                fontSize: 13,
                cursor: 'pointer',
              }}
            >
              {t.label}
            </button>
          );
        })}
      </nav>

      {loading && (
        <div style={{ padding: 24, background: '#fff', border: '1px solid #d8d1c5', borderRadius: 6 }}>
          Loading verified empirical bundle...
        </div>
      )}

      {!loading && !bundle && (
        <div style={{ padding: 24, background: '#fff', border: '1px solid #d8d1c5', borderRadius: 6 }}>
          <p style={{ marginTop: 0 }}>
            <strong>Summary bundle unavailable</strong> ({loadError ?? 'not found'}). Run the pipeline locally or upload a
            generated summary JSON file below to inspect results.
          </p>
          <label
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 8,
              padding: '8px 14px',
              background: '#0f766e',
              color: '#fff',
              borderRadius: 6,
              cursor: 'pointer',
              fontSize: 13,
            }}
          >
            <Upload size={15} /> Upload Summary JSON
            <input type="file" accept="application/json" onChange={handleUploadBundle} style={{ display: 'none' }} />
          </label>
        </div>
      )}

      {bundle && activeTab === 'overview' && (
        <div style={{ display: 'grid', gap: 18 }}>
          <section style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(200px,1fr))', gap: 12 }}>
            <div style={cardStyle}>
              <div style={kpiLabel}>Verified Issuers</div>
              <div style={kpiVal}>{bundle.rTciSummary.n_issuers} Global Firms</div>
              <div style={kpiSub}>{bundle.provenance.stage01.n_annual_filings} annual SEC filings</div>
            </div>
            <div style={cardStyle}>
              <div style={kpiLabel}>FF5+Mom Net Alpha (25 bps)</div>
              <div style={{ ...kpiVal, color: '#0f766e' }}>
                {bundle.rTciSummary.ew_net25.ff5m_alpha_ann_pct >= 0 ? '+' : ''}
                {bundle.rTciSummary.ew_net25.ff5m_alpha_ann_pct.toFixed(2)}%/yr
              </div>
              <div style={kpiSub}>
                Gross {bundle.rTciSummary.ew_gross.ff5m_alpha_ann_pct.toFixed(2)}% (t_NW ={' '}
                {bundle.rTciSummary.ew_gross.ff5m_t_nw.toFixed(2)})
              </div>
            </div>
            <div style={cardStyle}>
              <div style={kpiLabel}>Two-Way FE Drawdown Beta</div>
              <div style={{ ...kpiVal, color: '#9f1d35' }}>
                {bundle.stataMain[1]?.beta.toFixed(2) ?? '--'} pp
              </div>
              <div style={kpiSub}>p = {bundle.stataMain[1]?.p_value.toFixed(4) ?? '--'} per +1 SD Gap</div>
            </div>
            <div style={cardStyle}>
              <div style={kpiLabel}>Multiverse Support</div>
              <div style={kpiVal}>
                {bundle.multiverse32.filter((m) => m.beta > 0).length} / {bundle.multiverse32.length} Positive
              </div>
              <div style={kpiSub}>
                {bundle.multiverse32.filter((m) => m.p_value < 0.05).length} specs at p &lt; 0.05
              </div>
            </div>
          </section>

          <section style={cardStyle}>
            <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10, marginBottom: 12 }}>
              <div>
                <h2 style={{ margin: 0, fontSize: 17 }}>Corporate Talk–Action Frontier</h2>
                <div style={{ fontSize: 12, color: '#64748b' }}>
                  Realized Action Index (x) vs. SEC 10-K/20-F Climate Rhetoric (y)
                </div>
              </div>
              <select
                aria-label="Filter by sector"
                value={sectorFilter}
                onChange={(e) => setSectorFilter(e.target.value)}
                style={inputStyle}
              >
                {sectors.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </div>
            <div style={{ width: '100%', height: 340 }}>
              <ResponsiveContainer>
                <ScatterChart margin={{ top: 10, right: 20, bottom: 20, left: 10 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis
                    type="number"
                    dataKey="realized_action_score"
                    name="Realized Action"
                    domain={[0, 1]}
                    label={{ value: 'Realized Action Index', position: 'bottom', offset: 0 }}
                  />
                  <YAxis
                    type="number"
                    dataKey="talk_rhetoric_score"
                    name="Climate Rhetoric"
                    domain={[0, 1]}
                    label={{ value: 'Climate Rhetoric', angle: -90, position: 'insideLeft' }}
                  />
                  <Tooltip
                    cursor={{ strokeDasharray: '3 3' }}
                    formatter={(val: unknown, name: unknown) => [Number(val).toFixed(3), String(name)]}
                    labelFormatter={(_, payload) => {
                      const p = payload?.[0]?.payload as IssuerRank | undefined;
                      return p ? `${p.ticker} · ${p.company_name} (${p.sector})` : '';
                    }}
                  />
                  <ReferenceLine
                    segment={[
                      { x: 0, y: 0 },
                      { x: 1, y: 1 },
                    ]}
                    stroke="#64748b"
                    strokeDasharray="4 4"
                  />
                  <Scatter
                    name="Issuers"
                    data={filteredIssuers}
                    fill="#9f1d35"
                    onClick={(pt: { payload?: IssuerRank }) => {
                      const t = pt?.payload?.ticker;
                      if (t) {
                        setSelectedTicker(t);
                        setActiveTab('issuers');
                      }
                    }}
                  />
                </ScatterChart>
              </ResponsiveContainer>
            </div>
          </section>
        </div>
      )}

      {bundle && activeTab === 'issuers' && (
        <div style={{ display: 'grid', gridTemplateColumns: '1.35fr 1fr', gap: 16 }}>
          <section style={cardStyle}>
            <div style={{ display: 'flex', gap: 8, marginBottom: 12 }}>
              <div style={{ position: 'relative', flex: 1 }}>
                <Search size={14} style={{ position: 'absolute', left: 10, top: 10, color: '#64748b' }} />
                <input
                  type="text"
                  placeholder="Search ticker, company, or sector..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  style={{ ...inputStyle, width: '100%', paddingLeft: 30, boxSizing: 'border-box' }}
                />
              </div>
              <select value={sectorFilter} onChange={(e) => setSectorFilter(e.target.value)} style={inputStyle}>
                {sectors.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </div>
            <div style={{ maxHeight: 460, overflowY: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12.5 }}>
                <thead>
                  <tr style={{ borderBottom: '1.5px solid #1e293b', textAlign: 'left' }}>
                    <th style={{ padding: 6 }}>Issuer</th>
                    <th style={{ padding: 6 }}>Wave</th>
                    <th style={{ padding: 6, textAlign: 'right' }}>TCI</th>
                    <th style={{ padding: 6, textAlign: 'right' }}>Gap</th>
                    <th style={{ padding: 6, textAlign: 'right' }}>Drawdown</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredIssuers.map((r) => (
                    <tr
                      key={r.ticker}
                      onClick={() => setSelectedTicker(r.ticker)}
                      style={{
                        borderBottom: '1px solid #f1f5f9',
                        cursor: 'pointer',
                        background: selectedTicker === r.ticker ? '#fef2f2' : 'transparent',
                      }}
                    >
                      <td style={{ padding: 6 }}>
                        <strong>{r.ticker}</strong> · {r.company_name}
                      </td>
                      <td style={{ padding: 6, fontSize: 11, color: '#475569' }}>{r.csrd_wave}</td>
                      <td style={{ padding: 6, textAlign: 'right' }}>{r.tci_score.toFixed(1)}</td>
                      <td style={{ padding: 6, textAlign: 'right', color: r.talk_action_gap > 0 ? '#9f1d35' : '#0f766e', fontWeight: 600 }}>
                        {r.talk_action_gap >= 0 ? '+' : ''}
                        {r.talk_action_gap.toFixed(3)}
                      </td>
                      <td style={{ padding: 6, textAlign: 'right' }}>
                        {r.fwd_drawdown_pct !== null ? `-${r.fwd_drawdown_pct.toFixed(1)}%` : '--'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <aside style={cardStyle}>
            {selectedIssuer ? (
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <h2 style={{ margin: 0, fontSize: 18 }}>
                    {selectedIssuer.ticker} · {selectedIssuer.company_name}
                  </h2>
                  <span style={{ fontSize: 11, padding: '3px 8px', background: '#f1f5f9', borderRadius: 4 }}>
                    {selectedIssuer.sector}
                  </span>
                </div>
                <div style={{ fontSize: 12, color: '#64748b', marginTop: 4 }}>
                  Jurisdiction: {selectedIssuer.jurisdiction} · CSRD Cohort: {selectedIssuer.csrd_wave}
                </div>
                {selectedExcerpt && (
                  <div style={{ marginTop: 12, padding: 10, background: '#f8fafc', borderRadius: 6, fontSize: 12 }}>
                    <div style={{ fontWeight: 700, marginBottom: 4, display: 'flex', alignItems: 'center', gap: 6 }}>
                      <FileText size={13} /> Latest Filing ({selectedExcerpt.form}, {selectedExcerpt.filing_date})
                    </div>
                    <p style={{ margin: 0, color: '#334155', lineHeight: 1.45 }}>
                      {selectedExcerpt.excerpt || 'No climate passage excerpt cached.'}
                    </p>
                  </div>
                )}
                <div style={{ width: '100%', height: 180, marginTop: 14 }}>
                  <ResponsiveContainer>
                    <LineChart data={bundle.issuerHistory[selectedIssuer.ticker] ?? []}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="fiscal_year" />
                      <YAxis domain={[0, 1]} />
                      <Tooltip />
                      <Legend />
                      <Line type="monotone" dataKey="talk_rhetoric_score" name="Talk" stroke="#9f1d35" strokeWidth={2} />
                      <Line type="monotone" dataKey="realized_action_score" name="Action" stroke="#0f766e" strokeWidth={2} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
            ) : (
              <div>Select an issuer row to inspect extracted filing evidence.</div>
            )}
          </aside>
        </div>
      )}

      {bundle && activeTab === 'events' && (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
          <section style={cardStyle}>
            <h2 style={{ marginTop: 0, fontSize: 16, display: 'flex', alignItems: 'center', gap: 6 }}>
              <Activity size={16} /> Regulatory Milestone CARs [-20, +60]
            </h2>
            <div style={{ width: '100%', height: 300 }}>
              <ResponsiveContainer>
                <LineChart data={carPivot}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="rel_day" />
                  <YAxis unit="%" />
                  <Tooltip />
                  <Legend />
                  <ReferenceLine x={0} stroke="#334155" strokeDasharray="3 3" />
                  <ReferenceLine y={0} stroke="#94a3b8" />
                  <Line type="monotone" dataKey="credible" name="Credible (Bottom Tercile)" stroke="#0f766e" dot={false} strokeWidth={2} />
                  <Line type="monotone" dataKey="highGap" name="High-Gap (Top Tercile)" stroke="#9f1d35" dot={false} strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </section>

          <section style={cardStyle}>
            <h2 style={{ marginTop: 0, fontSize: 16 }}>
              Staggered DiD Event-Time (EU CSRD Wave 1, Pre-trend p ={' '}
              {bundle.didEventStudy[0]?.pre_trend_p.toFixed(3) ?? '--'})
            </h2>
            <div style={{ width: '100%', height: 300 }}>
              <ResponsiveContainer>
                <LineChart data={bundle.didEventStudy}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="rel_k" />
                  <YAxis />
                  <Tooltip />
                  <ReferenceLine x={-1} stroke="#9f1d35" strokeDasharray="3 3" />
                  <ReferenceLine y={0} stroke="#94a3b8" />
                  <Line type="monotone" dataKey="beta" name="DiD Beta (Gap Z)" stroke="#1d4ed8" strokeWidth={2} />
                  <Line type="monotone" dataKey="ci_high" name="95% CI High" stroke="#93c5fd" strokeDasharray="3 3" dot={false} />
                  <Line type="monotone" dataKey="ci_low" name="95% CI Low" stroke="#93c5fd" strokeDasharray="3 3" dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </section>
        </div>
      )}

      {bundle && activeTab === 'portfolios' && (
        <div style={{ display: 'grid', gap: 16 }}>
          <section style={cardStyle}>
            <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12, marginBottom: 12 }}>
              <h2 style={{ margin: 0, fontSize: 16, display: 'flex', alignItems: 'center', gap: 6 }}>
                <TrendingUp size={16} /> Long Q1 (Credible) – Short Q5 (High-Gap) Equity Curve
              </h2>
              <label style={{ fontSize: 13, display: 'flex', alignItems: 'center', gap: 8 }}>
                One-Way Cost: <strong>{costBps} bps</strong>
                <input
                  type="range"
                  min={0}
                  max={75}
                  step={5}
                  value={costBps}
                  onChange={(e) => setCostBps(Number(e.target.value))}
                />
              </label>
            </div>
            <div style={{ width: '100%', height: 300 }}>
              <ResponsiveContainer>
                <LineChart data={dynamicNetSeries}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="ym" />
                  <YAxis unit="%" />
                  <Tooltip />
                  <Legend />
                  <ReferenceLine y={0} stroke="#94a3b8" />
                  <Line type="monotone" dataKey="grossPct" name="EW Gross (%)" stroke="#0f766e" dot={false} strokeWidth={2} />
                  <Line type="monotone" dataKey="netDynPct" name={`EW Net ${costBps} bps (%)`} stroke="#1d4ed8" dot={false} strokeWidth={2} />
                  <Line type="monotone" dataKey="vwGrossPct" name="VW Gross (%)" stroke="#b45309" dot={false} strokeDasharray="4 4" />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </section>

          <section style={cardStyle}>
            <h2 style={{ marginTop: 0, fontSize: 16, display: 'flex', alignItems: 'center', gap: 6 }}>
              <BarChart3 size={16} /> Quintile Fama–French 5F + Momentum Alphas (%/yr)
            </h2>
            <div style={{ width: '100%', height: 240 }}>
              <ResponsiveContainer>
                <BarChart data={bundle.rTciSummary.quintile_alphas}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="quintile" />
                  <YAxis unit="%" />
                  <Tooltip />
                  <ReferenceLine y={0} stroke="#334155" />
                  <Bar dataKey="ff5m_alpha_ann_pct" name="FF5+Mom Alpha (%/yr)">
                    {bundle.rTciSummary.quintile_alphas.map((q, idx) => (
                      <Cell key={q.quintile} fill={idx === 0 ? '#0f766e' : idx === 4 ? '#9f1d35' : '#64748b'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>
        </div>
      )}

      {bundle && activeTab === 'multiverse' && (
        <div style={{ display: 'grid', gap: 16 }}>
          <section style={cardStyle}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
              <h2 style={{ margin: 0, fontSize: 16, display: 'flex', alignItems: 'center', gap: 6 }}>
                <Layers size={16} /> 32-Specification Multiverse Curve
              </h2>
              <select value={mvFilter} onChange={(e) => setMvFilter(e.target.value)} style={inputStyle}>
                <option value="ALL">All 32 Specifications</option>
                <option value="SIG">Significant Only (p &lt; 0.05)</option>
                <option value="SECYQ">Sector×Quarter FE + Controls</option>
                <option value="EB">Empirical-Bayes Shrunk Only</option>
              </select>
            </div>
            <div style={{ width: '100%', height: 280 }}>
              <ResponsiveContainer>
                <BarChart data={filteredMultiverse}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="rank" />
                  <YAxis />
                  <Tooltip />
                  <ReferenceLine y={0} stroke="#9f1d35" />
                  <Bar dataKey="beta" name="Drawdown Beta (pp)">
                    {filteredMultiverse.map((m) => (
                      <Cell key={m.spec_id} fill={m.p_value < 0.05 ? '#0f766e' : '#94a3b8'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>

          <section style={cardStyle}>
            <h2 style={{ marginTop: 0, fontSize: 16 }}>Falsification &amp; Placebo Tests</h2>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
              <thead>
                <tr style={{ borderBottom: '1px solid #1e293b', textAlign: 'left' }}>
                  <th style={{ padding: 6 }}>Test</th>
                  <th style={{ padding: 6, textAlign: 'right' }}>Estimate</th>
                  <th style={{ padding: 6, textAlign: 'right' }}>SE / SD</th>
                  <th style={{ padding: 6, textAlign: 'right' }}>p-value</th>
                </tr>
              </thead>
              <tbody>
                {bundle.placeboTests.map((p) => (
                  <tr key={p.test_id} style={{ borderBottom: '1px solid #f1f5f9' }}>
                    <td style={{ padding: 6 }}>{p.description}</td>
                    <td style={{ padding: 6, textAlign: 'right' }}>{p.estimate.toFixed(4)}</td>
                    <td style={{ padding: 6, textAlign: 'right' }}>{p.se_or_sd.toFixed(4)}</td>
                    <td style={{ padding: 6, textAlign: 'right' }}>{p.p_value.toFixed(4)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        </div>
      )}

      {bundle && activeTab === 'methodology' && (
        <div style={{ display: 'grid', gap: 16 }}>
          <section style={cardStyle}>
            <h2 style={{ marginTop: 0, fontSize: 16, display: 'flex', alignItems: 'center', gap: 6 }}>
              <ShieldCheck size={16} /> Provenance &amp; Data Coverage Audit
            </h2>
            <ul style={{ margin: 0, paddingLeft: 18, lineHeight: 1.7, fontSize: 13.5 }}>
              <li>
                SEC EDGAR Annual Filings: <strong>{bundle.provenance.stage01.n_annual_filings}</strong> filings across{' '}
                <strong>{bundle.provenance.stage01.n_issuers_with_filings}</strong> verified issuers (CapEx XBRL coverage:{' '}
                {(bundle.provenance.stage01.capex_coverage_share * 100).toFixed(1)}%).
              </li>
              <li>
                Climate TRACE / EPA GHGRP Emissions Match Rate:{' '}
                <strong>{(bundle.provenance.stage01b.emissions_matched_share * 100).toFixed(1)}%</strong>.
              </li>
              <li>
                Market Returns &amp; French 5F+Mom Coverage: <strong>{bundle.provenance.stage01c.n_issuers_with_prices}</strong>{' '}
                priced issuers ({bundle.provenance.stage01c.n_monthly_rows.toLocaleString()} issuer-months).
              </li>
              <li>
                Cross-language FE parity (R vs. Stata): R two-way FE beta ={' '}
                <strong>{bundle.rTciSummary.fixest_fe_parity.beta.toFixed(4)}</strong> vs. Stata ={' '}
                <strong>{bundle.stataMain[1]?.beta.toFixed(4) ?? '--'}</strong>.
              </li>
            </ul>
          </section>

          <section style={cardStyle}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
              <h2 style={{ margin: 0, fontSize: 16, display: 'flex', alignItems: 'center', gap: 6 }}>
                <BookOpen size={16} /> BibTeX Citation
              </h2>
              <button onClick={copyBibtex} style={{ ...inputStyle, display: 'inline-flex', alignItems: 'center', gap: 6, cursor: 'pointer' }}>
                <Copy size={13} /> {copiedBib ? 'Copied' : 'Copy BibTeX'}
              </button>
            </div>
            <pre style={{ margin: 0, padding: 12, background: '#f8fafc', borderRadius: 6, fontSize: 12, overflowX: 'auto' }}>
              {bibtexText}
            </pre>
          </section>
        </div>
      )}
    </div>
  );
}

const cardStyle = {
  background: '#ffffff',
  padding: 16,
  border: '1px solid #d8d1c5',
  borderRadius: 6,
};

const kpiLabel = { fontSize: 12, color: '#5a544c' };
const kpiVal = { fontSize: 22, fontWeight: 700, margin: '4px 0' };
const kpiSub = { fontSize: 11.5, color: '#64748b' };
const inputStyle = {
  padding: '6px 10px',
  borderRadius: 6,
  border: '1px solid #cbd5e1',
  background: '#fff',
  fontSize: 13,
};
