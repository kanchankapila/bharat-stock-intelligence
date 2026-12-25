/**
 * Read-only. Recomputes technical_signals.signal_score per session under several rules, for
 * technical_score_replay.py. Protocol: docs/audits/2026-12-25-technical-score-replay-2-preregistration.md
 * It runs against the live rules (BASE) and states every corrected input itself, so it gives the same answer
 * before and after PR 215.
 *
 *   PGOPTIONS="-c default_transaction_read_only=on" npx tsx scripts/research/technical_score_arms.ts <out.csv> <from> [to]
 */
import 'dotenv/config';
import fs from 'node:fs';
import { dbAll } from '../../src/server/dbAsync';
import {
  computeNiftyRegime, detectSignals, isMeaningfulNewsSentiment, loadEarningsCalendar, loadFIIFlow3d,
  loadSignalWinRates, scoreSignals,
} from '../../src/server/technicalSignalsService';

const DAY = 86_400_000;
const OLD_LOOKBACK_DAYS = 300;
const SCAN_LOOKBACK_DAYS = 400; // the value the FIX arm tests; the live scan still loads 300 days
const MIN_SCORE = 2;
const MIN_MARKET_CAP = 5e9;
const WIN_RATE_HORIZON = 15;
const PCR_MAX_AGE_DAYS = 10;
const SCAN_UTC = 'T13:20:00Z'; // 18:50 IST, the evening scan
const BATCH = 200;

const iso = (v: unknown) => (v instanceof Date ? new Date(v.getTime() - v.getTimezoneOffset() * 60_000).toISOString() : String(v)).slice(0, 10);
const shift = (d: string, days: number) => new Date(Date.parse(d) + days * DAY).toISOString().slice(0, 10);

/** Average sentiment per symbol over items published in the two days before the evening scan. */
async function newsByPublication(d: string): Promise<Map<string, number>> {
  const sums = new Map<string, [number, number]>();
  for (const r of await dbAll<{ symbols_json: string; sentiment_score: number }>(
    `SELECT symbols_json, sentiment_score FROM news_sentiment_items
     WHERE published_at >= ? AND published_at <= ? AND symbols_json IS NOT NULL AND symbols_json NOT IN ('', '[]')`,
    [shift(d, -2) + 'T00:00:00Z', d + SCAN_UTC])) {
    for (const s of JSON.parse(r.symbols_json) as string[]) {
      const [sum, n] = sums.get(s) ?? [0, 0];
      sums.set(s, [sum + Number(r.sentiment_score), n + 1]);
    }
  }
  return new Map([...sums].map(([s, [sum, n]]) => [s, sum / n]));
}

