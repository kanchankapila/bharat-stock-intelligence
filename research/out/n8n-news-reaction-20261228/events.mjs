// Filings exactly as the n8n "News on current picks" workflow classifies them. Usage: node events.mjs <in.json> <out.json>
import fs from 'node:fs';
import { filingSubject, filingKind, isMajorFiling } from '../../../n8n/logic.mjs';
const rows = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const out = [];
for (const r of rows) {
  let tags = []; try { tags = JSON.parse(r.symbols_json ?? '[]'); } catch { /* no tag */ }
  if (!tags[0]) continue;
  const subject = filingSubject(r.summary);
  if (!subject) continue;
  const { copy, kind, label } = filingKind(subject);
  out.push({ id: r.id, symbol: tags[0], t0: r.published_at, copy, kind, label, major: isMajorFiling(r.summary, 'NSE Announcements'), sentiment: r.sentiment, impact: r.impact });
}
fs.writeFileSync(process.argv[3], JSON.stringify(out));
const c = {}; for (const o of out) if (o.major) c[o.kind] = (c[o.kind] ?? 0) + 1;
console.log(rows.length, out.length, out.filter((o) => o.major).length, Object.entries(c).sort((a, b) => b[1] - a[1]).slice(0, 25));
