import { useEffect, useState } from 'react';

interface IssuerRank {
  ticker: string;
  company_name: string;
  sector: string;
  tci_score: number;
  talk_action_gap: number;
  green_capex_share: number;
  fwd_drawdown_pct: number;
}

interface TciBundle {
  rTciSummary: {
    n_issuers: number;
    annualized_ls_spread_pct: number;
    ls_t_stat: number;
    issuer_ranking: IssuerRank[];
  };
}

export default function App() {
  const [bundle, setBundle] = useState<TciBundle | null>(null);

  useEffect(() => {
    const base = import.meta.env.BASE_URL || './';
    fetch(`${base}data/tci_bundle.json`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => setBundle(d))
      .catch(() => setBundle(null));
  }, []);

  return (
    <div style={{ maxWidth: 1080, margin: '0 auto', padding: '24px' }}>
      <header style={{ borderBottom: '2px solid #9f1d35', paddingBottom: 14, marginBottom: 20 }}>
        <div style={{ fontSize: 12, fontWeight: 700, color: '#8c6b2a', letterSpacing: '0.08em' }}>
          MERIDIAN TRANSITION CREDIBILITY · MODEL #3 COMPANION
        </div>
        <h1 style={{ margin: '6px 0 4px', fontSize: 24 }}>
          Talk–Action Gaps in Corporate Decarbonization &amp; Equity Drawdown Risk
        </h1>
        <div style={{ fontSize: 13, color: '#4a4640' }}>
          Samuel Asumadu Sarkodie · Independent Researcher · ORCID: 0000-0001-5035-5983
        </div>
      </header>

      {!bundle ? (
        <div style={{ padding: 20, background: '#fff', border: '1px solid #d8d1c5', borderRadius: 6 }}>
          Run <code>.\run_pipeline.ps1</code> to populate <code>public/data/tci_bundle.json</code>.
        </div>
      ) : (
        <div style={{ display: 'grid', gap: 20 }}>
          <section style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(200px,1fr))', gap: 12 }}>
            <div style={{ background: '#fff', padding: 14, border: '1px solid #d8d1c5', borderRadius: 6 }}>
              <div style={{ fontSize: 12, color: '#5a544c' }}>Corporate Issuers</div>
              <div style={{ fontSize: 22, fontWeight: 700 }}>{bundle.rTciSummary.n_issuers} Listed Firms</div>
            </div>
            <div style={{ background: '#fff', padding: 14, border: '1px solid #d8d1c5', borderRadius: 6 }}>
              <div style={{ fontSize: 12, color: '#5a544c' }}>Q1–Q5 Credibility Alpha Spread</div>
              <div style={{ fontSize: 22, fontWeight: 700, color: '#0f766e' }}>
                +{bundle.rTciSummary.annualized_ls_spread_pct.toFixed(2)}%/yr (t={bundle.rTciSummary.ls_t_stat.toFixed(2)})
              </div>
            </div>
          </section>

          <section style={{ background: '#fff', padding: 16, border: '1px solid #d8d1c5', borderRadius: 6 }}>
            <h2 style={{ marginTop: 0, fontSize: 17 }}>Highest Corporate Talk–Action Gaps (Sample Ranking)</h2>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
              <thead>
                <tr style={{ borderBottom: '1px solid #141414', textAlign: 'left' }}>
                  <th style={{ padding: 6 }}>Issuer</th>
                  <th style={{ padding: 6 }}>Sector</th>
                  <th style={{ padding: 6, textAlign: 'right' }}>TCI Score</th>
                  <th style={{ padding: 6, textAlign: 'right' }}>Green CapEx</th>
                  <th style={{ padding: 6, textAlign: 'right' }}>Talk–Action Gap</th>
                  <th style={{ padding: 6, textAlign: 'right' }}>Fwd Drawdown</th>
                </tr>
              </thead>
              <tbody>
                {bundle.rTciSummary.issuer_ranking.slice(0, 10).map((r) => (
                  <tr key={r.ticker} style={{ borderBottom: '1px solid #eee' }}>
                    <td style={{ padding: 6 }}>{r.ticker} · {r.company_name}</td>
                    <td style={{ padding: 6 }}>{r.sector}</td>
                    <td style={{ padding: 6, textAlign: 'right' }}>{r.tci_score.toFixed(1)}</td>
                    <td style={{ padding: 6, textAlign: 'right' }}>{(r.green_capex_share * 100).toFixed(1)}%</td>
                    <td style={{ padding: 6, textAlign: 'right', color: '#9f1d35', fontWeight: 600 }}>
                      {r.talk_action_gap >= 0 ? '+' : ''}{r.talk_action_gap.toFixed(3)}
                    </td>
                    <td style={{ padding: 6, textAlign: 'right' }}>-{r.fwd_drawdown_pct.toFixed(1)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        </div>
      )}
    </div>
  );
}
