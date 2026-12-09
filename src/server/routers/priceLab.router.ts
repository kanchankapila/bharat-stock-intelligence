import { readFile } from 'fs/promises';
import path from 'path';
import { fileURLToPath } from 'url';
import { z } from 'zod';
import { dbAll, dbGet } from '../dbAsync';
import { router, publicProcedure, expensiveProcedure } from '../trpc';
import { runPython } from '../pythonRunner';
import { parsePythonJson } from '../parsePythonJson';
import { fetchWithCache } from '../cacheService';

// Swing Lab, chart structure overlay and research note (AF-20261207-05). Read-only. The setups and
// structure are hypotheses with no measured edge (AF-20261207-08/-03), so every payload carries the
// study verdicts next to the data rather than presenting a setup as a pick.

const REPO_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const STUDY_FILES = {
  swing: 'research/out/swing-setups-20261207/result.json',
  pyne: 'research/out/pyne-pilot-20261207/result.json',
} as const;

export async function readStudy(rel: string): Promise<unknown | null> {
  try {
    return JSON.parse(await readFile(path.join(REPO_ROOT, rel), 'utf8'));
  } catch (error) {
    if (error instanceof Error && 'code' in error && error.code === 'ENOENT') return null;
    throw error;
  }
}

const metric = z.number().finite().nullable().optional();
const swingStudySchema = z.object({
  panel: z.object({ symbols: z.number().int(), first: z.string(), last: z.string() }),
  results: z.record(z.string(), z.object({
    verdict: z.enum(['PASS', 'FAIL', 'LOW-DATA']).optional(),
    events: z.number().int().nonnegative().optional(),
    mean_net_excess_pct: metric, gross_excess_pct: metric, t: metric, holm: z.boolean().optional(),
  })),
});
const pyneStudySchema = z.object({
  universe: z.array(z.string()),
  indicators: z.record(z.string(), z.object({
    column: z.string(), n_dates: metric, dates: metric, mean_ic: metric, t_nw: metric, p_cal: metric,
    label: z.enum(['ORDERING', 'NONE']),
  })),
  strategies: z.record(z.string(), z.object({
    trades: z.number().int().nonnegative(), mean_net_excess_pct: metric, mean_days: metric,
    nw_t_entry_date_series: metric, nominated: z.boolean().optional(),
  })),
});
const symbolInput = z.object({ symbol: z.string().trim().min(1).max(32).toUpperCase().regex(/^[A-Z0-9&-]+$/) });
const setupHitSchema = z.object({ setup: z.string(), stop: z.number().finite() });
const datedSetupSchema = setupHitSchema.extend({ date: z.string(), close: z.number().finite().positive() });
const priceStructureSchema = z.union([
  z.object({ symbol: z.string(), error: z.string() }),
  z.object({
    symbol: z.string(), as_of: z.string(), bars_stored: z.number().int(), setups_evaluable: z.boolean(),
    bars: z.array(z.object({
      date: z.string(), open: z.number().finite().positive(), high: z.number().finite().positive(),
      low: z.number().finite().positive(), close: z.number().finite().positive(),
    })),
    trend: z.number().int(),
    events: z.array(z.object({
      date: z.string(), type: z.enum(['BOS', 'CHoCH', 'Sweep']), dir: z.number().int(), level: z.number().finite(),
    })),
    zones: z.array(z.object({
      kind: z.enum(['fvg_bull', 'fvg_bear', 'ob_bull', 'ob_bear']),
      lo: z.number().finite(), hi: z.number().finite(), born_date: z.string(),
    })),
    recent_setups: z.array(datedSetupSchema), today: z.array(datedSetupSchema),
  }),
]);
const swingScanSchema = z.object({
  as_of: z.string().nullable(), min_adt_cr: z.number().finite().positive(),
  rows: z.array(z.object({
    symbol: z.string(), close: z.number().finite().positive(), chg_pct: z.number().finite(),
    adt_cr: z.number().finite().nonnegative(), setups: z.array(setupHitSchema),
  })),
});

