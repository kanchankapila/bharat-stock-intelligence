/**
 * Insights computed from one snapshot of tl_sector_snapshots (Trendlyne sector / industry / index map, AF-20261212-10).
 *
 * Pure functions, no database: the router loads the rows and these decide what they mean. Everything here is a
 * statement about the stored snapshot, never a forecast. The measured record (measurement.md) says sector-relative
 * returns rank a reversal, not a continuation, so the quadrant below is a DESCRIPTION of where a sector sits against
 * the benchmark, and is labelled that way on screen.
 */
export const PERIODS = ['1d', '1w', '1m', '3m', '6m', '1y'] as const;
export type Period = (typeof PERIODS)[number];
export type LongPeriod = Period | '3y' | '5y' | '10y';
export type Breadth = { adv: number; dec: number };

export interface TlRow {
  level: 'sector' | 'industry' | 'index';
  tlId: number;
  name: string;
  parentSector: string | null;
  nseCode: string | null;
  companiesCount: number | null;
  chg: Record<LongPeriod, number | null>;
  breadth: Record<'1d' | '1w' | '1m' | '3m' | '1y', Breadth | null>;
  score: number | null;
  pe: number | null;
  peg: number | null;
  pb: number | null;
  roe: number | null;
  divYield: number | null;
  salesYoy: number | null;
  profitYoy: number | null;
  price: number | null;
  high52: number | null;
  low52: number | null;
}

export type Quadrant = 'Leading' | 'Weakening' | 'Improving' | 'Lagging';
export type FlagCode =
  | 'narrow_rally' | 'broad_rally' | 'broad_selloff' | 'hidden_strength'
  | 'price_ahead_of_earnings' | 'earnings_ahead_of_price';

export const FLAG_TEXT: Record<FlagCode, string> = {
  narrow_rally: 'Up on the week but fewer than 40% of its stocks are: a few large names carry it',
  broad_rally: 'Up on the week with more than 65% of its stocks rising: a broad move',
  broad_selloff: 'Down on the week with fewer than 35% of its stocks rising: a broad sell-off',
  hidden_strength: 'Down on the week but more than 55% of its stocks rose: a few heavy names are dragging it',
  price_ahead_of_earnings: 'Up 10%+ in 3 months while latest-quarter profit is down year on year',
  earnings_ahead_of_price: 'Latest-quarter profit up 20%+ year on year while the 6-month price change is flat or negative',
};

const BREADTH_MIN_COMPANIES = 8;
const WEEKS_PER_MONTH = 4.345;

export function breadthRatio(b: Breadth | null | undefined): number | null {
  if (!b) return null;
  const n = b.adv + b.dec;
  return n > 0 ? b.adv / n : null;
}

export function relative(row: TlRow, bench: TlRow | null, p: Period): number | null {
  const a = row.chg[p];
  const b = bench?.chg[p] ?? null;
  return a != null && b != null ? +(a - b).toFixed(2) : null;
}

/** x: 1-month return minus the benchmark's. y: the last week's excess return minus the month's average weekly excess pace. */
export function rotationPoint(row: TlRow, bench: TlRow | null): { x: number; y: number; quadrant: Quadrant } | null {
  const x = relative(row, bench, '1m');
  const w = relative(row, bench, '1w');
  if (x == null || w == null) return null;
  const y = +(w - x / WEEKS_PER_MONTH).toFixed(2);
  const quadrant: Quadrant = x >= 0 ? (y >= 0 ? 'Leading' : 'Weakening') : (y >= 0 ? 'Improving' : 'Lagging');
  return { x, y, quadrant };
}

export function flagsFor(row: TlRow): FlagCode[] {
  const out: FlagCode[] = [];
  const r = breadthRatio(row.breadth['1w']);
  const w = row.chg['1w'];
  if (r != null && w != null && (row.companiesCount ?? 0) >= BREADTH_MIN_COMPANIES) {
    if (w > 0 && r < 0.4) out.push('narrow_rally');
    else if (w > 0 && r > 0.65) out.push('broad_rally');
    else if (w < 0 && r < 0.35) out.push('broad_selloff');
    else if (w < 0 && r > 0.55) out.push('hidden_strength');
  }
  const m3 = row.chg['3m'];
  const m6 = row.chg['6m'];
  if (row.profitYoy != null) {
    if (m3 != null && m3 >= 10 && row.profitYoy < 0) out.push('price_ahead_of_earnings');
    if (m6 != null && m6 <= 0 && row.profitYoy >= 20) out.push('earnings_ahead_of_price');
  }
  return out;
}

/** 1 = best. Ties share the lower rank number; rows with no value are left out. */
export function ranks(rows: TlRow[], p: Period): Map<number, number> {
  const have = rows.filter((r) => r.chg[p] != null).sort((a, b) => (b.chg[p] as number) - (a.chg[p] as number));
  const out = new Map<number, number>();
  have.forEach((r, i) => {
    out.set(r.tlId, i > 0 && have[i - 1].chg[p] === r.chg[p] ? (out.get(have[i - 1].tlId) as number) : i + 1);
  });
  return out;
}

