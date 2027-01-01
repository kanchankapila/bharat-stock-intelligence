/**
 * What stored data says about a held stock, worked out on every read so it cannot go stale the way a written note does.
 * Facts and existing rules only: no score, no verdict, nothing that changes a ranking. Read by PortfolioTrackerPage.tsx.
 */
import { dbAll } from './dbAsync';
import { loadLiveQuotes } from './liveQuotes';
import { istDay, MONTHS } from './planEvents';
import { fetchEntryBlocks } from './planGuard';
import { fetchTradeFacts, safe } from './tradeFacts';
import { NOT_SAME_DAY_SQL, plainRating, rankLabel } from '../lib/shortlist';

/** Position cap and event caution from the trade-desk skill. */
const MAX_WEIGHT_PCT = 10;
const RESULTS_SOON_DAYS = 14;

interface Results { periodEnd: string; filedAt: string | Date; revenue: number | null; pat: number | null; revenueAgo: number | null; patAgo: number | null }
interface Levels { avg50: number; low: number; high: number; sessions?: number }
/** Null means not known, which is reported as such, never as a pass. `rankedFor` null: the ranking could not be read. */
export interface HoldingFacts {
  core: boolean | null; rating: string | null; rank: number | null; of: number | null; rankedFor: string | null;
  /** The newest quarter in NSE's list of filings, which can be ahead of the figures read from them. */
  results: Results | null; newestFiled: string | null; newestFiledAt: string | Date | null; barDate: string | null; nextResultDate: string | null; levels: Levels | null; block: string | null;
}
export interface HoldingStatus { facts: string[]; against: string[]; unchecked: string[]; newResultsSinceNote: boolean }

