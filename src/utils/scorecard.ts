import type { IssuerExcerpt, IssuerRank } from '../types';

export function exportCompanyScorecardPng(issuer: IssuerRank, excerpt?: IssuerExcerpt | null): void {
  const canvas = document.createElement('canvas');
  canvas.width = 1200;
  canvas.height = 630;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;

  // Clean editorial background
  ctx.fillStyle = '#f8f6f2';
  ctx.fillRect(0, 0, 1200, 630);

  // Top accent bar
  ctx.fillStyle = '#9f1d35';
  ctx.fillRect(0, 0, 1200, 10);

  // Header
  ctx.fillStyle = '#8c6b2a';
  ctx.font = 'bold 16px sans-serif';
  ctx.fillText('MERIDIAN TRANSITION CREDIBILITY · CORPORATE SCORECARD', 48, 56);

  ctx.fillStyle = '#141414';
  ctx.font = 'bold 42px Georgia, serif';
  ctx.fillText(`${issuer.ticker} · ${issuer.company_name}`, 48, 112);

  ctx.fillStyle = '#5a544c';
  ctx.font = '20px sans-serif';
  ctx.fillText(`Sector: ${issuer.sector}   |   Jurisdiction: ${issuer.jurisdiction} (${issuer.csrd_wave})`, 48, 148);

  // Metric cards
  const metrics = [
    { label: 'TCI Score (0–100)', value: issuer.tci_score.toFixed(1), color: issuer.tci_score >= 60 ? '#0f766e' : '#9f1d35' },
    { label: 'Talk–Action Gap', value: `${issuer.talk_action_gap >= 0 ? '+' : ''}${issuer.talk_action_gap.toFixed(3)}`, color: issuer.talk_action_gap > 0 ? '#9f1d35' : '#0f766e' },
    { label: 'Green Action Index', value: `${(issuer.realized_action_score * 100).toFixed(1)}%`, color: '#1d4ed8' },
    { label: 'Fwd 12M Drawdown', value: issuer.fwd_drawdown_pct !== null ? `-${issuer.fwd_drawdown_pct.toFixed(1)}%` : '--', color: '#141414' },
  ];

  metrics.forEach((m, idx) => {
    const x = 48 + idx * 280;
    const y = 186;
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(x, y, 256, 130);
    ctx.strokeStyle = '#d8d1c5';
    ctx.lineWidth = 2;
    ctx.strokeRect(x, y, 256, 130);

    ctx.fillStyle = '#5a544c';
    ctx.font = '16px sans-serif';
    ctx.fillText(m.label, x + 20, y + 36);

    ctx.fillStyle = m.color;
    ctx.font = 'bold 38px sans-serif';
    ctx.fillText(m.value, x + 20, y + 96);
  });

  // Excerpt box
  ctx.fillStyle = '#ffffff';
  ctx.fillRect(48, 344, 1104, 195);
  ctx.strokeStyle = '#d8d1c5';
  ctx.strokeRect(48, 344, 1104, 195);

  ctx.fillStyle = '#141414';
  ctx.font = 'bold 16px sans-serif';
  ctx.fillText(
    excerpt ? `SEC ${excerpt.form} (${excerpt.filing_date}) — Extracted Climate Passage` : 'SEC EDGAR Filing Evidence',
    70,
    378
  );

  ctx.fillStyle = '#334155';
  ctx.font = '17px Georgia, serif';
  const raw = (excerpt?.excerpt || 'Verified against SEC EDGAR 10-K/20-F disclosures and XBRL capital expenditures.').slice(0, 320);
  const words = raw.split(' ');
  let line = '';
  let lineY = 415;
  for (const w of words) {
    const test = line ? `${line} ${w}` : w;
    if (ctx.measureText(test).width > 1050) {
      ctx.fillText(line, 70, lineY);
      line = w;
      lineY += 28;
      if (lineY > 515) break;
    } else {
      line = test;
    }
  }
  if (line && lineY <= 515) ctx.fillText(`${line}...`, 70, lineY);

  // Footer
  ctx.fillStyle = '#5a544c';
  ctx.font = '15px sans-serif';
  ctx.fillText(
    'Source: Sarkodie, S. A. (2026), El99Link Research and Technologies LTD · ORCID: 0000-0001-5035-5983',
    48,
    592
  );

  const link = document.createElement('a');
  link.download = `${issuer.ticker}_transition_credibility_scorecard.png`;
  link.href = canvas.toDataURL('image/png');
  link.click();
}

export function exportCsvRows(rows: IssuerRank[], filename = 'meridian_transition_credibility_ranking.csv'): void {
  const headers = ['ticker', 'company_name', 'sector', 'jurisdiction', 'csrd_wave', 'tci_score', 'talk_rhetoric_score', 'realized_action_score', 'talk_action_gap', 'fwd_drawdown_pct', 'ncskew'];
  const lines = [
    headers.join(','),
    ...rows.map((r) =>
      [
        r.ticker,
        `"${r.company_name.replace(/"/g, '""')}"`,
        `"${r.sector}"`,
        r.jurisdiction,
        r.csrd_wave,
        r.tci_score.toFixed(2),
        r.talk_rhetoric_score.toFixed(4),
        r.realized_action_score.toFixed(4),
        r.talk_action_gap.toFixed(4),
        r.fwd_drawdown_pct !== null ? r.fwd_drawdown_pct.toFixed(2) : '',
        r.ncskew !== null ? r.ncskew.toFixed(4) : '',
      ].join(',')
    ),
  ];
  const blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}
