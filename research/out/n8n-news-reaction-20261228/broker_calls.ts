// Broker buy calls the site's parser finds in stored headlines. Usage: npx tsx broker_calls.ts <out.json>
import fs from 'node:fs';
import { dbAll } from '../../../src/server/dbAsync';
import { buildAliasIndex } from '../../../src/server/newsEntityTagger';
import { BROKER_CALL_ALIASES, parseBrokerCalls } from '../../../src/server/newsBrokerCalls';
const names = await dbAll<any>(`SELECT symbol, name FROM nse_stocks WHERE status = 'ACTIVE' AND name IS NOT NULL`);
const index = buildAliasIndex(names, BROKER_CALL_ALIASES);
const rows = await dbAll<any>(`SELECT title, source, published_at FROM news_sentiment_items
  WHERE published_at >= '2026-08-12' AND published_at < '2026-12-25' AND source NOT ILIKE '%announcements%' ORDER BY published_at`);
const out: any[] = [];
for (const r of rows) for (const c of parseBrokerCalls({ title: r.title }, index))
  if (c.symbol && c.action === 'BUY') out.push({ symbol: c.symbol, broker: c.broker, t0: new Date(r.published_at).toISOString(), source: r.source, title: r.title });
fs.writeFileSync(process.argv[2], JSON.stringify(out));
console.log(rows.length, 'headlines', out.length, 'buy calls', new Set(out.map(o => o.symbol)).size, 'stocks');
for (const o of out.filter((_, i) => i % Math.ceil(out.length / 12) === 0)) console.log(o.symbol, '|', o.broker, '|', o.title.slice(0, 110));
process.exit(0);