export function swingVerdicts(study: Pick<z.infer<typeof swingStudySchema>, 'results'> | null) {
  if (!study?.results) return [];
  return Object.entries(study.results)
    .filter(([key]) => key.endsWith('|h10'))
    .map(([key, r]) => ({
      setup: key.slice(0, -4),
      verdict: r.verdict ?? 'UNMEASURED',
      events: r.events ?? null,
      netExcessPct: r.mean_net_excess_pct ?? null,
      grossExcessPct: r.gross_excess_pct ?? null,
      t: r.t ?? null,
      holm: !!r.holm,
    }));
}

export function median(xs: number[]): number | null {
  const v = xs.filter(Number.isFinite).sort((a, b) => a - b);
  if (!v.length) return null;
  const m = Math.floor(v.length / 2);
  return v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2;
}

type Fund = {
  trailing_pe: number | null; price_to_book: number | null; return_on_equity: number | null;
  debt_to_equity: number | null; revenue_growth: number | null; earnings_growth: number | null;
  operating_margins: number | null; dividend_yield: number | null; market_cap: number | null;
};

/** Rule-based strengths / weaknesses from stored numbers only. A missing number yields no line, never a guess. */
export function noteBullets(f: Fund | null | undefined, sectorPe: number | null, quarters: { pat: number | null }[]) {
  const strengths: string[] = [];
  const weaknesses: string[] = [];
  if (f) {
    const pct = (x: number) => `${(x * 100).toFixed(1)}%`;
    if (f.return_on_equity != null) {
      if (f.return_on_equity >= 0.15) strengths.push(`Return on equity ${pct(f.return_on_equity)} (15% or more)`);
      else if (f.return_on_equity < 0.08) weaknesses.push(`Return on equity ${pct(f.return_on_equity)} (under 8%)`);
    }
    if (f.debt_to_equity != null) {
      // stock_fundamentals stores D/E as a percentage (Yahoo convention): 100 = 1.0x
      const de = f.debt_to_equity / 100;
      if (de <= 0.3) strengths.push(`Low debt: debt/equity ${de.toFixed(2)}x`);
      else if (de >= 1.5) weaknesses.push(`High debt: debt/equity ${de.toFixed(2)}x`);
    }
    if (f.revenue_growth != null) {
      if (f.revenue_growth >= 0.15) strengths.push(`Revenue growing ${pct(f.revenue_growth)} a year`);
      else if (f.revenue_growth < 0) weaknesses.push(`Revenue shrinking ${pct(f.revenue_growth)} a year`);
    }
    if (f.operating_margins != null && f.operating_margins < 0.05) weaknesses.push(`Thin operating margin ${pct(f.operating_margins)}`);
    if (f.trailing_pe != null && sectorPe != null && f.trailing_pe > 0) {
      const rel = f.trailing_pe / sectorPe;
      if (rel <= 0.75) strengths.push(`P/E ${f.trailing_pe.toFixed(1)} vs peer median ${sectorPe.toFixed(1)}: cheaper than peers`);
      else if (rel >= 1.5) weaknesses.push(`P/E ${f.trailing_pe.toFixed(1)} vs peer median ${sectorPe.toFixed(1)}: priced above peers`);
    }
  }
  const losses = quarters.filter(q => q.pat != null && Number.isFinite(q.pat) && q.pat < 0).length;
  if (quarters.length >= 4 && quarters.every(q => q.pat != null && Number.isFinite(q.pat) && q.pat > 0)) {
    strengths.push(`Profitable in each of the last ${quarters.length} reported quarters`);
  }
  if (losses > 0) weaknesses.push(`Net loss in ${losses} of the last ${quarters.length} reported quarters`);
  return { strengths, weaknesses };
}