const quarter = (v: string | Date) => { const [y, m] = istDay(v)!.split('-'); return `${MONTHS[Number(m) - 1]} ${y}`; };
const date = (v: string | Date) => `${Number(istDay(v)!.slice(8))} ${quarter(v)}`;
const cr = (v: number) => `₹${Math.round(Math.abs(v)).toLocaleString('en-IN')} cr`;
const rs = (v: number) => `₹${v.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const earned = (v: number) => `${v < 0 ? 'loss' : 'profit'} ${cr(v)}`;

/** Pure: the sentences shown under a holding. `notedAt` is the row's last edit, so a partial sale also counts as one. */
export function holdingStatus(
  f: HoldingFacts, c: { price: number | null; weightPct: number | null; notedAt: string | Date; today: string },
): HoldingStatus {
  const facts: string[] = [], against: string[] = [], unchecked: string[] = [];
  const r = f.results, unread = f.newestFiled != null && (!r || f.newestFiled > r.periodEnd);

  if (c.weightPct == null) unchecked.push('share of holdings');
  else if (c.weightPct > MAX_WEIGHT_PCT) against.push(`It is ${Math.round(c.weightPct)}% of these holdings (cash not counted); our limit for one stock is ${MAX_WEIGHT_PCT}% of all your capital.`);

  const results: string[] = [];
  if (unread) results.push(`Results to ${quarter(f.newestFiled!)} are out; their figures are not read yet.`);
  if (r?.revenue != null && r.pat != null) {
    const ago = r.revenueAgo != null && r.patAgo != null;
    results.push(`Results to ${quarter(r.periodEnd)}, filed ${date(r.filedAt)}: sales ${cr(r.revenue)}${ago ? ` (${cr(r.revenueAgo!)} a year ago)` : ''}, `
      + `${earned(r.pat)}${ago ? ` (${r.pat >= 0 && r.patAgo! >= 0 ? cr(r.patAgo!) : earned(r.patAgo!)} a year ago).` : '; no like-for-like figure from a year ago.'}`);
  } else if (!unread) unchecked.push('results');
  if (f.nextResultDate) results.push(`Next results expected ${date(f.nextResultDate)}.`);
  if (results.length) facts.push(results.join(' '));

  const rating = plainRating(f.rating);
  if (f.core == null || f.rankedFor == null) unchecked.push('tradeable list and rating');
  else {
    facts.push(`System rating: ${f.rank == null ? 'not ranked' : `${rating ?? 'none for days or weeks'}, ${rankLabel(f.rank, f.of)}`}, for ${date(f.rankedFor)}. No proven edge.`);
    if (!f.core) against.push('It is outside our tradeable list (₹5 cr traded a day, ₹15 a share, not on an exchange watch list).');
    else if (rating !== 'Buy') against.push(rating ? `Our system rates it ${rating}, not Buy.` : 'Our system has no rating for it.');
  }
  if (f.block) against.push(`${f.block}.`);
  // Known limit: fetchEntryBlocks logs a failed read of bonus and split announcements but does not report it here.
  else if (!f.barDate) unchecked.push('price band');
  if (!f.nextResultDate) unchecked.push('next results date');
  else if (Date.parse(f.nextResultDate) - Date.parse(c.today) <= RESULTS_SOON_DAYS * 864e5) {
    against.push(`Results are expected on ${date(f.nextResultDate)}, and a stop-loss does not protect against a gap.`);
  }

  const l = f.levels;
  if (!l || c.price == null) unchecked.push('price levels');
  else {
    const span = (l.sessions ?? 250) >= 240 ? '52-week' : `${l.sessions}-session`;
    const gap = (v: number) => `${Math.abs(Math.round((c.price! / v - 1) * 100))}% ${c.price! >= v ? 'above' : 'below'} its`;
    facts.push(`Price is ${c.price >= l.avg50 ? 'above' : 'below'} its 50-day average (${rs(l.avg50)}), ${gap(l.low)} ${span} low (${rs(l.low)}) and ${gap(l.high)} high (${rs(l.high)}).`);
  }
  const filedAt = f.newestFiledAt ?? r?.filedAt;
  return { facts, against, unchecked, newResultsSinceNote: filedAt != null && new Date(filedAt) > new Date(c.notedAt) };
}

export async function fetchHoldingFacts(symbols: string[]): Promise<Map<string, HoldingFacts>> {
  if (!symbols.length) return new Map();
  const read = async (label: string, sql: string, params: unknown[]) =>
    new Map((await safe(`holding ${label}`, () => dbAll<Record<string, any>>(sql, params))).map((r) => [r.symbol, r] as const));
  const live = await loadLiveQuotes();
  const [status, results, levels, trade, blocks] = await Promise.all([
    read('rating', `
      SELECT n.symbol, n.core_universe AS core, r.rating, r.rank, r.of,
             (SELECT max(computed_at) FROM unified_recommendations) AS ranked_for
        FROM nse_stocks n LEFT JOIN (
          SELECT symbol, CASE WHEN ${NOT_SAME_DAY_SQL} THEN classification END AS rating,
                 (row_number() OVER (ORDER BY unified_score DESC, symbol))::int AS rank, (count(*) OVER ())::int AS of
            FROM unified_recommendations WHERE computed_at = (SELECT max(computed_at) FROM unified_recommendations)
             AND unified_score IS NOT NULL AND unified_score <> 'NaN'::float8) r ON r.symbol = n.symbol
       WHERE n.symbol = ANY(?)`, [symbols]),
    // A year ago on the same statement basis only: consolidated against standalone is not growth.
    read('results', `
      SELECT s.symbol, CAST(f.period_end AS TEXT) AS period_end, f.broadcast_ts AS filed_at, f.revenue, f.pat,
             p.revenue AS revenue_ago, p.pat AS pat_ago, CAST(n.period_end AS TEXT) AS newest_filed, n.broadcast_ts AS newest_filed_at
        FROM unnest(?::text[]) AS s(symbol)
        LEFT JOIN LATERAL (SELECT * FROM nse_filing_financials WHERE symbol = s.symbol AND revenue IS NOT NULL AND pat IS NOT NULL
                            ORDER BY period_end DESC, consolidated DESC, broadcast_ts DESC LIMIT 1) f ON true
        LEFT JOIN LATERAL (SELECT revenue, pat FROM nse_filing_financials WHERE symbol = s.symbol AND consolidated = f.consolidated
                              AND period_end = (f.period_end - interval '1 year')::date
                            ORDER BY broadcast_ts DESC LIMIT 1) p ON true
        LEFT JOIN LATERAL (SELECT period_end, broadcast_ts FROM nse_results_filings WHERE symbol = s.symbol AND period_end IS NOT NULL
                            ORDER BY period_end DESC, broadcast_ts DESC NULLS LAST LIMIT 1) n ON true`, [symbols]),
    read('price levels', `
      SELECT symbol, avg(close) FILTER (WHERE rn <= 50) AS avg50, min(low) AS low, max(high) AS high, count(*)::int AS sessions
        FROM (SELECT symbol, close, low, high, row_number() OVER (PARTITION BY symbol ORDER BY date DESC) AS rn
                FROM stock_ohlcv WHERE symbol = ANY(?) AND date >= current_date - 365 AND COALESCE(is_suspect, 0) = 0) b
       GROUP BY symbol`, [symbols]),
    fetchTradeFacts(symbols),
    fetchEntryBlocks(symbols, live),
  ]);
  return new Map(symbols.map((s) => {
    const a = status.get(s), r = results.get(s), l = levels.get(s);
    return [s, {
      core: a?.core ?? null, rating: a?.rating ?? null, rank: a?.rank ?? null, of: a?.of ?? null, rankedFor: a?.ranked_for ?? null,
      results: r?.period_end ? { periodEnd: r.period_end, filedAt: r.filed_at, revenue: r.revenue, pat: r.pat, revenueAgo: r.revenue_ago, patAgo: r.pat_ago } : null,
      newestFiled: r?.newest_filed ?? null, newestFiledAt: r?.newest_filed_at ?? null, barDate: trade.get(s)?.lastBarDate ?? null, nextResultDate: trade.get(s)?.nextResultDate ?? null,
      levels: l ? { avg50: l.avg50, low: l.low, high: l.high, sessions: l.sessions } : null, block: blocks.get(s)?.label ?? null,
    }];
  }));
}