export interface EnrichedRow extends TlRow {
  rel: Record<Period, number | null>;
  breadthRatio: Record<'1d' | '1w' | '1m' | '3m' | '1y', number | null>;
  rank: Record<Period, number | null>;
  rankChange1w: number | null;
  rotation: { x: number; y: number; quadrant: Quadrant } | null;
  flags: FlagCode[];
}

function enrich(rows: TlRow[], bench: TlRow | null, prev: TlRow[] | null): EnrichedRow[] {
  const rk = Object.fromEntries(PERIODS.map((p) => [p, ranks(rows, p)])) as Record<Period, Map<number, number>>;
  const prevRank = prev ? ranks(prev, '1w') : null;
  return rows.map((r) => ({
    ...r,
    rel: Object.fromEntries(PERIODS.map((p) => [p, relative(r, bench, p)])) as EnrichedRow['rel'],
    breadthRatio: Object.fromEntries((['1d', '1w', '1m', '3m', '1y'] as const).map((p) => [p, breadthRatio(r.breadth[p])])) as EnrichedRow['breadthRatio'],
    rank: Object.fromEntries(PERIODS.map((p) => [p, rk[p].get(r.tlId) ?? null])) as EnrichedRow['rank'],
    rankChange1w: prevRank && prevRank.has(r.tlId) && rk['1w'].has(r.tlId) ? (prevRank.get(r.tlId) as number) - (rk['1w'].get(r.tlId) as number) : null,
    rotation: rotationPoint(r, bench),
    flags: flagsFor(r),
  }));
}

export interface TlSectorMap {
  benchmark: { name: string; chg: TlRow['chg'] } | null;
  sectors: EnrichedRow[];
  industries: EnrichedRow[];
  indices: EnrichedRow[];
  summary: {
    sectorsUp1d: number; sectorCount: number;
    leaders1w: string[]; laggards1w: string[];
    accelerating: string[]; narrow: string[]; hidden: string[];
  };
}

export const BENCHMARK_NAME = 'Nifty 50';

export function buildTlSectorMap(rows: TlRow[], previous: TlRow[] | null): TlSectorMap {
  const by = (lv: TlRow['level'], src: TlRow[]) => src.filter((r) => r.level === lv);
  const bench = rows.find((r) => r.level === 'index' && r.name === BENCHMARK_NAME) ?? null;
  const prev = previous ?? null;
  const sectors = enrich(by('sector', rows), bench, prev ? by('sector', prev) : null);
  const industries = enrich(by('industry', rows), bench, prev ? by('industry', prev) : null);
  const indices = enrich(by('index', rows), bench, prev ? by('index', prev) : null);
  const w1 = sectors.filter((s) => s.chg['1w'] != null).sort((a, b) => (b.chg['1w'] as number) - (a.chg['1w'] as number));
  return {
    benchmark: bench ? { name: bench.name, chg: bench.chg } : null,
    sectors, industries, indices,
    summary: {
      sectorsUp1d: sectors.filter((s) => (s.chg['1d'] ?? 0) > 0).length,
      sectorCount: sectors.length,
      leaders1w: w1.slice(0, 3).map((s) => s.name),
      laggards1w: w1.slice(-3).reverse().map((s) => s.name),
      accelerating: sectors.filter((s) => s.rotation?.quadrant === 'Leading' && (s.rotation?.y ?? 0) > 0).map((s) => s.name),
      narrow: sectors.filter((s) => s.flags.includes('narrow_rally')).map((s) => s.name),
      hidden: sectors.filter((s) => s.flags.includes('hidden_strength')).map((s) => s.name),
    },
  };
}

type DbRow = Record<string, unknown>;
const n = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : (typeof v === 'string' && v.trim() !== '' && Number.isFinite(Number(v)) ? Number(v) : null));

/** One tl_sector_snapshots row as selected by the router (snake_case columns) to the typed shape above. */
export function toTlRow(r: DbRow): TlRow {
  const b = (a: string): Breadth | null => {
    const adv = n(r[`adv_${a}`]);
    const dec = n(r[`dec_${a}`]);
    return adv != null && dec != null ? { adv, dec } : null;
  };
  return {
    level: r.level as TlRow['level'], tlId: Number(r.tl_id), name: String(r.name),
    parentSector: (r.parent_sector as string | null) ?? null, nseCode: (r.nse_code as string | null) ?? null,
    companiesCount: n(r.companies_count),
    chg: { '1d': n(r.chg_1d), '1w': n(r.chg_1w), '1m': n(r.chg_1m), '3m': n(r.chg_3m), '6m': n(r.chg_6m), '1y': n(r.chg_1y), '3y': n(r.chg_3y), '5y': n(r.chg_5y), '10y': n(r.chg_10y) },
    breadth: { '1d': b('1d'), '1w': b('1w'), '1m': b('1m'), '3m': b('3m'), '1y': b('1y') },
    score: n(r.score), pe: n(r.pe), peg: n(r.peg), pb: n(r.pb), roe: n(r.roe), divYield: n(r.div_yield),
    salesYoy: n(r.sales_yoy), profitYoy: n(r.profit_yoy), price: n(r.price), high52: n(r.high_52w), low52: n(r.low_52w),
  };
}
