// Writes d22.json for labels_20261222.py. The scratch dir needs old.ts:
//   git show 93c9f802^:src/server/technicalSignalsService.ts > <scratch dir>/old.ts
// READ-ONLY. Replays the 2026-12-22 evening pattern scores with the live code, then with the pre-93c9f802 code and old weights.
// Usage from the repo root: node research/out/learned-weights-20261222/scores_20261222.mjs <scratch dir holding old.ts>
import { createRequire } from 'node:module';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const root = process.cwd();
const scratch = process.argv[2];
const req = createRequire(path.join(root, 'package.json'));
const esbuild = req('esbuild');
const pg = req('pg');

const url = fs.readFileSync('.env', 'utf8').match(/^POSTGRES_URL=(.*)$/m)[1].trim()
  .replace(/^["']|["']$/g, '').replace('@localhost:', '@127.0.0.1:').replace('postgresql+psycopg2://', 'postgresql://');
pg.types.setTypeParser(1082, v => v);
pg.types.setTypeParser(20, Number);
pg.types.setTypeParser(1700, Number);
const db = new pg.Client({ connectionString: url, options: '-c default_transaction_read_only=on -c statement_timeout=100000' });
await db.connect();
const all = async (sql, p = []) => { let i = 0; return (await db.query(sql.replace(/\?/g, () => `$${++i}`), p)).rows; };
globalThis.__q = all;

const names = ['scoreSignals', 'computeNiftyRegime', 'loadSignalWinRates', 'loadFIIFlow3d', 'loadRecentNewsSentiment', 'loadEarningsCalendar', 'isMeaningfulNewsSentiment'];
async function load(src, tag) {
  const outfile = path.join(scratch, `bundle_${tag}.mjs`);
  await esbuild.build({
    entryPoints: [path.join(root, 'src/server/technicalSignalsService.ts')],
    bundle: true, platform: 'node', format: 'esm', outfile, logLevel: 'error',
    plugins: [{ name: 'x', setup(b) {
      b.onResolve({ filter: /^\.\/dbAsync$/ }, () => ({ path: 'db', namespace: 'stub' }));
      b.onResolve({ filter: /^\.\/(websocketService|deliveryFetcher|atrBarriers|telegramService|technicalSignalsDate)$/ }, () => ({ path: 'none', namespace: 'stub' }));
      b.onLoad({ filter: /^db$/, namespace: 'stub' }, () => ({ contents: 'const q=globalThis.__q;export const dbAll=q;export const dbGet=async(s,p)=>(await q(s,p))[0];export const dbRun=()=>{throw new Error("read-only")};export const dbTransaction=dbRun;' }));
      b.onLoad({ filter: /^none$/, namespace: 'stub' }, () => ({ contents: 'export const wsSignalService={},fetchDeliveryMap=0,getAtrBarriers=0,telegramService={},latestBarDate=0,isListedEquitySql=()=>"true";' }));
      b.onLoad({ filter: /technicalSignalsService\.ts$/ }, () => {
        const s = fs.readFileSync(src, 'utf8');
        const miss = names.filter(n => !new RegExp(`export (async )?function ${n}\\b`).test(s));
        return { loader: 'ts', contents: s + (miss.length ? `\nexport { ${miss.join(', ')} };` : '') };
      });
    } }],
  });
  return import(pathToFileURL(outfile).href);
}
const N = await load(path.join(root, 'src/server/technicalSignalsService.ts'), 'new');
const O = await load(path.join(scratch, 'old.ts'), 'old');

const D = '2026-12-22';
const R = await N.computeNiftyRegime(D);
const wr = await N.loadSignalWinRates(15, R, D);
const fii = await N.loadFIIFlow3d(D);
const news = await N.loadRecentNewsSentiment(D, 2);
const earn = await N.loadEarningsCalendar(D);
console.log('regime', R, '| win rates', wr.size, '| fii3d', fii, '| earnings', earn.size);

const key = r => `${r.signal_type}|${r.regime}|${r.sector}`;
const readable = r => (r.regime === R || r.regime === 'ALL') && (r.sector === 'ALL' || r.sector === 'Unknown');
const live = (await all('SELECT signal_type, regime, sector, weight, last_updated::text AS lu FROM signal_type_weights')).filter(readable);
const rewritten = live.filter(r => r.lu.slice(0, 10) >= D);
console.log('readable weights', live.length, '| rewritten on the scan day', rewritten.length, rewritten.map(r => `${key(r)}@${r.lu}`).join(', '));
const hist = (await all(`SELECT DISTINCT ON (signal_type, regime, sector) signal_type, regime, sector, weight FROM signal_type_weights_history
  WHERE snapshot_date::text < ? ORDER BY signal_type, regime, sector, snapshot_date DESC`, [D])).filter(readable);
const used = live.filter(r => r.lu.slice(0, 10) < D);
for (const r of rewritten) {
  const h = hist.find(x => key(x) === key(r));
  if (h) used.push(h); else console.log('no earlier value for', key(r));
}
used.sort((a, b) => (a.regime < b.regime ? 1 : -1));
const w = new Map(used.map(r => [r.signal_type, r.weight]));
const vals = [...w.values()];
console.log('weights applied', w.size, '| at or under 0.3:', vals.filter(v => v <= 0.3).length, '| at or over 2:', vals.filter(v => v >= 2).length);

const rows = await all("SELECT symbol, signal_score AS s, signals_json AS j FROM technical_signals WHERE date = ? AND signals_json LIKE '[{%'", [D]);
const median = a => { const b = [...a].sort((x, y) => x - y); const m = b.length >> 1; return b.length ? (b.length % 2 ? b[m] : (b[m - 1] + b[m]) / 2) : null; };
const tally = a => JSON.stringify(a.reduce((m, x) => { m[x] = (m[x] || 0) + 1; return m; }, {}));
let ok = 0, setupsNow = 0, setupsLost = 0, setupsGained = 0;
const misses = [], raw = [], out22 = [];
for (const r of rows) {
  const sig = JSON.parse(r.j);
  const n = news.get(r.symbol) ?? 0;
  const a = N.scoreSignals(sig, wr, R, fii, n);
  const b = O.scoreSignals(sig, wr, R, fii, n, w);
  if (a === Number(r.s)) ok++; else misses.push(`${r.symbol} stored ${r.s} replay ${a} ${sig.map(x => `${x.type}:${x.strength}`).join('+')}`);
  raw.push(a - b); out22.push({s:r.symbol,stored:Number(r.s),a,b,news:N.isMeaningfulNewsSentiment(n)});
  if (a >= 2) setupsNow++;
  if (a >= 2 && b < 2) setupsLost++;
  if (a < 2 && b >= 2) setupsGained++;
}
console.log(`REPRODUCTION ${ok}/${rows.length} (${(100 * ok / rows.length).toFixed(1)}%)`);
console.log(misses.slice(0, 10).join('\n'));
const ch = raw.filter(x => x !== 0);
console.log('new minus old:', tally(raw));
console.log('differ', ch.length, 'of', rows.length, '| median, all', median(raw), '| median, changed', median(ch), '| median size, changed', median(ch.map(Math.abs)));
console.log('setups now', setupsNow, '| under 2 with old weights', setupsLost, '| 2 or more only with old weights', setupsGained);
fs.writeFileSync(path.join(scratch,"d22.json"),JSON.stringify(out22));
await db.end();
