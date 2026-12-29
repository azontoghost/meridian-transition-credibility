import { ChangeEvent, useEffect, useMemo, useRef, useState } from 'react';
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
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
  Award,
  BarChart3,
  BookOpen,
  CheckCircle2,
  Code,
  Copy,
  Download,
  ExternalLink,
  FileText,
  GitCompare,
  Layers,
  Moon,
  Play,
  Search,
  Share2,
  ShieldCheck,
  Sliders,
  Sun,
  TrendingUp,
  Upload,
} from 'lucide-react';
import type { IssuerRank, TciBundle } from './types';
import { exportCompanyScorecardPng, exportCsvRows } from './utils/scorecard';

type TabId = 'overview' | 'issuers' | 'events' | 'portfolios' | 'multiverse' | 'methodology' | 'audit';

const TABS: Array<{ id: TabId; label: string }> = [
  { id: 'overview', label: 'Overview & Leaders' },
  { id: 'issuers', label: 'Issuer Evidence & Compare' },
  { id: 'events', label: 'Event Studies & DiD' },
  { id: 'portfolios', label: 'Factor Portfolios' },
  { id: 'multiverse', label: '64-Spec Multiverse & DML' },
  { id: 'methodology', label: 'Referee Audit & Citation' },
  { id: 'audit', label: 'Human Audit Lab' },
];

const POLICY_SHOCKS = [
  { day: 0, date: '2024-03-06', label: 'SEC Climate Rule Adopted (3–2)' },
  { day: 19, date: '2024-04-04', label: 'SEC Voluntarily Stays Rule' },
  { day: 35, date: '2025-03-27', label: 'SEC Withdraws Legal Defense' },
  { day: 45, date: '2025-04-14', label: 'EU CSRD Stop-the-Clock' },
  { day: 58, date: '2026-05-29', label: 'SEC Proposes Full Rescission' },
];

const SECTOR_PALETTE = [
  '#9f1d35',
  '#0f766e',
  '#1d4ed8',
  '#b45309',
  '#7c3aed',
  '#0284c7',
  '#be185d',
  '#4d7c0f',
];

const GLOSSARY = {
  ncskew:
    'Negative Coefficient of Skewness (NCSKEW): measures asymmetric left-tail equity crash risk; higher values indicate more severe sudden downward price crashes.',
  dml:
    'Double / Debiased Machine Learning: 5-fold cross-fitted nuisance estimation removing non-linear confounding from size, leverage, profitability, and sector.',
  eb:
    'Empirical-Bayes Shrinkage: pulls noisy firm-level rhetoric and action estimates toward sector-year means in proportion to estimation precision.',
  twoway:
    'Two-Way Clustering: standard errors clustered simultaneously by issuer and fiscal quarter to account for cross-sectional and serial correlation.',
  hac:
    'Newey-West HAC: heteroskedasticity- and autocorrelation-consistent standard errors (6-month lag) for monthly factor alphas.',
};

function TermTip({ tip }: { tip: string }) {
  return (
    <span className="tci-tip" tabIndex={0} data-tip={tip} aria-label={tip}>
      ?
    </span>
  );
}

function highlightClimateText(text: string) {
  const tokens = text.split(/(\b(?:net[- ]zero|aspir\w*|commit\w*|pledg\w*|carbon[- ]neutral|\$\s*\d+(?:\.\d+)?\s*(?:million|billion)|renewable|solar|wind|hydrogen|capex|capital\s+expenditure|electrif\w*)\b)/gi);
  return tokens.map((part, idx) => {
    if (/^(net[- ]zero|aspir|commit|pledg|carbon[- ]neutral)/i.test(part)) {
      return (
        <span key={idx} className="tci-highlight-asp">
          {part}
        </span>
      );
    }
    if (/^(\$|renewable|solar|wind|hydrogen|capex|capital\s+expenditure|electrif)/i.test(part)) {
      return (
        <span key={idx} className="tci-highlight-act">
          {part}
        </span>
      );
    }
    return <span key={idx}>{part}</span>;
  });
}

function MiniSparkline({ values }: { values: number[] }) {
  if (values.length < 2) return <span style={{ color: 'var(--muted)' }}>--</span>;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = Math.max(0.01, max - min);
  const pts = values
    .map((v, i) => `${(i / (values.length - 1)) * 56},${20 - ((v - min) / span) * 16}`)
    .join(' ');
  const trendUp = values[values.length - 1] >= values[0];
  return (
    <svg width={58} height={22} aria-hidden="true">
      <polyline fill="none" stroke={trendUp ? '#0f766e' : '#9f1d35'} strokeWidth="1.6" points={pts} />
    </svg>
  );
}

