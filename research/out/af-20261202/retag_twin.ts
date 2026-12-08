import fs from 'fs';
import { Pool } from 'pg';
import { buildAliasIndex, extractSymbolsByName, NEWS_ALIAS_OVERRIDES, isOrdinaryWord } from '../../../src/server/newsEntityTagger';

const apply = process.argv.includes('--apply');
const out = process.argv[2];
const url = fs.readFileSync('D:/Github/bharat-stock-intelligence/.env', 'utf8').match(/^POSTGRES_URL=(.+)$/m)![1].trim();

(async () => {
  const pool = new Pool({ connectionString: url });
  const stocks = (await pool.query(`SELECT symbol, name FROM nse_stocks WHERE status='ACTIVE' AND name IS NOT NULL`)).rows;
  const index = buildAliasIndex(stocks, NEWS_ALIAS_OVERRIDES);
  const rows = (await pool.query(
    `SELECT a.id, a.symbols AS art_symbols, s.title, COALESCE(s.summary,'') AS summary, s.symbols_json
       FROM news_articles a JOIN news_sentiment_items s ON s.id = a.id
      WHERE a.source = 'MoneyControl Stock News' AND a.symbols IS NOT NULL AND a.symbols <> ''
        AND (s.symbols_json IS NULL OR s.symbols_json IN ('', '[]'))`)).rows;
  const nameOf = new Map<string, string>(stocks.map((x: any) => [x.symbol, x.name as string]));
  const SUFFIX = /(ltd|limited|india|industries|enterprises?|corporation|corp|inc|company|co)\.?/gi;
  const loose = (sym: string, text: string): boolean => {
    const words = (nameOf.get(sym) ?? '').replace(SUFFIX, ' ').replace(/[^A-Za-z0-9& ]/g, ' ').split(/\s+/).filter(Boolean);
    if (!words.length) return false;
    const first = words[0];
    const key = first.length >= 5 && !isOrdinaryWord(first) ? first : words.slice(0, 2).join(' ');
    if (isOrdinaryWord(key)) return false;
    return new RegExp(`\b${key.replace(/[^A-Za-z0-9& ]/g, '\$&')}`, 'i').test(text);
  };
  const plan: any[] = [];
  let restore = 0, cleanRows = 0, keptUnsure = 0; const removedBy: Record<string, number> = {};
  for (const r of rows) {
    const text = `${r.title} ${r.summary}`;
    const byName = new Set(extractSymbolsByName(text, index, 50));
    const tags: string[] = r.art_symbols.split(',').map((x: string) => x.trim()).filter(Boolean);
    const strict = (t: string) => byName.has(t) || (!isOrdinaryWord(t) && new RegExp(`\b${t.replace(/[^A-Za-z0-9]/g, '\$&')}\b`, 'i').test(text));
    const okTwin = tags.filter(strict);
    // remove from news_articles only when the tag fails both tests AND there is positive evidence of a wrong
    // tag: the proven generic-feed symbol (LODHA, 1,780 rows on 11-23) or text that names a different stock.
    const names = [...byName];
    const removable = (t: string) => !strict(t) && !loose(t, text) && (t === 'LODHA' || (names.length > 0 && !names.includes(t)));
    const keepArt = tags.filter(t => !removable(t));
    tags.filter(removable).forEach(t => { removedBy[t] = (removedBy[t] || 0) + 1; });
    if (okTwin.length) restore++;
    if (keepArt.length !== tags.length) cleanRows++;
    keptUnsure += tags.filter(t => !strict(t) && !removable(t)).length;
    plan.push({ id: r.id, before_article: r.art_symbols, before_twin: r.symbols_json, keep: keepArt, twin: okTwin });
  }
  const top = Object.entries(removedBy).sort((a, b) => b[1] - a[1]);
  console.log({ rows: rows.length, twinRowsRestored: restore, articleRowsChanged: cleanRows, tagsRemoved: top.reduce((a, e) => a + e[1], 0), tagsKeptUnsureNotRestored: keptUnsure });
  console.log('removed by symbol:', top.slice(0, 12).map(e => e.join(':')).join(' '));
  fs.writeFileSync(out, JSON.stringify(plan));
  if (apply) {
    const c = await pool.connect();
    try {
      await c.query('BEGIN');
      for (const p of plan) {
        if (p.keep.join(',') !== p.before_article) await c.query(`UPDATE news_articles SET symbols = $1 WHERE id = $2 AND symbols = $3`, [p.keep.join(','), p.id, p.before_article]);
        if (p.twin.length) await c.query(`UPDATE news_sentiment_items SET symbols_json = $1 WHERE id = $2 AND (symbols_json IS NULL OR symbols_json IN ('', '[]'))`, [JSON.stringify(p.twin), p.id]);
      }
      await c.query('COMMIT'); console.log('applied');
    } catch (e) { await c.query('ROLLBACK'); throw e; } finally { c.release(); }
  }
  await pool.end();
})();
