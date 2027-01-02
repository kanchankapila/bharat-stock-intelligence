// Tradability and risk facts beside a plan (server: src/server/tradeFacts.ts). Facts, not a score:
// every line says what the data shows and, when the server sent nothing, "not reported".

export type FactTone = 'warn' | 'ok' | 'muted';
export interface FactLine { key: string; label: string; text: string; tone: FactTone }

const NR = 'not reported';
const IST_MS = 19_800_000;
const fin = (v: unknown): number | null => {
  const x = typeof v === 'string' ? Number(v) : v;
  return typeof x === 'number' && Number.isFinite(x) ? x : null;
};
const istDay = (v: unknown): string | null => {
  if (v == null) return null;
  const t = new Date(v instanceof Date ? v : String(v)).getTime();
  return Number.isFinite(t) ? new Date(t + IST_MS).toISOString().slice(0, 10) : null;
};

const pct1 = (v: number) => `${v > 0 ? '+' : ''}${v.toFixed(1)}%`;

/**
 * The tested case only (measured in research/out/edge-diagnosis-20261228/output-rise-caution.txt): a liquid stock that beat
 * the average one by 3 points in a session, with no results in the last 20. Null when anything is missing.
 */
export function riseCaution(r: any): string | null {
  const over = fin(r?.stockPct) == null || fin(r?.marketPct) == null ? null : r.stockPct - r.marketPct;
  if (over == null || over < 3 || !r.liquid || r.recentResults !== false) return null;
  return `Rose ${over.toFixed(1)} points more than the average stock on ${r.date}, no recent results: such stocks tended to lag over the next 3 sessions`;
}

/** Information only: bought after such a day, shares did no better than similar ones (docs/audits/2027-01-02-delivery-jump.md). */
export function deliveryNote(d: any): string | null {
  const times = fin(d?.times), move = fin(d?.movePct);
  if (times == null || times < 3) return null;
  const day = new Date(`${d.date}T00:00:00Z`).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', timeZone: 'UTC' });
  const price = move == null ? '' : Math.abs(move) < 0.05 ? ', price unchanged' : `, price ${move > 0 ? 'up' : 'down'} ${Math.abs(move).toFixed(1)}%`;
  return `Delivery on ${day} was ${times < 5 ? Number(times.toFixed(1)) : Math.round(times)} times its usual level${price}. Check the news.`;
}

function entryMid(p: any): number | null {
  const lo = fin(p.entry_zone_low), hi = fin(p.entry_zone_high);
  return lo != null && hi != null ? (lo + hi) / 2 : lo ?? hi;
}

