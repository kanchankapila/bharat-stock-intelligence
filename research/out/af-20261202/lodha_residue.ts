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
      WHERE a.symbols LIKE '%LODHA%' OR s.symbols_json LIKE '%LODHA%'`)).rows;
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
  for (const r of rows) {
    const text = `${r.title} ${r.summary}`;
    const byName = new Set(extractSymbolsByName(text, index, 50));
    const strict = byName.has('LODHA') || new RegExp('\bLODHA\b', 'i').test(text);
    if (strict || loose('LODHA', text)) continue;
    const art: string[] = (r.art_symbols ?? '').split(',').map((x: string) => x.trim()).filter(Boolean);
    let tw: string[] = []; try { tw = JSON.parse(r.symbols_json || '[]'); } catch { tw = []; }
    plan.push({ id: r.id, before_article: r.art_symbols, before_twin: r.symbols_json,
                keep_article: art.filter(x => x !== 'LODHA'), keep_twin: tw.filter(x => x !== 'LODHA') });
  }
  console.log({ lodhaRows: rows.length, toClean: plan.length });
  fs.writeFileSync(out, JSON.stringify(plan));
  if (apply) {
    const c = await pool.connect();
    try {
      await c.query('BEGIN');
      for (const p of plan) {
        await c.query(`UPDATE news_articles SET symbols = $1 WHERE id = $2 AND symbols = $3`, [p.keep_article.join(','), p.id, p.before_article]);
        await c.query(`UPDATE news_sentiment_items SET symbols_json = $1 WHERE id = $2 AND symbols_json IS NOT DISTINCT FROM $3`, [JSON.stringify(p.keep_twin), p.id, p.before_twin]);
      }
      await c.query('COMMIT'); console.log('applied');
    } catch (e) { await c.query('ROLLBACK'); throw e; } finally { c.release(); }
  }
  await pool.end();
})();
