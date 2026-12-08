import fs from 'fs';
import { Pool } from 'pg';
import { buildAliasIndex, extractSymbolsByName, NEWS_ALIAS_OVERRIDES, isOrdinaryWord } from '../../../src/server/newsEntityTagger';

const apply = process.argv.includes('--apply');
const dir = 'research/out/af-20261202/';
const url = fs.readFileSync('.env', 'utf8').match(/^POSTGRES_URL=(.+)$/m)![1].trim();
const BS = String.fromCharCode(92);
const esc = (x: string) => x.replace(/[^A-Za-z0-9& ]/g, (m) => BS + m);
const SUFFIX = /\b(ltd|limited|india|industries|enterprises?|corporation|corp|inc|company|co)\b\.?/gi;

(async () => {
  const pool = new Pool({ connectionString: url });
  const stocks = (await pool.query(`SELECT symbol, name FROM nse_stocks WHERE status='ACTIVE' AND name IS NOT NULL`)).rows;
  const index = buildAliasIndex(stocks, NEWS_ALIAS_OVERRIDES);
  const nameOf = new Map<string, string>(stocks.map((x: any) => [x.symbol, x.name as string]));
  const loose = (sym: string, text: string): boolean => {
    if (sym === 'LODHA' && /macrotech/i.test(text)) return true;
    const words = (nameOf.get(sym) ?? '').replace(SUFFIX, ' ').replace(/[^A-Za-z0-9& ]/g, ' ').split(/\s+/).filter(Boolean);
    if (!words.length) return false;
    const key = words[0].length >= 5 && !isOrdinaryWord(words[0]) ? words[0] : words.slice(0, 2).join(' ');
    if (isOrdinaryWord(key)) return false;
    return new RegExp(BS + 'b' + esc(key), 'i').test(text);
  };
  const strictFor = (text: string) => {
    const byName = new Set(extractSymbolsByName(text, index, 50));
    return (t: string) => byName.has(t) || (!isOrdinaryWord(t) && new RegExp(BS + 'b' + esc(t) + BS + 'b', 'i').test(text));
  };
  // self-check: these must be true, or the regexes are broken again
  const sc = strictFor('Why Lodha, Oberoi Realty and shares');
  if (!sc('LODHA') || !loose('LODHA', 'Fresh FIR against former Lodha director')) throw new Error('regex self-check failed');

  const rollback: any[] = JSON.parse(fs.readFileSync(dir + 'rollback_plan.json', 'utf8'));
  const ids = rollback.map(r => r.id);
  const cur = new Map((await pool.query(
    `SELECT a.id, a.symbols AS art, s.symbols_json AS tw, s.title, COALESCE(s.summary,'') AS summary
       FROM news_articles a JOIN news_sentiment_items s ON s.id=a.id WHERE a.id = ANY($1)`, [ids])).rows.map((r: any) => [r.id, r]));
  const out: any[] = []; let restore = 0, changedArt = 0, removed = 0, keptUnsure = 0;
  for (const rb of rollback) {
    const r: any = cur.get(rb.id); if (!r) continue;
    const text = `${r.title} ${r.summary}`;
    const strict = strictFor(text);
    const names = [...new Set(extractSymbolsByName(text, index, 50))];
    const tags: string[] = rb.before_article.split(',').map((x: string) => x.trim()).filter(Boolean);
    const removable = (t: string) => !strict(t) && !loose(t, text) && (t === 'LODHA' || (names.length > 0 && !names.includes(t)));
    const keepArt = tags.filter(t => !removable(t));
    const twin = tags.filter(strict);
    removed += tags.length - keepArt.length; keptUnsure += tags.filter(t => !strict(t) && !removable(t)).length;
    if (twin.length) restore++;
    if (keepArt.join(',') !== rb.before_article) changedArt++;
    out.push({ id: rb.id, kind: 'A', cur_art: r.art, cur_tw: r.tw, new_art: keepArt.join(','), new_tw: twin.length ? JSON.stringify(twin) : (rb.before_twin ?? '[]'), before_art: rb.before_article, before_tw: rb.before_twin });
  }
  // Phase B: LODHA left anywhere (both tables), outside phase A
  const done = new Set(ids);
  const lod = (await pool.query(
    `SELECT a.id, a.symbols AS art, s.symbols_json AS tw, s.title, COALESCE(s.summary,'') AS summary
       FROM news_articles a JOIN news_sentiment_items s ON s.id=a.id WHERE a.symbols LIKE '%LODHA%' OR s.symbols_json LIKE '%LODHA%'`)).rows;
  let lodB = 0;
  for (const r of lod) {
    if (done.has(r.id)) continue;
    const text = `${r.title} ${r.summary}`;
    if (strictFor(text)('LODHA') || loose('LODHA', text)) continue;
    let tw: string[] = []; try { tw = JSON.parse(r.tw || '[]'); } catch { tw = []; }
    out.push({ id: r.id, kind: 'B', cur_art: r.art, cur_tw: r.tw, new_art: (r.art ?? '').split(',').filter((x: string) => x && x !== 'LODHA').join(','), new_tw: JSON.stringify(tw.filter(x => x !== 'LODHA')), before_art: r.art, before_tw: r.tw });
    lodB++;
  }
  console.log({ phaseA_rows: rollback.length, twinRestored: restore, articleRowsChanged: changedArt, tagsRemoved: removed, keptUnsure, phaseB_lodhaRowsCleaned: lodB });
  fs.writeFileSync(dir + (apply ? 'fixrun_applied.json' : 'fixrun_dry.json'), JSON.stringify(out));
  if (apply) {
    const c = await pool.connect();
    try {
      await c.query('BEGIN');
      for (const p of out) {
        await c.query(`UPDATE news_articles SET symbols=$1 WHERE id=$2 AND symbols IS NOT DISTINCT FROM $3`, [p.new_art, p.id, p.cur_art]);
        await c.query(`UPDATE news_sentiment_items SET symbols_json=$1 WHERE id=$2 AND symbols_json IS NOT DISTINCT FROM $3`, [p.new_tw, p.id, p.cur_tw]);
      }
      await c.query('COMMIT'); console.log('applied', out.length);
    } catch (e) { await c.query('ROLLBACK'); throw e; } finally { c.release(); }
  }
  await pool.end();
})();