export default function App() {
  const [bundle, setBundle] = useState<TciBundle | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [darkMode, setDarkMode] = useState<boolean>(false);
  const [showStory, setShowStory] = useState<boolean>(true);
  const [refereeMode, setRefereeMode] = useState<boolean>(false);
  const [activeTab, setActiveTab] = useState<TabId>('overview');
  const [sectorFilter, setSectorFilter] = useState<string>('ALL');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [selectedTicker, setSelectedTicker] = useState<string | null>(null);
  const [compareTickers, setCompareTickers] = useState<string[]>([]);
  const [costBps, setCostBps] = useState<number>(25);
  const [mvFilter, setMvFilter] = useState<string>('ALL');
  const [shockDay, setShockDay] = useState<number>(60);
  const [wTalk, setWTalk] = useState<number>(50);
  const [wAction, setWAction] = useState<number>(50);
  const [auditRatings, setAuditRatings] = useState<Record<string, number>>({});
  const [auditIdx, setAuditIdx] = useState<number>(0);
  const [copiedBib, setCopiedBib] = useState<boolean>(false);
  const [copiedShare, setCopiedShare] = useState<'thread' | 'embed' | null>(null);
  const [embedMode, setEmbedMode] = useState<'frontier' | 'leaders' | null>(() => {
    const raw = new URLSearchParams(window.location.search).get('embed');
    return raw === 'frontier' || raw === 'leaders' ? raw : null;
  });
  const searchRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', darkMode ? 'dark' : 'light');
  }, [darkMode]);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const tParam = params.get('tab') as TabId | null;
    const sParam = params.get('sector');
    const iParam = params.get('issuer');
    const cParam = params.get('compare');
    const wParam = params.get('wTalk');
    if (tParam && TABS.some((t) => t.id === tParam)) setActiveTab(tParam);
    if (sParam) setSectorFilter(sParam);
    if (cParam) setCompareTickers(cParam.split(',').slice(0, 4));
    if (wParam) {
      const n = Number(wParam);
      if (Number.isFinite(n) && n >= 10 && n <= 90) {
        setWTalk(n);
        setWAction(100 - n);
      }
    }

    const base = import.meta.env.BASE_URL || './';
    fetch(`${base}data/tci_bundle.json`)
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((d: TciBundle) => {
        setBundle(d);
        if (iParam && d.rTciSummary.issuer_ranking.some((r) => r.ticker === iParam)) {
          setSelectedTicker(iParam);
        } else if (d.rTciSummary.issuer_ranking.length > 0) {
          setSelectedTicker(d.rTciSummary.issuer_ranking[0].ticker);
        }
        setLoading(false);
      })
      .catch((err) => {
        setLoadError(err instanceof Error ? err.message : 'Unable to load summary bundle');
        setLoading(false);
      });
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === 'INPUT' || tag === 'SELECT') return;
      if (e.key === '/') {
        e.preventDefault();
        setActiveTab('issuers');
        setTimeout(() => searchRef.current?.focus(), 50);
      } else if (e.key >= '1' && e.key <= '7') {
        const t = TABS[Number(e.key) - 1];
        if (t) setActiveTab(t.id);
      } else if (e.key === 'Escape') {
        setCompareTickers([]);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  useEffect(() => {
    if (embedMode) return;
    const params = new URLSearchParams();
    params.set('tab', activeTab);
    if (sectorFilter !== 'ALL') params.set('sector', sectorFilter);
    if (selectedTicker) params.set('issuer', selectedTicker);
    if (compareTickers.length > 0) params.set('compare', compareTickers.join(','));
    if (wTalk !== 50) params.set('wTalk', String(wTalk));
    const nextUrl = `${window.location.pathname}?${params.toString()}`;
    window.history.replaceState(null, '', nextUrl);
  }, [activeTab, sectorFilter, selectedTicker, compareTickers, wTalk, embedMode]);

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
    return ['ALL', ...Array.from(new Set(bundle.rTciSummary.issuer_ranking.map((r) => r.sector))).sort()];
  }, [bundle]);

  const customRankedIssuers = useMemo(() => {
    if (!bundle) return [];
    const tot = Math.max(1, wTalk + wAction);
    const alphaT = wTalk / tot;
    const alphaA = wAction / tot;
    return bundle.rTciSummary.issuer_ranking
      .map((r) => {
        const customGap = 2 * (alphaT * r.talk_rhetoric_score - alphaA * r.realized_action_score);
        return { ...r, customGap };
      })
      .sort((a, b) => b.customGap - a.customGap);
  }, [bundle, wTalk, wAction]);

  const filteredIssuers = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return customRankedIssuers.filter((r) => {
      const okSec = sectorFilter === 'ALL' || r.sector === sectorFilter;
      const okQ =
        !q ||
        r.ticker.toLowerCase().includes(q) ||
        r.company_name.toLowerCase().includes(q) ||
        r.sector.toLowerCase().includes(q);
      return okSec && okQ;
    });
  }, [customRankedIssuers, sectorFilter, searchQuery]);

  const selectedIssuer = useMemo(() => {
    if (!bundle || !selectedTicker) return null;
    return bundle.rTciSummary.issuer_ranking.find((r) => r.ticker === selectedTicker) ?? null;
  }, [bundle, selectedTicker]);

  const selectedExcerpt = useMemo(() => {
    if (!bundle || !selectedTicker) return null;
    return bundle.issuerExcerpts.find((x) => x.ticker === selectedTicker) ?? null;
  }, [bundle, selectedTicker]);

  const toggleCompare = (ticker: string) => {
    setCompareTickers((prev) =>
      prev.includes(ticker) ? prev.filter((t) => t !== ticker) : prev.length < 4 ? [...prev, ticker] : prev
    );
  };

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
    const byDay = new Map<
      number,
      {
        rel_day: number;
        credible?: number;
        credibleBand?: [number, number];
        highGap?: number;
        highGapBand?: [number, number];
      }
    >();
    for (const row of bundle.eventCarsSummary) {
      if (row.rel_day > shockDay) continue;
      const cur = byDay.get(row.rel_day) ?? { rel_day: row.rel_day };
      const lo = Number((row.mean - 1.96 * row.sem).toFixed(3));
      const hi = Number((row.mean + 1.96 * row.sem).toFixed(3));
      if (row.tier.startsWith('Credible')) {
        cur.credible = Number(row.mean.toFixed(3));
        cur.credibleBand = [lo, hi];
      }
      if (row.tier.startsWith('High-Gap')) {
        cur.highGap = Number(row.mean.toFixed(3));
        cur.highGapBand = [lo, hi];
      }
      byDay.set(row.rel_day, cur);
    }
    return Array.from(byDay.values()).sort((a, b) => a.rel_day - b.rel_day);
  }, [bundle, shockDay]);

  const didSeries = useMemo(() => {
    if (!bundle) return [];
    return bundle.didEventStudy.map((d) => ({
      ...d,
      ciBand: [d.ci_low, d.ci_high] as [number, number],
    }));
  }, [bundle]);

  const sectorScatterGroups = useMemo(() => {
    const grouped = new Map<string, typeof filteredIssuers>();
    for (const row of filteredIssuers) {
      const list = grouped.get(row.sector) ?? [];
      list.push(row);
      grouped.set(row.sector, list);
    }
    return Array.from(grouped.entries()).sort((a, b) => a[0].localeCompare(b[0]));
  }, [filteredIssuers]);

  const yoyMovers = useMemo(() => {
    if (!bundle) return { improvers: [], wideners: [] };
    const rankMap = new Map(bundle.rTciSummary.issuer_ranking.map((r) => [r.ticker, r]));
    const movers: Array<{ ticker: string; company_name: string; sector: string; fromYear: number; toYear: number; deltaGap: number }> = [];
    for (const [ticker, rows] of Object.entries(bundle.issuerHistory)) {
      if (!rows || rows.length < 2) continue;
      const sorted = [...rows].sort((a, b) => a.fiscal_year - b.fiscal_year);
      const first = sorted[0];
      const last = sorted[sorted.length - 1];
      const deltaGap =
        (last.talk_rhetoric_score - last.realized_action_score) -
        (first.talk_rhetoric_score - first.realized_action_score);
      const meta = rankMap.get(ticker);
      movers.push({
        ticker,
        company_name: meta?.company_name ?? ticker,
        sector: meta?.sector ?? '',
        fromYear: first.fiscal_year,
        toYear: last.fiscal_year,
        deltaGap,
      });
    }
    const improvers = [...movers].sort((a, b) => a.deltaGap - b.deltaGap).slice(0, 5);
    const wideners = [...movers].sort((a, b) => b.deltaGap - a.deltaGap).slice(0, 5);
    return { improvers, wideners };
  }, [bundle]);

  const filteredMultiverse = useMemo(() => {
    if (!bundle) return [];
    if (mvFilter === 'ALL') return bundle.multiverse32;
    if (mvFilter === 'SIG') return bundle.multiverse32.filter((m) => m.p_value < 0.05);
    if (mvFilter === 'SECYQ') return bundle.multiverse32.filter((m) => m.fe_controls === 'secyq_ctrl');
    return bundle.multiverse32.filter((m) => m.shrinkage === 'eb_shrunk');
  }, [bundle, mvFilter]);

  const bibtexText = `@article{sarkodie_2026_meridian_tci,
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
}`;

  const copyBibtex = () => {
    navigator.clipboard.writeText(bibtexText);
    setCopiedBib(true);
    setTimeout(() => setCopiedBib(false), 1800);
  };

  const copyThreadSummary = () => {
    if (!bundle) return;
    const shareUrl = window.location.href;
    const lines = [
      `Meridian Transition Credibility (Model #3) — Empirical Findings (${bundle.rTciSummary.n_issuers} Global Issuers):`,
      `1. Credible transitioners earn +${bundle.rTciSummary.ew_net25.ff5m_alpha_ann_pct.toFixed(2)}%/yr net FF5+Mom alpha (25 bps costs).`,
      `2. Under EU/UK mandatory assurance, +1 SD Talk-Action Gap increases crash risk by +${euCate?.ncskew_beta.toFixed(3) ?? '--'} NCSKEW (p = ${euCate?.ncskew_p.toFixed(4) ?? '--'}).`,
      `3. Cross-sectional panel (SecxQtr FE + controls): +${bundle.stataMain[2]?.beta.toFixed(2) ?? '--'} pp forward drawdown.`,
      `Explore interactive SEC filing evidence: ${shareUrl}`,
    ];
    navigator.clipboard.writeText(lines.join('\n'));
    setCopiedShare('thread');
    setTimeout(() => setCopiedShare(null), 2000);
  };

  const copyEmbedCode = () => {
    const mode = activeTab === 'overview' ? 'leaders' : 'frontier';
    const base = `${window.location.origin}${window.location.pathname}?embed=${mode}`;
    const iframe = `<iframe src="${base}" width="100%" height="520" style="border:1px solid #e2e8f0;border-radius:8px;" loading="lazy" title="Meridian Transition Credibility Explorer"></iframe>`;
    navigator.clipboard.writeText(iframe);
    setCopiedShare('embed');
    setTimeout(() => setCopiedShare(null), 2000);
  };

  const exportAuditCsv = () => {
    if (!bundle) return;
    const rows = bundle.auditPassages.filter((p) => auditRatings[p.audit_id] !== undefined);
    if (rows.length === 0) return;
    const header = 'audit_id,accession_number,sector,fiscal_year,auto_rhetoric_score,human_rating_1to5';
    const body = rows.map(
      (r) => `${r.audit_id},${r.accession_number},"${r.sector}",${r.fiscal_year},${r.talk_rhetoric_score.toFixed(4)},${auditRatings[r.audit_id]}`
    );
    const blob = new Blob([[header, ...body].join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'human_audit_ratings.csv';
    link.click();
    URL.revokeObjectURL(url);
  };

  const auditCorr = useMemo(() => {
    if (!bundle) return null;
    const pairs = bundle.auditPassages
      .filter((p) => auditRatings[p.audit_id] !== undefined)
      .map((p) => ({ x: p.talk_rhetoric_score, y: auditRatings[p.audit_id] }));
    if (pairs.length < 3) return null;
    const mx = pairs.reduce((s, p) => s + p.x, 0) / pairs.length;
    const my = pairs.reduce((s, p) => s + p.y, 0) / pairs.length;
    const num = pairs.reduce((s, p) => s + (p.x - mx) * (p.y - my), 0);
    const den = Math.sqrt(pairs.reduce((s, p) => s + (p.x - mx) ** 2, 0) * pairs.reduce((s, p) => s + (p.y - my) ** 2, 0));
    return den > 1e-8 ? num / den : 0;
  }, [bundle, auditRatings]);

  const euCate = bundle?.heterogeneityCates.find((h) => h.subgroup.includes('EU / UK'));

  if (embedMode && bundle) {
    return (
      <div className="tci-shell" style={{ padding: '16px 18px' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10, flexWrap: 'wrap', gap: 8 }}>
          <div>
            <div style={{ fontSize: 10.5, fontWeight: 700, color: '#8c6b2a', letterSpacing: '0.07em' }}>
              MERIDIAN TRANSITION CREDIBILITY · EMBEDDED VIEW
            </div>
            <strong style={{ fontSize: 15 }}>
              {embedMode === 'leaders' ? 'Top Credible vs. Widest Talk–Action Gaps' : 'Corporate Talk–Action Frontier'}
            </strong>
          </div>
          <a
            href={`${window.location.origin}${window.location.pathname}`}
            target="_blank"
            rel="noreferrer"
            className="tci-tab active"
            style={{ textDecoration: 'none', fontSize: 11.5, display: 'inline-flex', alignItems: 'center', gap: 4 }}
          >
            Open Full Workbench <ExternalLink size={12} />
          </a>
        </div>
        {embedMode === 'frontier' ? (
          <div className="tci-card" style={{ height: 390 }}>
            <ResponsiveContainer>
              <ScatterChart margin={{ top: 10, right: 20, bottom: 20, left: 10 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" dataKey="realized_action_score" name="Verified Green Action" domain={[0, 1]} />
                <YAxis type="number" dataKey="talk_rhetoric_score" name="Sentence-Stance Rhetoric" domain={[0, 1]} />
                <Tooltip
                  formatter={(val: unknown, name: unknown) => [Number(val).toFixed(3), String(name)]}
                  labelFormatter={(_, payload) => {
                    const p = payload?.[0]?.payload as IssuerRank | undefined;
                    return p ? `${p.ticker} · ${p.company_name} (${p.sector})` : '';
                  }}
                />
                <Legend />
                <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 1, y: 1 }]} stroke="#64748b" strokeDasharray="4 4" />
                {sectorScatterGroups.map(([sector, rows], idx) => (
                  <Scatter key={sector} name={sector} data={rows} fill={SECTOR_PALETTE[idx % SECTOR_PALETTE.length]} />
                ))}
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <div className="tci-grid-2">
            <div className="tci-card">
              <h3 style={{ marginTop: 0, fontSize: 14, color: 'var(--teal)' }}>Top 5 Most Credible Transitioners</h3>
              {[...bundle.rTciSummary.issuer_ranking]
                .sort((a, b) => b.tci_score - a.tci_score)
                .slice(0, 5)
                .map((r) => (
                  <div key={r.ticker} style={{ display: 'flex', justifyContent: 'space-between', padding: '6px 0', borderBottom: '1px solid var(--border)', fontSize: 12.5 }}>
                    <span><strong>{r.ticker}</strong> · {r.company_name}</span>
                    <span className="tci-num" style={{ color: 'var(--teal)', fontWeight: 700 }}>TCI {r.tci_score.toFixed(1)}</span>
                  </div>
                ))}
            </div>
            <div className="tci-card">
              <h3 style={{ marginTop: 0, fontSize: 14, color: 'var(--accent)' }}>Top 5 Widest Talk–Action Gaps</h3>
              {bundle.rTciSummary.issuer_ranking.slice(0, 5).map((r) => (
                <div key={r.ticker} style={{ display: 'flex', justifyContent: 'space-between', padding: '6px 0', borderBottom: '1px solid var(--border)', fontSize: 12.5 }}>
                  <span><strong>{r.ticker}</strong> · {r.company_name}</span>
                  <span className="tci-num" style={{ color: 'var(--accent)', fontWeight: 700 }}>+{r.talk_action_gap.toFixed(3)}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="tci-shell">
      <header className="tci-header">
        <div>
          <div style={{ fontSize: 11, fontWeight: 700, color: '#8c6b2a', letterSpacing: '0.08em' }}>
            MERIDIAN TRANSITION CREDIBILITY · MODEL #3 RESEARCH PLATFORM (v4.0)
          </div>
          <h1 className="tci-title">
            Talk–Action Gaps in Corporate Decarbonization &amp; Left-Tail Crash Risk
          </h1>
          <div style={{ fontSize: 13, color: 'var(--muted)', display: 'flex', flexWrap: 'wrap', gap: 12 }}>
            <span>Samuel Asumadu Sarkodie · El99Link Research and Technologies LTD, Kumasi, Ghana</span>
            <a href="mailto:samuel.sarkodie@el99link.com" style={{ color: 'var(--blue)' }}>
              samuel.sarkodie@el99link.com
            </a>
            <a href="https://orcid.org/0000-0001-5035-5983" target="_blank" rel="noreferrer" style={{ color: 'var(--teal)' }}>
              ORCID: 0000-0001-5035-5983
            </a>
          </div>
        </div>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
          {bundle && (
            <>
              <button
                className="tci-tab"
                onClick={copyThreadSummary}
                title="Copy 4-bullet research summary thread"
                style={{ display: 'inline-flex', alignItems: 'center', gap: 5, fontSize: 12 }}
              >
                <Share2 size={13} /> {copiedShare === 'thread' ? 'Thread Copied' : 'Share Thread'}
              </button>
              <button
                className="tci-tab"
                onClick={copyEmbedCode}
                title="Copy embeddable iframe widget HTML"
                style={{ display: 'inline-flex', alignItems: 'center', gap: 5, fontSize: 12 }}
              >
                <Code size={13} /> {copiedShare === 'embed' ? 'Iframe Copied' : 'Embed'}
              </button>
            </>
          )}
          <button
            className="tci-tab"
            onClick={() => setRefereeMode((v) => !v)}
            title="Toggle Referee Audit Equations & Diagnostics"
          >
            {refereeMode ? 'Referee Mode: ON' : 'Referee Mode'}
          </button>
          <button
            className="tci-tab"
            onClick={() => setDarkMode((d) => !d)}
            aria-label="Toggle color theme"
            style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}
          >
            {darkMode ? <Sun size={14} /> : <Moon size={14} />}
          </button>
        </div>
      </header>

      {showStory && bundle && (
        <section
          className="tci-card"
          style={{
            marginBottom: 18,
            borderLeft: '4px solid var(--teal)',
            display: 'flex',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: 12,
          }}
        >
          <div style={{ flex: 1, minWidth: 260 }}>
            <div style={{ fontSize: 11, fontWeight: 700, color: 'var(--teal)', letterSpacing: '0.06em' }}>
              30-SECOND EXECUTIVE BRIEF
            </div>
            <div style={{ fontSize: 13.5, marginTop: 4 }}>
              <strong>1. The Puzzle:</strong> Oil majors and heavy emitters pledge net-zero while total CapEx masks fossil drilling.{' '}
              <strong>2. The Fix:</strong> Sentence-stance NLP + funded green-CapEx separation across {bundle.rTciSummary.n_issuers} global issuers.{' '}
              <strong>3. The Finding:</strong> Under EU/UK mandatory assurance, a +1 SD Talk–Action Gap triggers{' '}
              <strong style={{ color: 'var(--accent)' }}>+{euCate?.ncskew_beta.toFixed(3)} NCSKEW</strong> crash risk (p = {euCate?.ncskew_p.toFixed(3)}), while credible firms earn{' '}
              <strong style={{ color: 'var(--teal)' }}>+{bundle.rTciSummary.ew_net25.ff5m_alpha_ann_pct.toFixed(2)}%/yr</strong> net FF5+Mom alpha.
            </div>
          </div>
          <button className="tci-tab" onClick={() => setShowStory(false)} style={{ alignSelf: 'center' }}>
            Dismiss
          </button>
        </section>
      )}

      <nav role="tablist" aria-label="Explorer sections" style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginBottom: 18 }}>
        {TABS.map((t, idx) => (
          <button
            key={t.id}
            role="tab"
            aria-selected={activeTab === t.id}
            onClick={() => setActiveTab(t.id)}
            className={`tci-tab ${activeTab === t.id ? 'active' : ''}`}
          >
            <span style={{ opacity: 0.65, marginRight: 5 }}>{idx + 1}.</span>
            {t.label}
          </button>
        ))}
      </nav>

      {loading && <div className="tci-card">Loading verified empirical bundle...</div>}

      {!loading && !bundle && (
        <div className="tci-card">
          <p style={{ marginTop: 0 }}>
            <strong>Summary bundle unavailable</strong> ({loadError ?? 'not found'}). Run the pipeline locally or upload a generated summary JSON file below.
          </p>
          <label className="tci-tab active" style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
            <Upload size={15} /> Upload Summary JSON
            <input type="file" accept="application/json" onChange={handleUploadBundle} style={{ display: 'none' }} />
          </label>
        </div>
      )}

      {bundle && activeTab === 'overview' && (
        <div style={{ display: 'grid', gap: 18 }}>
          <section className="tci-grid-kpi">
            <div className="tci-card">
              <div style={{ fontSize: 12, color: 'var(--muted)' }}>Verified SEC Universe</div>
              <div className="tci-num" style={{ fontSize: 22, fontWeight: 700 }}>{bundle.rTciSummary.n_issuers} Global Issuers</div>
              <div style={{ fontSize: 11.5, color: 'var(--muted)' }}>{bundle.provenance.stage01.n_annual_filings} 10-K/20-F filings</div>
            </div>
            <div className="tci-card">
              <div style={{ fontSize: 12, color: 'var(--muted)' }}>
                FF5+Mom Net Alpha (25 bps)
                <TermTip tip={GLOSSARY.hac} />
              </div>
              <div className="tci-num" style={{ fontSize: 22, fontWeight: 700, color: 'var(--teal)' }}>
                +{bundle.rTciSummary.ew_net25.ff5m_alpha_ann_pct.toFixed(2)}%/yr
              </div>
              <div style={{ fontSize: 11.5, color: 'var(--muted)' }}>
                Gross +{bundle.rTciSummary.ew_gross.ff5m_alpha_ann_pct.toFixed(2)}% (t_NW = {bundle.rTciSummary.ew_gross.ff5m_t_nw.toFixed(2)})
              </div>
            </div>
            <div className="tci-card">
              <div style={{ fontSize: 12, color: 'var(--muted)' }}>
                EU/UK Assurance Crash Risk
                <TermTip tip={GLOSSARY.ncskew} />
              </div>
              <div className="tci-num" style={{ fontSize: 22, fontWeight: 700, color: 'var(--accent)' }}>
                +{euCate?.ncskew_beta.toFixed(3) ?? '--'} NCSKEW
              </div>
              <div style={{ fontSize: 11.5, color: 'var(--muted)' }}>p = {euCate?.ncskew_p.toFixed(4) ?? '--'} (N = {euCate?.n_obs ?? '--'})</div>
            </div>
            <div className="tci-card">
              <div style={{ fontSize: 12, color: 'var(--muted)' }}>Sec×Qtr+Ctrl Drawdown Beta</div>
              <div className="tci-num" style={{ fontSize: 22, fontWeight: 700 }}>
                +{bundle.stataMain[2]?.beta.toFixed(2) ?? '--'} pp
              </div>
              <div style={{ fontSize: 11.5, color: 'var(--muted)' }}>R² = {bundle.stataMain[2]?.r2.toFixed(3) ?? '--'}</div>
            </div>
          </section>

          <section className="tci-card">
            <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10, marginBottom: 12 }}>
              <div>
                <h2 style={{ margin: 0, fontSize: 17 }}>Corporate Talk–Action Frontier</h2>
                <div style={{ fontSize: 12, color: 'var(--muted)' }}>
                  Click any firm dot to open its filing evidence &amp; scorecard
                </div>
              </div>
              <div style={{ display: 'flex', gap: 8 }}>
                <select aria-label="Filter by sector" value={sectorFilter} onChange={(e) => setSectorFilter(e.target.value)} className="tci-input">
                  {sectors.map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
                <button className="tci-tab" onClick={() => exportCsvRows(filteredIssuers)} style={{ display: 'inline-flex', gap: 5, alignItems: 'center' }}>
                  <Download size={14} /> CSV
                </button>
              </div>
            </div>
            <div style={{ width: '100%', height: 340 }}>
              <ResponsiveContainer>
                <ScatterChart margin={{ top: 10, right: 20, bottom: 20, left: 10 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis type="number" dataKey="realized_action_score" name="Verified Green Action" domain={[0, 1]} />
                  <YAxis type="number" dataKey="talk_rhetoric_score" name="Sentence-Stance Rhetoric" domain={[0, 1]} />
                  <Tooltip
                    formatter={(val: unknown, name: unknown) => [Number(val).toFixed(3), String(name)]}
                    labelFormatter={(_, payload) => {
                      const p = payload?.[0]?.payload as IssuerRank | undefined;
                      return p ? `${p.ticker} · ${p.company_name} (${p.sector})` : '';
                    }}
                  />
                  <Legend />
                  <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 1, y: 1 }]} stroke="#64748b" strokeDasharray="4 4" />
                  {sectorScatterGroups.map(([sector, rows], idx) => (
                    <Scatter
                      key={sector}
                      name={sector}
                      data={rows}
                      fill={SECTOR_PALETTE[idx % SECTOR_PALETTE.length]}
                      onClick={(pt: { payload?: IssuerRank }) => {
                        const t = pt?.payload?.ticker;
                        if (t) {
                          setSelectedTicker(t);
                          setActiveTab('issuers');
                        }
                      }}
                    />
                  ))}
                </ScatterChart>
              </ResponsiveContainer>
            </div>
          </section>

          <section className="tci-grid-2">
            <div className="tci-card">
              <h3 style={{ marginTop: 0, fontSize: 15, display: 'flex', alignItems: 'center', gap: 6, color: 'var(--teal)' }}>
                <Award size={16} /> Top 5 Most Credible Transitioners
              </h3>
              {[...bundle.rTciSummary.issuer_ranking]
                .sort((a, b) => b.tci_score - a.tci_score)
                .slice(0, 5)
                .map((r) => (
                  <div
                    key={r.ticker}
                    onClick={() => { setSelectedTicker(r.ticker); setActiveTab('issuers'); }}
                    style={{ display: 'flex', justifyContent: 'space-between', padding: '7px 0', borderBottom: '1px solid var(--border)', cursor: 'pointer', fontSize: 13 }}
                  >
                    <span><strong>{r.ticker}</strong> · {r.company_name}</span>
                    <span className="tci-num" style={{ color: 'var(--teal)', fontWeight: 700 }}>TCI {r.tci_score.toFixed(1)}</span>
                  </div>
                ))}
            </div>
            <div className="tci-card">
              <h3 style={{ marginTop: 0, fontSize: 15, display: 'flex', alignItems: 'center', gap: 6, color: 'var(--accent)' }}>
                <TrendingUp size={16} /> Top 5 Widest Talk–Action Gaps
              </h3>
              {bundle.rTciSummary.issuer_ranking.slice(0, 5).map((r) => (
                <div
                  key={r.ticker}
                  onClick={() => { setSelectedTicker(r.ticker); setActiveTab('issuers'); }}
                  style={{ display: 'flex', justifyContent: 'space-between', padding: '7px 0', borderBottom: '1px solid var(--border)', cursor: 'pointer', fontSize: 13 }}
                >
                  <span><strong>{r.ticker}</strong> · {r.company_name}</span>
                  <span className="tci-num" style={{ color: 'var(--accent)', fontWeight: 700 }}>+{r.talk_action_gap.toFixed(3)}</span>
                </div>
              ))}
            </div>
          </section>

          <section className="tci-grid-2">
            <div className="tci-card">
              <h3 style={{ marginTop: 0, fontSize: 15, display: 'flex', alignItems: 'center', gap: 6, color: 'var(--teal)' }}>
                <Award size={16} /> Biggest Gap Improvers (Multi-Year)
              </h3>
              {yoyMovers.improvers.map((m) => (
                <div
                  key={m.ticker}
                  onClick={() => { setSelectedTicker(m.ticker); setActiveTab('issuers'); }}
                  style={{ display: 'flex', justifyContent: 'space-between', padding: '7px 0', borderBottom: '1px solid var(--border)', cursor: 'pointer', fontSize: 13 }}
                >
                  <span>
                    <strong>{m.ticker}</strong> · {m.company_name}{' '}
                    <span style={{ color: 'var(--muted)', fontSize: 11.5 }}>({m.fromYear}–{m.toYear})</span>
                  </span>
                  <span className="tci-num" style={{ color: 'var(--teal)', fontWeight: 700 }}>
                    {m.deltaGap.toFixed(3)}
                  </span>
                </div>
              ))}
            </div>
            <div className="tci-card">
              <h3 style={{ marginTop: 0, fontSize: 15, display: 'flex', alignItems: 'center', gap: 6, color: 'var(--accent)' }}>
                <TrendingUp size={16} /> Biggest Gap Wideners (Multi-Year)
              </h3>
              {yoyMovers.wideners.map((m) => (
                <div
                  key={m.ticker}
                  onClick={() => { setSelectedTicker(m.ticker); setActiveTab('issuers'); }}
                  style={{ display: 'flex', justifyContent: 'space-between', padding: '7px 0', borderBottom: '1px solid var(--border)', cursor: 'pointer', fontSize: 13 }}
                >
                  <span>
                    <strong>{m.ticker}</strong> · {m.company_name}{' '}
                    <span style={{ color: 'var(--muted)', fontSize: 11.5 }}>({m.fromYear}–{m.toYear})</span>
                  </span>
                  <span className="tci-num" style={{ color: 'var(--accent)', fontWeight: 700 }}>
                    {m.deltaGap >= 0 ? '+' : ''}{m.deltaGap.toFixed(3)}
                  </span>
                </div>
              ))}
            </div>
          </section>
        </div>
      )}

      {bundle && activeTab === 'issuers' && (
        <div style={{ display: 'grid', gap: 16 }}>
          <section className="tci-card" style={{ display: 'flex', flexWrap: 'wrap', gap: 14, alignItems: 'center', justifyContent: 'space-between' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13 }}>
              <Sliders size={15} /> <strong>Custom TCI Weights:</strong>
              <span>Rhetoric ({wTalk}%)</span>
              <input type="range" min={10} max={90} value={wTalk} onChange={(e) => { setWTalk(Number(e.target.value)); setWAction(100 - Number(e.target.value)); }} />
              <span>Action ({wAction}%)</span>
            </div>
            <div style={{ fontSize: 12, color: 'var(--muted)' }}>
              Pin up to 4 peers ({compareTickers.length}/4) to compare side by side · Shortcut: <code>/</code> search
            </div>
          </section>

          {compareTickers.length > 0 && (
            <section className="tci-card">
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8 }}>
                <h3 style={{ margin: 0, fontSize: 15, display: 'flex', alignItems: 'center', gap: 6 }}>
                  <GitCompare size={15} /> Peer Comparator ({compareTickers.join(' vs ')})
                </h3>
                <button className="tci-tab" onClick={() => setCompareTickers([])}>Clear</button>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: `repeat(${compareTickers.length}, 1fr)`, gap: 12 }}>
                {compareTickers.map((tk) => {
                  const item = bundle.rTciSummary.issuer_ranking.find((r) => r.ticker === tk);
                  if (!item) return null;
                  return (
                    <div key={tk} style={{ padding: 10, background: 'var(--surface-alt)', borderRadius: 6, fontSize: 12.5 }}>
                      <strong>{item.ticker} · {item.company_name}</strong>
                      <div>Sector: {item.sector} ({item.csrd_wave})</div>
                      <div>TCI: <strong>{item.tci_score.toFixed(1)}</strong> | Gap: <strong>{item.talk_action_gap.toFixed(3)}</strong></div>
                      <div>Drawdown: {item.fwd_drawdown_pct?.toFixed(1) ?? '--'}% | NCSKEW: {item.ncskew?.toFixed(3) ?? '--'}</div>
                    </div>
                  );
                })}
              </div>
            </section>
          )}

          <div className="tci-grid-split">
            <section className="tci-card tci-table-wrap">
              <div style={{ display: 'flex', gap: 8, marginBottom: 12 }}>
                <div style={{ position: 'relative', flex: 1 }}>
                  <Search size={14} style={{ position: 'absolute', left: 10, top: 10, color: 'var(--muted)' }} />
                  <input
                    ref={searchRef}
                    type="text"
                    placeholder="Search ticker, company, or sector..."
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    className="tci-input"
                    style={{ width: '100%', paddingLeft: 30 }}
                  />
                </div>
                <select value={sectorFilter} onChange={(e) => setSectorFilter(e.target.value)} className="tci-input">
                  {sectors.map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              </div>
              <div style={{ maxHeight: 470, overflowY: 'auto' }}>
                <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12.5 }}>
                  <thead>
                    <tr style={{ borderBottom: '1.5px solid var(--text)', textAlign: 'left' }}>
                      <th style={{ padding: 6 }}>Issuer</th>
                      <th style={{ padding: 6 }}>Trend</th>
                      <th style={{ padding: 6, textAlign: 'right' }}>TCI</th>
                      <th style={{ padding: 6, textAlign: 'right' }}>Gap</th>
                      <th style={{ padding: 6, textAlign: 'right' }}>Compare</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredIssuers.map((r) => {
                      const hist = (bundle.issuerHistory[r.ticker] ?? []).map((h) => h.realized_action_score - h.talk_rhetoric_score);
                      const pinned = compareTickers.includes(r.ticker);
                      return (
                        <tr
                          key={r.ticker}
                          onClick={() => setSelectedTicker(r.ticker)}
                          style={{
                            borderBottom: '1px solid var(--border)',
                            cursor: 'pointer',
                            background: selectedTicker === r.ticker ? 'rgba(159, 29, 53, 0.08)' : 'transparent',
                          }}
                        >
                          <td style={{ padding: 6 }}>
                            <strong>{r.ticker}</strong> · {r.company_name}
                            <div style={{ fontSize: 11, color: 'var(--muted)' }}>{r.sector} · {r.csrd_wave}</div>
                          </td>
                          <td style={{ padding: 6 }}><MiniSparkline values={hist} /></td>
                          <td className="tci-num" style={{ padding: 6, textAlign: 'right' }}>{r.tci_score.toFixed(1)}</td>
                          <td className="tci-num" style={{ padding: 6, textAlign: 'right', color: r.customGap > 0 ? 'var(--accent)' : 'var(--teal)', fontWeight: 600 }}>
                            {r.customGap >= 0 ? '+' : ''}{r.customGap.toFixed(3)}
                          </td>
                          <td style={{ padding: 6, textAlign: 'right' }}>
                            <button
                              className="tci-tab"
                              style={{ padding: '3px 8px', fontSize: 11 }}
                              onClick={(e) => { e.stopPropagation(); toggleCompare(r.ticker); }}
                            >
                              {pinned ? 'Pinned' : '+ Pin'}
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </section>

            <aside className="tci-card">
              {selectedIssuer ? (
                <div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 }}>
                    <div>
                      <h2 style={{ margin: 0, fontSize: 18 }}>{selectedIssuer.ticker} · {selectedIssuer.company_name}</h2>
                      <div style={{ fontSize: 12, color: 'var(--muted)', marginTop: 3 }}>
                        {selectedIssuer.sector} · {selectedIssuer.jurisdiction} ({selectedIssuer.csrd_wave})
                      </div>
                    </div>
                    <button
                      className="tci-tab active"
                      onClick={() => exportCompanyScorecardPng(selectedIssuer, selectedExcerpt)}
                      style={{ display: 'inline-flex', alignItems: 'center', gap: 5, fontSize: 12 }}
                    >
                      <Download size={13} /> PNG Card
                    </button>
                  </div>

                  {selectedExcerpt && (
                    <div style={{ marginTop: 12, padding: 11, background: 'var(--surface-alt)', borderRadius: 6, fontSize: 12 }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                        <strong style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
                          <FileText size={13} /> SEC {selectedExcerpt.form} ({selectedExcerpt.filing_date})
                        </strong>
                        {selectedExcerpt.sec_filing_url && (
                          <a
                            href={selectedExcerpt.sec_filing_url}
                            target="_blank"
                            rel="noreferrer"
                            style={{ color: 'var(--blue)', display: 'inline-flex', alignItems: 'center', gap: 3, fontSize: 11.5 }}
                          >
                            SEC Filing <ExternalLink size={11} />
                          </a>
                        )}
                      </div>
                      <p style={{ margin: 0, lineHeight: 1.5 }}>
                        {highlightClimateText(selectedExcerpt.excerpt || 'No climate passage excerpt cached.')}
                      </p>
                    </div>
                  )}

                  <div style={{ width: '100%', height: 190, marginTop: 14 }}>
                    <ResponsiveContainer>
                      <LineChart data={bundle.issuerHistory[selectedIssuer.ticker] ?? []}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="fiscal_year" />
                        <YAxis domain={[0, 1]} />
                        <Tooltip />
                        <Legend />
                        <Line type="monotone" dataKey="talk_rhetoric_score" name="Stance Talk" stroke="#9f1d35" strokeWidth={2} />
                        <Line type="monotone" dataKey="realized_action_score" name="Green Action" stroke="#0f766e" strokeWidth={2} />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              ) : (
                <div>Select an issuer row to inspect extracted filing evidence.</div>
              )}
            </aside>
          </div>
        </div>
      )}

      {bundle && activeTab === 'events' && (
        <div style={{ display: 'grid', gap: 16 }}>
          <section className="tci-card" style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: 12 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13 }}>
              <Play size={15} /> <strong>Policy Shock Replay Horizon:</strong> Day <code>{shockDay}</code>
              <input type="range" min={0} max={60} step={5} value={shockDay} onChange={(e) => setShockDay(Number(e.target.value))} />
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
              {POLICY_SHOCKS.map((s) => (
                <button key={s.date} className="tci-tab" style={{ fontSize: 11, padding: '4px 8px' }} onClick={() => setShockDay(s.day)}>
                  {s.date}: {s.label}
                </button>
              ))}
            </div>
          </section>

          <div className="tci-grid-2">
            <section className="tci-card">
              <h2 style={{ marginTop: 0, fontSize: 16, display: 'flex', alignItems: 'center', gap: 6 }}>
                <Activity size={16} /> Regulatory Milestone CARs [-20, +{shockDay}]
              </h2>
              <div style={{ width: '100%', height: 290 }}>
                <ResponsiveContainer>
                  <ComposedChart data={carPivot}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="rel_day" />
                    <YAxis unit="%" />
                    <Tooltip />
                    <Legend />
                    <ReferenceLine x={0} stroke="#334155" strokeDasharray="3 3" />
                    <ReferenceLine y={0} stroke="#94a3b8" />
                    <Area type="monotone" dataKey="credibleBand" name="Credible 95% CI" fill="#0f766e" fillOpacity={0.14} stroke="none" />
                    <Area type="monotone" dataKey="highGapBand" name="High-Gap 95% CI" fill="#9f1d35" fillOpacity={0.14} stroke="none" />
                    <Line type="monotone" dataKey="credible" name="Credible (Bottom Tercile)" stroke="#0f766e" dot={false} strokeWidth={2} />
                    <Line type="monotone" dataKey="highGap" name="High-Gap (Top Tercile)" stroke="#9f1d35" dot={false} strokeWidth={2} />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </section>

            <section className="tci-card">
              <h2 style={{ marginTop: 0, fontSize: 16 }}>
                Staggered DiD (EU CSRD Wave 1 · Pre-trend p = {bundle.didEventStudy[0]?.pre_trend_p.toFixed(3) ?? '--'})
              </h2>
              <div style={{ width: '100%', height: 290 }}>
                <ResponsiveContainer>
                  <ComposedChart data={didSeries}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="rel_k" />
                    <YAxis />
                    <Tooltip />
                    <ReferenceLine x={-1} stroke="#9f1d35" strokeDasharray="3 3" />
                    <ReferenceLine y={0} stroke="#94a3b8" />
                    <Area type="monotone" dataKey="ciBand" name="95% Confidence Band" fill="#1d4ed8" fillOpacity={0.16} stroke="none" />
                    <Line type="monotone" dataKey="beta" name="DiD Beta" stroke="#1d4ed8" strokeWidth={2} />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </section>
          </div>

          <section className="tci-card">
            <h2 style={{ marginTop: 0, fontSize: 16 }}>Jordà (2005) Local Projections (Horizons h = 0..4 Quarters)</h2>
            <div style={{ width: '100%', height: 220 }}>
              <ResponsiveContainer>
                <BarChart data={bundle.localProjections.filter((p) => p.outcome === 'fwd_drawdown_pct')}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="horizon" />
                  <YAxis />
                  <Tooltip />
                  <ReferenceLine y={0} stroke="#334155" />
                  <Bar dataKey="beta" name="Drawdown Response (pp)" fill="#1d4ed8" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>
        </div>
      )}

      {bundle && activeTab === 'portfolios' && (
        <div style={{ display: 'grid', gap: 16 }}>
          <section className="tci-card">
            <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12, marginBottom: 12 }}>
              <h2 style={{ margin: 0, fontSize: 16, display: 'flex', alignItems: 'center', gap: 6 }}>
                <TrendingUp size={16} /> Long Q1 (Credible) – Short Q5 (High-Gap) Equity Curve
              </h2>
              <label style={{ fontSize: 13, display: 'flex', alignItems: 'center', gap: 8 }}>
                One-Way Cost: <strong>{costBps} bps</strong>
                <input type="range" min={0} max={75} step={5} value={costBps} onChange={(e) => setCostBps(Number(e.target.value))} />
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

          <section className="tci-card">
            <h2 style={{ marginTop: 0, fontSize: 16, display: 'flex', alignItems: 'center', gap: 6 }}>
              <BarChart3 size={16} /> Quintile FF5+Mom Alphas (GRS F = {bundle.rTciSummary.grs_test.f_stat.toFixed(2)}, p = {bundle.rTciSummary.grs_test.p_value.toFixed(3)})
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
          <section className="tci-card">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
              <h2 style={{ margin: 0, fontSize: 16, display: 'flex', alignItems: 'center', gap: 6 }}>
                <Layers size={16} /> 64-Specification Multiverse Curve
                <TermTip tip={GLOSSARY.eb} />
              </h2>
              <select value={mvFilter} onChange={(e) => setMvFilter(e.target.value)} className="tci-input">
                <option value="ALL">All 64 Specifications</option>
                <option value="SIG">Significant Only (p &lt; 0.05)</option>
                <option value="SECYQ">Sector×Quarter FE + Controls</option>
                <option value="EB">Empirical-Bayes Shrunk Only</option>
              </select>
            </div>
            <div style={{ width: '100%', height: 270 }}>
              <ResponsiveContainer>
                <BarChart data={filteredMultiverse}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="rank" />
                  <YAxis />
                  <Tooltip />
                  <ReferenceLine y={0} stroke="#9f1d35" />
                  <Bar dataKey="beta" name="Point Estimate">
                    {filteredMultiverse.map((m) => (
                      <Cell key={m.spec_id} fill={m.p_value < 0.05 ? '#0f766e' : '#94a3b8'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>

          <div className="tci-grid-2">
            <section className="tci-card tci-table-wrap">
              <h2 style={{ marginTop: 0, fontSize: 16 }}>
                Double / Debiased Machine Learning (5-Fold)
                <TermTip tip={GLOSSARY.dml} />
              </h2>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
                <thead>
                  <tr style={{ borderBottom: '1px solid var(--text)', textAlign: 'left' }}>
                    <th style={{ padding: 6 }}>Outcome</th>
                    <th style={{ padding: 6, textAlign: 'right' }}>DML Theta</th>
                    <th style={{ padding: 6, textAlign: 'right' }}>Clustered SE</th>
                    <th style={{ padding: 6, textAlign: 'right' }}>p-value</th>
                  </tr>
                </thead>
                <tbody>
                  {bundle.dmlEstimates.map((d) => (
                    <tr key={d.outcome} style={{ borderBottom: '1px solid var(--border)' }}>
                      <td style={{ padding: 6 }}>{d.outcome}</td>
                      <td className="tci-num" style={{ padding: 6, textAlign: 'right', fontWeight: 600 }}>{d.theta_dml.toFixed(4)}</td>
                      <td className="tci-num" style={{ padding: 6, textAlign: 'right' }}>{d.se_clustered.toFixed(4)}</td>
                      <td className="tci-num" style={{ padding: 6, textAlign: 'right' }}>{d.p_value.toFixed(4)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>

            <section className="tci-card">
              <h2 style={{ marginTop: 0, fontSize: 16 }}>Subgroup CATE Heterogeneity</h2>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
                <thead>
                  <tr style={{ borderBottom: '1px solid var(--text)', textAlign: 'left' }}>
                    <th style={{ padding: 6 }}>Subgroup</th>
                    <th style={{ padding: 6, textAlign: 'right' }}>DD Beta</th>
                    <th style={{ padding: 6, textAlign: 'right' }}>NCSKEW Beta</th>
                    <th style={{ padding: 6, textAlign: 'right' }}>NCSKEW p</th>
                  </tr>
                </thead>
                <tbody>
                  {bundle.heterogeneityCates.map((h) => (
                    <tr key={h.subgroup} style={{ borderBottom: '1px solid var(--border)' }}>
                      <td style={{ padding: 6 }}>{h.subgroup}</td>
                      <td className="tci-num" style={{ padding: 6, textAlign: 'right' }}>{h.dd_beta.toFixed(3)}</td>
                      <td className="tci-num" style={{ padding: 6, textAlign: 'right', fontWeight: 600, color: h.ncskew_p < 0.05 ? 'var(--accent)' : 'inherit' }}>
                        {h.ncskew_beta.toFixed(3)}
                      </td>
                      <td className="tci-num" style={{ padding: 6, textAlign: 'right' }}>{h.ncskew_p.toFixed(4)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          </div>
        </div>
      )}

      {bundle && activeTab === 'methodology' && (
        <div style={{ display: 'grid', gap: 16 }}>
          <section className="tci-card">
            <h2 style={{ marginTop: 0, fontSize: 16, display: 'flex', alignItems: 'center', gap: 6 }}>
              <ShieldCheck size={16} /> Provenance &amp; Cross-Engine Parity
            </h2>
            <ul style={{ margin: 0, paddingLeft: 18, lineHeight: 1.75, fontSize: 13.5 }}>
              <li>SEC EDGAR Annual Filings: <strong>{bundle.provenance.stage01.n_annual_filings}</strong> filings across <strong>{bundle.provenance.stage01.n_issuers_with_filings}</strong> issuers (CapEx XBRL coverage: {(bundle.provenance.stage01.capex_coverage_share * 100).toFixed(1)}%).</li>
              <li>EPA GHGRP Facility Emissions Match: <strong>{(bundle.provenance.stage01b.emissions_matched_share * 100).toFixed(1)}%</strong>.</li>
              <li>Market Returns &amp; French 5F+Mom: <strong>{bundle.provenance.stage01c.n_issuers_with_prices}</strong> priced issuers ({bundle.provenance.stage01c.n_monthly_rows.toLocaleString()} issuer-months).</li>
              <li>R <code>fixest</code> vs. Stata Two-Way FE Parity <TermTip tip={GLOSSARY.twoway} />: R = <strong>{bundle.rTciSummary.fixest_fe_parity.beta.toFixed(4)}</strong> vs. Stata = <strong>{bundle.stataMain[1]?.beta.toFixed(4) ?? '--'}</strong>.</li>
            </ul>
            {refereeMode && (
              <div style={{ marginTop: 12, padding: 12, background: 'var(--surface-alt)', borderRadius: 6, fontSize: 12.5 }}>
                <strong>Referee Specification Equations:</strong>
                <div>Panel: <code>Y_&#123;i,t+1&#125; = β · GapZ_&#123;i,t&#125; + γ · CleanTech_&#123;i,t&#125; + α_i + δ_t + ε_&#123;i,t&#125;</code> (two-way clustered by issuer &amp; quarter).</div>
                <div>Fama–MacBeth cross-sectional slope: <strong>{bundle.rTciSummary.fama_macbeth.mean_slope_bps.toFixed(2)} bps/mo</strong> (t = {bundle.rTciSummary.fama_macbeth.t_stat.toFixed(2)}).</div>
              </div>
            )}
          </section>

          <section className="tci-card">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
              <h2 style={{ margin: 0, fontSize: 16, display: 'flex', alignItems: 'center', gap: 6 }}>
                <BookOpen size={16} /> BibTeX Citation
              </h2>
              <button onClick={copyBibtex} className="tci-tab" style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                <Copy size={13} /> {copiedBib ? 'Copied' : 'Copy BibTeX'}
              </button>
            </div>
            <pre style={{ margin: 0, padding: 12, background: 'var(--surface-alt)', borderRadius: 6, fontSize: 12, overflowX: 'auto' }}>
              {bibtexText}
            </pre>
          </section>
        </div>
      )}

      {bundle && activeTab === 'audit' && (
        <section className="tci-card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
            <div>
              <h2 style={{ margin: 0, fontSize: 16, display: 'flex', alignItems: 'center', gap: 6 }}>
                <CheckCircle2 size={16} /> Local Blind Human-Audit Annotation Lab
              </h2>
              <div style={{ fontSize: 12, color: 'var(--muted)' }}>
                Rated {Object.keys(auditRatings).length} / {bundle.auditPassages.length} blind SEC climate passages
                {auditCorr !== null ? ` · Live Pearson r vs. Auto Score = ${auditCorr.toFixed(3)}` : ''}
              </div>
            </div>
            <div style={{ display: 'flex', gap: 6 }}>
              <button className="tci-tab" disabled={Object.keys(auditRatings).length === 0} onClick={exportAuditCsv} style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                <Download size={13} /> Export CSV
              </button>
              <button className="tci-tab" disabled={auditIdx <= 0} onClick={() => setAuditIdx((i) => Math.max(0, i - 1))}>Prev</button>
              <button className="tci-tab" disabled={auditIdx >= bundle.auditPassages.length - 1} onClick={() => setAuditIdx((i) => Math.min(bundle.auditPassages.length - 1, i + 1))}>Next</button>
            </div>
          </div>

          {bundle.auditPassages[auditIdx] ? (
            <div>
              <div style={{ fontSize: 12, color: 'var(--muted)', marginBottom: 6 }}>
                Passage <strong>{bundle.auditPassages[auditIdx].audit_id}</strong> · {bundle.auditPassages[auditIdx].sector} · FY {bundle.auditPassages[auditIdx].fiscal_year}
              </div>
              <div style={{ padding: 14, background: 'var(--surface-alt)', borderRadius: 6, fontSize: 13.5, lineHeight: 1.55, marginBottom: 12 }}>
                {highlightClimateText(bundle.auditPassages[auditIdx].excerpt)}
              </div>
              <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
                <span style={{ fontSize: 13, fontWeight: 600 }}>Human Rhetoric Rating (1 = Concrete Action, 5 = Pure Cheap Talk):</span>
                {[1, 2, 3, 4, 5].map((score) => {
                  const id = bundle.auditPassages[auditIdx].audit_id;
                  const active = auditRatings[id] === score;
                  return (
                    <button
                      key={score}
                      className={`tci-tab ${active ? 'active' : ''}`}
                      onClick={() => {
                        setAuditRatings((prev) => ({ ...prev, [id]: score }));
                        if (auditIdx < bundle.auditPassages.length - 1) setAuditIdx((i) => i + 1);
                      }}
                    >
                      {score}
                    </button>
                  );
                })}
              </div>
            </div>
          ) : (
            <div>No blind audit passages loaded.</div>
          )}
        </section>
      )}
    </div>
  );
}