export function tradeFactLines(p: any, costPct: number | null | undefined): FactLine[] {
  const f = p.tradeFacts;
  const lines: FactLine[] = [];
  const add = (key: string, label: string, text: string, tone: FactTone) => lines.push({ key, label, text, tone });

  const lc = p.liveCheck;
  const long = p.classification === 'Buy' || p.classification === 'Strong Buy';
  if (!long) add('today', 'Plan today', `No live check: plans are long-only, this row is ${p.classification ?? 'unrated'}`, 'muted');
  else if (lc === undefined) add('today', 'Plan today', NR, 'muted');
  else if (lc === null) add('today', 'Plan today', 'Checked once the next session opens', 'muted');
  else add('today', 'Plan today', lc.label, lc.invalidated ? 'warn' : 'ok');

  if (!f) add('band', 'Price band', NR, 'muted');
  else if (!f.lastBarDate) add('band', 'Price band', 'No clean daily bar in 15 days', 'muted');
  else if (f.circuitLock === 'UPPER') add('band', 'Price band', `Locked at upper circuit on ${f.lastBarDate}${long ? ': buy orders may not have filled' : ''}`, 'warn');
  else if (f.circuitLock === 'LOWER') add('band', 'Price band', `Locked at lower circuit on ${f.lastBarDate}: sell orders may not have filled`, 'warn');
  else add('band', 'Price band', `Not band-locked on ${f.lastBarDate} (last daily bar)`, 'ok');

  const r = f?.rise;
  if (long && !r) add('rise', 'Last session', NR, 'muted');
  else if (long && riseCaution(r)) add('rise', 'Last session',
    `${pct1(r.stockPct)} on ${r.date}, ${(r.stockPct - r.marketPct).toFixed(1)} points more than the average stock, with no results in 20 sessions (filings read to ${r.resultsReadTo}). `
      + 'Since 2024 such stocks, bought the next morning, trailed the average by 0.38% over 3 sessions before costs; 58% trailed.', 'warn');
  else if (long) add('rise', 'Last session',
    `${pct1(r.stockPct)} on ${r.date}, average stock ${pct1(r.marketPct)}${r.recentResults == null ? ' · results dates not reported' : ''}`,
    r.recentResults == null ? 'muted' : 'ok');

  if (!f || f.onAsm == null) add('surveillance', 'Surveillance', NR, 'muted');
  else if (f.onAsm) add('surveillance', 'Surveillance', "On NSE's ASM list", 'warn');
  else if (fin(f.gsmStage)) add('surveillance', 'Surveillance', `GSM stage ${f.gsmStage}`, 'warn');
  else add('surveillance', 'Surveillance', 'Not on ASM or GSM', 'ok');

  const cr = fin(f?.medianTradedCr);
  if (cr == null) add('value', 'Daily value traded', NR, 'muted');
  else add('value', 'Daily value traded',
    `₹${cr.toFixed(1)} cr a day (median, ${f.tradedSessions ?? '?'} sessions to ${f.tradedAsOf ?? 'date not reported'})`
      + (cr < 5 ? ' · below the ₹5 cr floor' : ''), cr < 5 ? 'warn' : 'ok');

  const mid = entryMid(p), stop = fin(p.stop_loss), t1 = fin(p.target_1);
  if (mid == null || stop == null || mid <= 0) add('stop', 'Stop distance', NR, 'muted');
  else {
    const pct = Math.abs(mid - stop) / mid * 100;
    const hv = fin(f?.hv20);
    if (hv == null || hv <= 0) add('stop', 'Stop distance', `${pct.toFixed(2)}% from entry mid · volatility not reported`, 'muted');
    else {
      const mult = pct / (hv / Math.sqrt(252));
      add('stop', 'Stop distance', `${pct.toFixed(2)}% from entry mid · ${mult.toFixed(1)} × daily σ (20-day)`, mult < 1 ? 'warn' : 'ok');
    }
  }

  if (mid == null || t1 == null || mid <= 0) add('target', 'Target 1', NR, 'muted');
  else {
    const gross = Math.abs(t1 - mid) / mid * 100;
    const cost = fin(costPct);
    if (cost == null) add('target', 'Target 1', `${gross.toFixed(2)}% gross · cost not reported`, 'muted');
    else {
      const net = gross - cost;
      add('target', 'Target 1', `${gross.toFixed(2)}% gross · ${net.toFixed(2)}% after ${cost}% round trip`, net <= 0 ? 'warn' : 'ok');
    }
  }

  if (!f) add('results', 'Next results', NR, 'muted');
  else if (!f.resultSnapshotDate) add('results', 'Next results', 'Not in the results calendar', 'muted');
  else if (!f.nextResultDate) add('results', 'Next results', `No date ahead (calendar of ${f.resultSnapshotDate})`, 'ok');
  else {
    const until = istDay(p.valid_until);
    const where = until == null ? '' : f.nextResultDate <= until ? ', inside the plan' : ', after the plan ends';
    add('results', 'Next results', `${f.nextResultDate}${where} (calendar of ${f.resultSnapshotDate})`,
      until != null && f.nextResultDate <= until ? 'warn' : 'ok');
  }

  const ev = p.planEvents;
  if (ev === undefined) add('events', 'Before plan ends', NR, 'muted');
  else if (!ev.length) add('events', 'Before plan ends', 'No ex-date or F&O expiry', 'ok');
  else add('events', 'Before plan ends', ev.join(' · '), 'warn');

  const news = p.eventRisk;
  if (news === undefined) add('news', 'Bearish high-impact news', NR, 'muted');
  else if (!news.length) add('news', 'Bearish high-impact news', 'None since publication', 'ok');
  else add('news', 'Bearish high-impact news', news.join(' · '), 'warn');

  if (p.planStatus === 'EXPIRED') {
    for (const l of lines) {
      if ((l.key === 'stop' || l.key === 'target') && l.text !== NR) { l.text = `Expired plan · ${l.text}`; l.tone = 'muted'; }
    }
  }
  return lines;
}
