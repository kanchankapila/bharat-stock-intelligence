// AF-20261221-14 step 2: rebuild the pattern score for each session under three weight arms. READ-ONLY.
// Usage, from the repo root:  node <path>/replay.mjs <out.csv> [since=2026-08-10]
// It bundles the live technicalSignalsService.ts in memory (no repo file is changed) and swaps its database
// module for a read-only connection, so the pattern detection and scoring are the production code.
import { createRequire } from 'node:module';
import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os'; import { pathToFileURL } from 'node:url';
const root = process.cwd(), req = createRequire(path.join(root, 'package.json'));
const esbuild = req('esbuild'), pg = req('pg');
const [out, since = '2026-08-10'] = process.argv.slice(2);
if (!out) throw new Error('give an output csv path');
let url = process.env.POSTGRES_URL;
if (!url) { try { url = fs.readFileSync('.env', 'utf8').match(/^POSTGRES_URL=(.*)$/m)?.[1]?.trim().replace(/^["']|["']$/g, ''); } catch {} }
if (!url) url = 'postgresql://bharat:bharat@127.0.0.1:5433/bharat_intel'; // same default as db_compat.py
url = url.replace('@localhost:', '@127.0.0.1:');
pg.types.setTypeParser(1082, v => v); pg.types.setTypeParser(20, Number); pg.types.setTypeParser(1700, Number);
const db = new pg.Client({ connectionString: url.replace('postgresql+psycopg2://', 'postgresql://'),
  options: '-c default_transaction_read_only=on -c statement_timeout=300000' });
await db.connect();
const all = async (sql, p = []) => { let i = 0; return (await db.query(sql.replace(/\?/g, () => `$${++i}`), p)).rows; };
globalThis.__af14 = { all };

const target = path.join(root, 'src/server/technicalSignalsService.ts');
const names = ['detectSignals', 'scoreSignals', 'computeNiftyRegime', 'loadSignalWinRates', 'loadFIIFlow3d', 'loadEarningsCalendar', 'loadRecentNewsSentiment', 'isMeaningfulNewsSentiment'];
const tmp = path.join(os.tmpdir(), `af14-${process.pid}.mjs`);
await esbuild.build({ entryPoints: [target], bundle: true, platform: 'node', format: 'esm', outfile: tmp, logLevel: 'error', plugins: [{ name: 'af14', setup(b) {
  b.onResolve({ filter: /^\.\/dbAsync$/ }, () => ({ path: 'db', namespace: 'stub' }));
  b.onResolve({ filter: /^\.\/(websocketService|deliveryFetcher|atrBarriers|telegramService|technicalSignalsDate)$/ }, () => ({ path: 'none', namespace: 'stub' }));
  b.onLoad({ filter: /^db$/, namespace: 'stub' }, () => ({ contents: 'const q=globalThis.__af14.all;export const dbAll=q;export const dbGet=async(s,p)=>(await q(s,p))[0];export const dbRun=()=>{throw new Error("read-only")};export const dbTransaction=dbRun;' }));
  b.onLoad({ filter: /^none$/, namespace: 'stub' }, () => ({ contents: 'export const wsSignalService={},fetchDeliveryMap=0,getAtrBarriers=0,telegramService={},latestBarDate=0,isListedEquitySql=()=>"true";' }));
  b.onLoad({ filter: /technicalSignalsService\.ts$/ }, a => { const s = fs.readFileSync(a.path, 'utf8'); const miss = names.filter(n => !new RegExp(`export (async )?function ${n}\\b`).test(s));
    return { loader: 'ts', contents: s + `\nexport { ${miss.join(', ')} };` }; });
} }] });
const S = await import(pathToFileURL(tmp).href); fs.unlinkSync(tmp);

const iso = d => new Date(d).toISOString().slice(0, 10), back = (d, n) => iso(new Date(d).getTime() - n * 864e5);
const bars = new Map();
for (const r of await all('SELECT symbol, date, open, high, low, close, volume FROM stock_ohlcv WHERE date >= ? ORDER BY symbol, date', [back(since, 310)])) {
  if (!bars.has(r.symbol)) bars.set(r.symbol, []); bars.get(r.symbol).push(r);
}
const sessions = (await all('SELECT date, count(*) n FROM stock_ohlcv WHERE date >= ? GROUP BY date HAVING count(*) > 200 ORDER BY date', [since])).map(r => r.date);
const sector = new Map((await all('SELECT symbol, sector FROM nse_stocks')).map(r => [r.symbol, r.sector || 'OTHER']));
// History starts later than the oldest frozen keys. A live row last updated before D already had that value on D.
const live = await all('SELECT signal_type, regime, sector, weight, last_updated::text AS lu FROM signal_type_weights');
const key = r => `${r.signal_type}|${r.regime}|${r.sector}`;
const w = fs.createWriteStream(out); w.write('date,symbol,regime,stored,has_patterns,as_read,all_one,own_sector\n');
let cmp = 0, same = 0;
for (const D of sessions) {
  const regime = await S.computeNiftyRegime(D), wr = await S.loadSignalWinRates(15, regime, D), fii = await S.loadFIIFlow3d(D);
  const earn = await S.loadEarningsCalendar(D), news = await S.loadRecentNewsSentiment(D, 2);
  // signal_type_weights as it stood when the scan of D ran: newest snapshot of each key BEFORE D, because
  // reward_engine runs after the scan in ml-daily-ops. Keys that stopped updating stay, as they do in the live table.
  const wt = await all(`SELECT DISTINCT ON (signal_type, regime, sector) signal_type, regime, sector, weight FROM signal_type_weights_history
    WHERE snapshot_date::text < ? ORDER BY signal_type, regime, sector, snapshot_date DESC`, [D]);
  const have = new Set(wt.map(key)); for (const r of live) if (!have.has(key(r)) && r.lu.slice(0, 10) < D) wt.push(r);
  const mine = wt.filter(r => r.regime === regime);
  const asRead = new Map(mine.filter(r => r.sector === 'ALL' || r.sector === 'Unknown').map(r => [r.signal_type, r.weight]));
  const bySec = new Map(); for (const r of mine) { if (!bySec.has(r.sector)) bySec.set(r.sector, new Map()); bySec.get(r.sector).set(r.signal_type, r.weight); }
  const pcr = new Map((await all('SELECT DISTINCT ON (symbol) symbol, pcr FROM stock_options_oi WHERE date <= ? ORDER BY symbol, date DESC', [D])).map(r => [r.symbol, r.pcr]));
  const stored = new Map((await all('SELECT symbol, signal_score, signals_json FROM technical_signals WHERE date = ?', [D])).map(r => [r.symbol, r]));
  const lo = back(D, 300); let fired = 0;
  for (const [sym, st] of stored) {
    const rows = (bars.get(sym) || []).filter(r => r.date <= D && r.date >= lo); let sc = [0, 0, 0];
    if (rows.length >= 22) {
      let sig = []; try { sig = S.detectSignals(rows, sym, pcr.get(sym) ?? null).signals; } catch {}
      if (sig.length) {
        const n = news.get(sym) ?? 0, keep = S.isMeaningfulNewsSentiment(n), e = earn.get(sym);
        const days = e ? Math.round((new Date(e) - new Date(D)) / 864e5) : -1;
        sc = [asRead, new Map(), bySec.get(sector.get(sym) || 'OTHER') || new Map()].map(m => {
          let s = S.scoreSignals(sig, wr, regime, fii, n, m); if (s < 2 && !keep) return 0;
          if (days >= 0 && days <= 5) s = Math.round(s * 0.7); return s < 2 && !keep ? 0 : s; });
        fired++;
      }
    }
    const has = st.signals_json && st.signals_json !== '[]' ? 1 : 0;
    if (has) { cmp++; if (Number(st.signal_score) === sc[0]) same++; }
    w.write([D, sym, regime, st.signal_score ?? '', has, ...sc].join(',') + '\n');
  }
  console.log(`${D} ${regime} weights the scan reads: ${asRead.size}${asRead.size ? ` (at 0.3: ${[...asRead.values()].filter(v => v <= 0.3).length}, mean ${([...asRead.values()].reduce((a, b) => a + b, 0) / asRead.size).toFixed(2)})` : ' (every pattern gets 1.0)'}; symbols with a pattern ${fired}`);
}
await new Promise(r => w.end(r)); await db.end();
console.log(`REPRODUCTION: ${same}/${cmp} stored pattern rows match the as_read arm exactly (${(100 * same / Math.max(cmp, 1)).toFixed(1)}%)`);
