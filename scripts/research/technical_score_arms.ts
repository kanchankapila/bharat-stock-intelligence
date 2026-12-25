/**
 * Read-only. Recomputes technical_signals.signal_score per session under several rules, for
 * technical_score_replay.py. Protocol: docs/audits/2026-12-24-technical-score-replay-preregistration.md
 *
 *   PGOPTIONS="-c default_transaction_read_only=on" npx tsx scripts/research/technical_score_arms.ts <out.csv> <from> [to]
 */
import 'dotenv/config';
import fs from 'node:fs';
import { dbAll } from '../../src/server/dbAsync';
import {
  computeNiftyRegime, detectSignals, isMeaningfulNewsSentiment, loadEarningsCalendar, loadFIIFlow3d,
  loadRecentNewsSentiment, loadSignalWinRates, scoreSignals,
} from '../../src/server/technicalSignalsService';

const DAY = 86_400_000;
const OLD_LOOKBACK_DAYS = 300;
const SCAN_LOOKBACK_DAYS = 400; // the value the FIX arm tests; the live scan still loads 300 days
const MIN_SCORE = 2;
const MIN_MARKET_CAP = 5e9;
const REC_LOG_HORIZON = 15; // signal_lifecycle.DEFAULT_HORIZON: sessions a rec stays ACTIVE
const BATCH = 200;

const iso = (v: unknown) => (v instanceof Date ? new Date(v.getTime() - v.getTimezoneOffset() * 60_000).toISOString() : String(v)).slice(0, 10);
const shift = (d: string, days: number) => new Date(Date.parse(d) + days * DAY).toISOString().slice(0, 10);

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
      winRates: await loadSignalWinRates(REC_LOG_HORIZON, regime, d),
      fii: await loadFIIFlow3d(d),
      news: await loadRecentNewsSentiment(d, 2),
      earnings: await loadEarningsCalendar(d),
      pcr: new Map((await dbAll<{ symbol: string; pcr: number }>(
        `SELECT DISTINCT ON (symbol) symbol, pcr FROM stock_options_oi WHERE date <= ? AND date >= ? ORDER BY symbol, date DESC`,
        [d, shift(d, -30)])).filter(r => r.pcr != null).map(r => [r.symbol, Number(r.pcr)])),
    });
  }

  const active = new Map<string, Set<number>>(); // symbol -> session indexes on which the scan skipped it
  for (const r of await dbAll<{ symbol: string; d: string }>(
    `SELECT symbol, signal_date::text AS d FROM recommendation_log WHERE source = 'technical_scan' AND signal_date >= ?`, [sessions[0]])) {
    const i = sessions.indexOf(iso(r.d));
    if (i < 0) continue;
    if (!active.has(r.symbol)) active.set(r.symbol, new Set());
    for (let k = 1; k <= REC_LOG_HORIZON; k++) active.get(r.symbol)!.add(i + k);
  }
  const caps = new Map((await dbAll<{ symbol: string; market_cap: number | null }>('SELECT symbol, market_cap FROM stock_fundamentals'))
    .map(r => [r.symbol, r.market_cap == null ? null : Number(r.market_cap)]));
  const symbols = (await dbAll<{ symbol: string }>(
    `SELECT DISTINCT symbol FROM stock_ohlcv WHERE date >= ? ORDER BY symbol`, [days[0]])).map(r => r.symbol);

  const file = fs.createWriteStream(out);
  file.write('date,symbol,BASE,FIX,KEEP_ALL,KEEP_ACTIVE,BOTH,types_fix\n');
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
        const news = c.news.get(symbol) ?? 0;
        const kept = isMeaningfulNewsSentiment(news);
        const score = (rows: any[]) => {
          if (rows.length < 22) return { raw: 0, types: '' };
          const { signals } = detectSignals(rows, symbol, c.pcr.get(symbol) ?? null);
          let raw = signals.length ? scoreSignals(signals, c.winRates, c.regime, c.fii, news) : 0;
          const e = c.earnings.get(symbol);
          const gap = e ? Math.round((Date.parse(iso(e)) - Date.parse(d)) / DAY) : -1;
          if (gap >= 0 && gap <= 5) raw = Math.round(raw * 0.7);
          return { raw, types: signals.map(s => s.type).join('|') };
        };
        let before, after;
        try {
          before = score(upTo.filter(r => r.date >= shift(d, -OLD_LOOKBACK_DAYS)));
          after = score(upTo.filter(r => r.date >= shift(d, -SCAN_LOOKBACK_DAYS) && !r.suspect));
        } catch { failed++; continue; }
        const gate = (raw: number) => (raw < MIN_SCORE && !kept ? 0 : raw);
        const cap = caps.get(symbol);
        const small = cap != null && cap < MIN_MARKET_CAP;
        const skipped = active.get(symbol)?.has(sessions.indexOf(d)) ?? false;
        const v = (x: number, honourSkip: boolean) => (small || (honourSkip && skipped) ? 0 : x);
        file.write([d, symbol, v(gate(before.raw), true), v(gate(after.raw), true), v(after.raw, true),
          v(gate(after.raw), false), v(after.raw, false), after.types].join(',') + '\n');
      }
    }
    console.log(`[arms] ${Math.min(b + BATCH, symbols.length)}/${symbols.length} symbols`);
  }
  await new Promise<void>(res => file.end(() => res()));
  console.log(`[arms] ${days.length} sessions ${days[0]}..${days[days.length - 1]}, ${failed} symbol-days failed`);
  process.exit(0);
}

main().catch(err => { console.error(err); process.exit(1); });