async function main() {
  const [out, from, to = '2999-01-01'] = process.argv.slice(2);
  if (!out || !from) throw new Error('usage: technical_score_arms.ts <out.csv> <from> [to]');

  const sessions = (await dbAll<{ d: string }>(
    `SELECT date::text AS d FROM stock_ohlcv WHERE date >= ? AND date <= ? GROUP BY date HAVING COUNT(*) > 500 ORDER BY date`,
    [shift(from, -60), to])).map(r => iso(r.d));
  const days = sessions.filter(d => d >= from);

  const ctx = new Map<string, any>();
  for (const d of days) {
    const regime = await computeNiftyRegime(d);
    ctx.set(d, {
      regime,
      winRates: await loadSignalWinRates(WIN_RATE_HORIZON, regime, d),
      fii: await loadFIIFlow3d(d),
      // Only a row the scan wrote has signals_json; on the others densify_feature_matrix.py filled the news in later.
      storedNews: new Map((await dbAll<{ symbol: string; n: number }>(
        `SELECT symbol, news_sentiment_score AS n FROM technical_signals WHERE date = ? AND news_sentiment_score IS NOT NULL
           AND signals_json IS NOT NULL`,
        [d])).map(r => [r.symbol, Number(r.n)])),
      publishedNews: await newsByPublication(d),
      earnings: await loadEarningsCalendar(d),
      // A session's own ratio arrives after the 18:50 scan, so the scan reads the previous one.
      pcr: new Map((await dbAll<{ symbol: string; pcr: number; d: string }>(
        `SELECT DISTINCT ON (symbol) symbol, pcr, date::text AS d FROM stock_options_oi WHERE date < ? ORDER BY symbol, date DESC`,
        [d])).filter(r => r.pcr != null).map(r => [r.symbol, { v: Number(r.pcr), d: iso(r.d) }])),
    });
  }

  // symbol -> session indexes on which an open recommendation made the scan skip it. It opens at that session's
  // scan and ends when resolved, or when expire_stale_recommendations closes it horizon_days sessions later.
  const active = new Map<string, Set<number>>();
  for (const r of await dbAll<{ symbol: string; d: string; h: number; resolved: string | Date | null }>(
    `SELECT symbol, signal_date::text AS d, COALESCE(horizon_days, 15) AS h, resolved_at AS resolved
     FROM recommendation_log WHERE source = 'technical_scan' AND signal_date >= ?`, [sessions[0]])) {
    const i = sessions.indexOf(iso(r.d));
    if (i < 0) continue;
    const resolvedMs = r.resolved ? new Date(r.resolved).getTime() : Infinity;
    if (!active.has(r.symbol)) active.set(r.symbol, new Set());
    for (let k = i + 1; k < i + Number(r.h) && k < sessions.length; k++) {
      if (resolvedMs <= Date.parse(sessions[k] + SCAN_UTC)) break;
      active.get(r.symbol)!.add(k);
    }
  }
  const caps = new Map((await dbAll<{ symbol: string; market_cap: number | null }>('SELECT symbol, market_cap FROM stock_fundamentals'))
    .map(r => [r.symbol, r.market_cap == null ? null : Number(r.market_cap)]));
  const symbols = (await dbAll<{ symbol: string }>(
    `SELECT DISTINCT symbol FROM stock_ohlcv WHERE date >= ? ORDER BY symbol`, [days[0]])).map(r => r.symbol);

  const file = fs.createWriteStream(out);
  file.write('date,symbol,BASE,FIX,types_fix\n');
  let failed = 0;
  for (let b = 0; b < symbols.length; b += BATCH) {
    const chunk = symbols.slice(b, b + BATCH);
    const bars = new Map<string, any[]>();
    for (const r of await dbAll<any>(
      `SELECT symbol, date::text AS date, open, high, low, close, volume, COALESCE(is_suspect,0) AS s FROM stock_ohlcv
       WHERE symbol IN (${chunk.map(() => '?').join(',')}) AND date >= ? AND date <= ? ORDER BY symbol, date`,
      [...chunk, shift(days[0], -SCAN_LOOKBACK_DAYS), days[days.length - 1]])) {
      if (!bars.has(r.symbol)) bars.set(r.symbol, []);
      bars.get(r.symbol)!.push({
        date: iso(r.date), open: Number(r.open), high: Number(r.high), low: Number(r.low), close: Number(r.close),
        volume: Number(r.volume), suspect: Number(r.s) !== 0,
      });
    }
    for (const [symbol, all] of bars) {
      for (const d of days) {
        const c = ctx.get(d);
        const upTo = all.filter(r => r.date <= d);
        if (!upTo.length || upTo[upTo.length - 1].date !== d) continue;
        const pcr = c.pcr.get(symbol);
        const score = (rows: any[], news: number, ratio: number | null) => {
          if (rows.length < 22) return { score: 0, types: '' };
          const { signals } = detectSignals(rows, symbol, ratio);
          let raw = signals.length ? scoreSignals(signals, c.winRates, c.regime, c.fii, news) : 0;
          const e = c.earnings.get(symbol);
          const gap = e ? Math.round((Date.parse(iso(e)) - Date.parse(d)) / DAY) : -1;
          if (gap >= 0 && gap <= 5) raw = Math.round(raw * 0.7);
          return { score: raw < MIN_SCORE && !isMeaningfulNewsSentiment(news) ? 0 : raw, types: signals.map(s => s.type).join('|') };
        };
        let before, after;
        try {
          before = score(upTo.filter(r => r.date >= shift(d, -OLD_LOOKBACK_DAYS)), c.storedNews.get(symbol) ?? 0, pcr?.v ?? null);
          after = score(upTo.filter(r => r.date >= shift(d, -SCAN_LOOKBACK_DAYS) && !r.suspect),
            c.publishedNews.get(symbol) ?? 0, pcr && pcr.d >= shift(d, -PCR_MAX_AGE_DAYS) ? pcr.v : null);
        } catch { failed++; continue; }
        const cap = caps.get(symbol);
        const none = (cap != null && cap < MIN_MARKET_CAP) || (active.get(symbol)?.has(sessions.indexOf(d)) ?? false);
        file.write([d, symbol, none ? 0 : before.score, none ? 0 : after.score, after.types].join(',') + '\n');
      }
    }
    console.log(`[arms] ${Math.min(b + BATCH, symbols.length)}/${symbols.length} symbols`);
  }
  await new Promise<void>(res => file.end(() => res()));
  console.log(`[arms] ${days.length} sessions ${days[0]}..${days[days.length - 1]}, ${failed} symbol-days failed`);
  process.exit(0);
}

main().catch(err => { console.error(err); process.exit(1); });
