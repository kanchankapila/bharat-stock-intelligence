import { readFile } from 'fs/promises';
import { readFileSync } from 'fs';
import express from 'express';
import type { Server } from 'http';
import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest';
import { runPython } from '../pythonRunner';
import { median, noteBullets, priceLabRouter, readStudy, swingVerdicts } from '../routers/priceLab.router';

vi.mock('fs/promises', () => ({ readFile: vi.fn() }));
vi.mock('../pythonRunner', () => ({ runPython: vi.fn() }));

const fund = (o: Record<string, number | null> = {}) => ({
  trailing_pe: null, price_to_book: null, return_on_equity: null, debt_to_equity: null, revenue_growth: null,
  earnings_growth: null, operating_margins: null, dividend_yield: null, market_cap: null, ...o,
});

describe('noteBullets', () => {
  it('reads debt_to_equity as the percent stock_fundamentals stores (40 = 0.40x)', () => {
    expect(noteBullets(fund({ debt_to_equity: 20 }), null, []).strengths).toContain('Low debt: debt/equity 0.20x');
    expect(noteBullets(fund({ debt_to_equity: 200 }), null, []).weaknesses).toContain('High debt: debt/equity 2.00x');
    expect(noteBullets(fund({ debt_to_equity: 80 }), null, [])).toEqual({ strengths: [], weaknesses: [] });
  });

  it('says nothing about a number it does not have', () => {
    expect(noteBullets(fund(), null, [])).toEqual({ strengths: [], weaknesses: [] });
    expect(noteBullets(null, 20, [])).toEqual({ strengths: [], weaknesses: [] });
  });

  it('compares P/E with the peer median and counts loss quarters', () => {
    const b = noteBullets(fund({ trailing_pe: 40 }), 20, [{ pat: 10 }, { pat: -2 }, { pat: 5 }, { pat: 4 }]);
    expect(b.weaknesses).toEqual(['P/E 40.0 vs peer median 20.0: priced above peers', 'Net loss in 1 of the last 4 reported quarters']);
    expect(noteBullets(fund(), null, [{ pat: 1 }, { pat: 1 }, { pat: 1 }, { pat: 1 }]).strengths)
      .toEqual(['Profitable in each of the last 4 reported quarters']);
  });

  it('does not infer profitable quarters from missing or break-even PAT', () => {
    for (const pat of [null, 0, NaN, Infinity]) {
      expect(noteBullets(fund(), null, [{ pat: 1 }, { pat: 2 }, { pat: 3 }, { pat }]).strengths).toEqual([]);
    }
  });

  it('reports filing evidence independently of a missing fundamentals snapshot', () => {
    expect(noteBullets(null, null, [{ pat: -2 }, { pat: 1 }]).weaknesses)
      .toEqual(['Net loss in 1 of the last 2 reported quarters']);
  });
});

describe('readStudy', () => {
  it('distinguishes an absent file from malformed or unreadable evidence', async () => {
    vi.mocked(readFile).mockRejectedValueOnce(Object.assign(new Error('missing'), { code: 'ENOENT' }));
    expect(await readStudy('missing.json')).toBeNull();
    vi.mocked(readFile).mockRejectedValueOnce(Object.assign(new Error('permission denied'), { code: 'EACCES' }));
    await expect(readStudy('unreadable.json')).rejects.toThrow('permission denied');
    vi.mocked(readFile).mockResolvedValueOnce('{broken');
    await expect(readStudy('broken.json')).rejects.toThrow();
  });
});

describe('swingVerdicts', () => {
  it('keeps only the primary h10 rows and their frozen verdict', () => {
    const rows = swingVerdicts({ results: {
      'RSI(2) dip|h10': { verdict: 'FAIL', events: 5, mean_net_excess_pct: -0.1, gross_excess_pct: 0.2, t: -1.1, holm: false },
      'RSI(2) dip|h5': { verdict: 'FAIL' },
    } });
    expect(rows).toEqual([{ setup: 'RSI(2) dip', verdict: 'FAIL', events: 5, netExcessPct: -0.1, grossExcessPct: 0.2, t: -1.1, holm: false }]);
    expect(swingVerdicts(null)).toEqual([]);
  });
});

describe('median', () => {
  it('ignores non-finite values', () => {
    expect(median([3, NaN, 1, 2])).toBe(2);
    expect(median([4, 1, 3, 2])).toBe(2.5);
    expect(median([])).toBeNull();
  });
});

describe('price-lab public reader contracts', () => {
    let server: Server;
    let base: string;
    beforeAll(async () => {
      const app = express();
      app.get('/:method', async (req, res) => {
        try {
          const caller = priceLabRouter.createCaller({ req, res });
          const data = req.params.method === 'structure'
            ? await caller.getPriceStructure({ symbol: 'PRICEFIX' })
            : await caller.getResearchVerdicts();
          res.json(data);
        } catch (error) {
          res.status(500).json({ error: error instanceof Error ? error.message : 'Unknown error' });
        }
      });
      await new Promise<void>(resolve => { server = app.listen(0, '127.0.0.1', resolve); });
      const address = server.address();
      if (!address || typeof address === 'string') throw new Error('Test server has no TCP address');
      base = `http://127.0.0.1:${address.port}`;
    });
    afterAll(async () => { await new Promise<void>((resolve, reject) => server.close(error => error ? reject(error) : resolve())); });

    it('rejects invalid producer prices without caching them, then serves a valid report', async () => {
      const report = {
        symbol: 'PRICEFIX', as_of: '2026-12-08', bars_stored: 1, setups_evaluable: false, trend: 0,
        bars: [{ date: '2026-12-08', open: 100, high: 101, low: 99, close: 100 }],
        events: [], zones: [], recent_setups: [], today: [],
      };
      vi.mocked(runPython).mockResolvedValueOnce({ stdout: JSON.stringify({ ...report, bars: [{ ...report.bars[0], close: 'bad' }] }), stderr: '' });
      expect((await fetch(`${base}/structure`, { headers: { connection: 'close' } })).status).toBe(500);
      vi.mocked(runPython).mockResolvedValueOnce({ stdout: JSON.stringify(report), stderr: '' });
      const valid = await fetch(`${base}/structure`, { headers: { connection: 'close' } });
      expect(valid.status).toBe(200);
      expect(await valid.json()).toEqual(report);
      expect(runPython).toHaveBeenCalledTimes(2);
    });

    it('rejects unsupported study verdicts and reads the actual frozen studies', async () => {
      vi.mocked(readFile).mockImplementation(async filename => {
        if (typeof filename !== 'string') throw new Error('Unexpected study path');
        const source = readFileSync(filename, 'utf8');
        if (!filename.includes('swing-setups')) return source;
        const study = JSON.parse(source);
        study.results['20-day breakout|h10'].verdict = 'GUARANTEED';
        return JSON.stringify(study);
      });
      expect((await fetch(`${base}/studies`, { headers: { connection: 'close' } })).status).toBe(500);
      vi.mocked(readFile).mockImplementation(async filename => {
        if (typeof filename !== 'string') throw new Error('Unexpected study path');
        return readFileSync(filename, 'utf8');
      });
      const valid = await fetch(`${base}/studies`, { headers: { connection: 'close' } });
      expect(valid.status).toBe(200);
      const data = await valid.json();
      expect(data.swing.rows).toHaveLength(23);
      expect(data.swing.rows.every((row: { verdict: string }) => row.verdict === 'FAIL')).toBe(true);
      expect(data.pyne.indicators).toHaveLength(10);
  });
});