export const priceLabRouter = router({
  getPriceStructure: expensiveProcedure
    .input(symbolInput)
    .query(({ input }) => {
      const symbol = input.symbol.trim().toUpperCase();
      return fetchWithCache(`pricelab:structure:${symbol}`, async () => {
        const { stdout } = await runPython('price_lab_report.py', ['--symbol', symbol], 60_000);
        return priceStructureSchema.parse(parsePythonJson<unknown>(stdout));
      }, 900);
    }),

  getSwingLabScan: expensiveProcedure.query(() =>
    fetchWithCache('pricelab:scan', async () => {
      const { stdout } = await runPython('price_lab_report.py', ['--scan'], 5 * 60_000);
      return swingScanSchema.parse(parsePythonJson<unknown>(stdout));
    }, 3600)),

  getResearchVerdicts: publicProcedure.query(async () => {
    const [swingData, pyneData] = await Promise.all([readStudy(STUDY_FILES.swing), readStudy(STUDY_FILES.pyne)]);
    const swing = swingData === null ? null : swingStudySchema.parse(swingData);
    const pyne = pyneData === null ? null : pyneStudySchema.parse(pyneData);
    return {
      swing: swing ? { panel: swing.panel, ledger: 'AF-20261207-08', file: STUDY_FILES.swing, rows: swingVerdicts(swing) } : null,
      pyne: pyne ? {
        ledger: 'AF-20261207-09',
        file: STUDY_FILES.pyne,
        universeSize: Array.isArray(pyne.universe) ? pyne.universe.length : null,
        indicators: Object.entries(pyne.indicators).map(([name, r]) => ({
          name, column: r.column, dates: r.n_dates ?? r.dates, meanIc: r.mean_ic ?? null, t: r.t_nw ?? null,
          pCal: r.p_cal ?? null, label: r.label,
        })),
        strategies: Object.entries(pyne.strategies).map(([name, r]) => ({
          name, trades: r.trades, netExcessPct: r.mean_net_excess_pct ?? null, days: r.mean_days ?? null,
          t: r.nw_t_entry_date_series ?? null, nominated: !!r.nominated,
        })),
      } : null,
    };
  }),

  getResearchNote: publicProcedure
    .input(symbolInput)
    .query(async ({ input }) => {
      const symbol = input.symbol.trim().toUpperCase();
      const [stock, profile, fund, quarters] = await Promise.all([
        dbGet<{ name: string | null; sector: string | null; industry: string | null }>(
          `SELECT name, sector, industry FROM nse_stocks WHERE symbol = ?`, [symbol]),
        dbGet<{ description: string | null; last_updated: string | null }>(
          `SELECT description, last_updated FROM company_profiles WHERE symbol = ?`, [symbol]),
        dbGet<Fund & { last_updated: string | null }>(
          `SELECT trailing_pe, price_to_book, return_on_equity, debt_to_equity, revenue_growth, earnings_growth,
                  operating_margins, dividend_yield, market_cap, last_updated
             FROM stock_fundamentals WHERE symbol = ?`, [symbol]),
        dbAll<{ period_end: string; revenue: number | null; pat: number | null; eps_basic: number | null; consolidated: boolean }>(
          `SELECT DISTINCT ON (period_end) period_end, revenue, pat, eps_basic, consolidated
             FROM nse_filing_financials
            WHERE symbol = ? AND parse_error IS NULL AND (revenue IS NOT NULL OR pat IS NOT NULL)
            ORDER BY period_end DESC, consolidated DESC, broadcast_ts DESC
            LIMIT 6`, [symbol]),
      ]);
      const sector = stock?.sector && stock.sector !== 'Unknown' ? stock.sector : null;
      const industry = stock?.industry && stock.industry !== 'Unknown' ? stock.industry : null;
      const peerKey = industry ? 'industry' : sector ? 'sector' : null;
      const peers = peerKey ? await dbAll<{ symbol: string; name: string | null; market_cap: number | null; trailing_pe: number | null; return_on_equity: number | null }>(
        `SELECT n.symbol, n.name, f.market_cap, f.trailing_pe, f.return_on_equity
           FROM nse_stocks n JOIN stock_fundamentals f ON f.symbol = n.symbol
          WHERE n.${peerKey} = ? AND n.status = 'ACTIVE' AND f.market_cap IS NOT NULL
          ORDER BY f.market_cap DESC LIMIT 25`, [peerKey === 'industry' ? industry : sector]) : [];
      const sectorPe = median(peers.map(p => Number(p.trailing_pe)).filter(x => x > 0));
      return {
        symbol,
        name: stock?.name ?? null,
        sector,
        industry,
        business: profile?.description ?? null,
        businessAsOf: profile?.last_updated ?? null,
        valuation: fund ?? null,
        valuationAsOf: fund?.last_updated ?? null,
        peerBasis: peerKey,
        sectorMedianPe: sectorPe,
        peers: peers.filter(p => p.symbol !== symbol).slice(0, 6),
        quarters: quarters.map(q => ({ ...q, unit: 'Rs crore' })),
        ...noteBullets(fund, sectorPe, quarters),
      };
    }),
});
