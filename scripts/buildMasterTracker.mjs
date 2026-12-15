// Generates docs/master-tracker.md: a read-only, derived view over docs/audit-findings.md
// (open rows) and the audit/research documents that reference its IDs. State lives only in the ledger.
import { readFileSync, writeFileSync, readdirSync, existsSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const read = (p) => readFileSync(resolve(root, p), 'utf8');
const check = process.argv.includes('--check');
const OUT = 'docs/master-tracker.md';

const rows = read('docs/audit-findings.md').split('\n').filter((l) => l.startsWith('| AF-'))
  .map((l) => l.split('|').slice(1, -1).map((c) => c.trim())).filter((c) => c.length === 8)
  .map(([id, found, cls, finding, lane, status, immunized, closed]) => ({ id, found, cls, finding, lane, status, immunized, closed }));
const isOpen = (r) => !r.closed || r.closed === '—' || r.closed === '-';
const open = rows.filter(isOpen);
const clean = (s) => s.replace(/\*\*/g, '').replace(/\s+/g, ' ').replace(/\|/g, '/');
const clip = (s, n) => { const t = clean(s); return t.length > n ? `${t.slice(0, n - 1).trimEnd()}…` : t; };
const recheck = (r) => (r.status.match(/Recheck:\s*(\d{4}-\d{2}-\d{2})/) || [])[1] || '';

const bucket = (r) => {
  const s = r.status;
  if (/DEPLOY-PENDING/.test(s)) return '2. Deploy-pending (restart / migration needed)';
  if (/needs a user decision|NEEDS A USER DECISION|^DECISION$/i.test(s) || r.lane === 'DECISION') return '1. Needs a user decision';
  if (/calendar-blocked/i.test(s)) return '3. Calendar-blocked (waiting on elapsed time)';
  if (/depends on|^DEPENDS/i.test(s) || r.lane === 'DEPENDS') return '4. Depends on another row';
  if (/EVIDENCE/.test(r.lane)) return '5. Evidence / measurement required';
  if (r.lane === 'FIX') return '6. Fix lane (actionable now)';
  return '7. Investigate / monitor / accept';
};

const groups = new Map();
for (const r of open) {
  const b = bucket(r);
  if (!groups.has(b)) groups.set(b, []);
  groups.get(b).push(r);
}

const docs = [];
const add = (dir, re) => {
  if (!existsSync(resolve(root, dir))) return;
  for (const f of readdirSync(resolve(root, dir))) if (re.test(f)) docs.push(`${dir}/${f}`);
};
add('docs', /\.md$/); add('docs/audits', /\.md$/);
const skip = new Set(['docs/audit-findings.md', 'docs/audit-findings-archive.md', 'docs/session-log.md', 'docs/master-tracker.md']);
const openIds = new Set(open.map((r) => r.id));
const docRows = docs.filter((d) => !skip.has(d)).map((d) => {
  const ids = [...new Set(read(d).match(/AF-\d{8}-\d+/g) || [])];
  const o = ids.filter((i) => openIds.has(i));
  return { d, ids, o };
});

const L = [];
L.push('# Master tracker — audit, research and observation items');
L.push('');
L.push('> **Generated — do not edit.** Rebuild with `node scripts/buildMasterTracker.mjs`; `--check` fails if stale.');
L.push('> A read-only view of [audit-findings.md](./audit-findings.md), the only backlog. Close items there');
L.push('> (date + evidence, see `.claude/rules/findings-ledger.md`), then rebuild. Nothing here owns state.');
L.push('');
L.push(`Ledger: ${rows.length} rows, **${open.length} open**, ${rows.length - open.length} closed. Source: \`docs/audit-findings.md\`.`);
L.push('');
L.push('| Bucket | Open |', '|---|---|');
for (const k of [...groups.keys()].sort()) L.push(`| ${k.slice(3)} | ${groups.get(k).length} |`);
L.push('');
const due = open.filter((r) => recheck(r)).sort((a, b) => recheck(a).localeCompare(recheck(b)));
L.push('## Next rechecks', '');
L.push('| Recheck | ID | Lane | Item |', '|---|---|---|---|');
for (const r of due.slice(0, 15)) L.push(`| ${recheck(r)} | ${r.id} | ${r.lane} | ${clip(r.cls, 70)} |`);
L.push('');
L.push('## Open items by what blocks them', '');
for (const k of [...groups.keys()].sort()) {
  L.push(`### ${k.slice(3)} (${groups.get(k).length})`, '');
  L.push('| ID | Found | Lane | Class | Current state | Recheck |', '|---|---|---|---|---|---|');
  for (const r of groups.get(k).sort((a, b) => a.found.localeCompare(b.found)))
    L.push(`| ${r.id} | ${r.found} | ${r.lane.slice(0, 20)} | ${clip(r.cls, 55)} | ${clip(r.status, 220)} | ${recheck(r)} |`);
  L.push('');
}
L.push('## Source documents and the open items they feed', '');
L.push('Documents that cite ledger IDs. “Open” counts rows still open in the ledger.', '');
L.push('| Document | AF ids cited | Open | Open IDs |', '|---|---|---|---|');
for (const x of docRows.filter((x) => x.ids.length).sort((a, b) => b.o.length - a.o.length || a.d.localeCompare(b.d)))
  L.push(`| [${x.d.replace('docs/', '')}](./${x.d.replace('docs/', '')}) | ${x.ids.length} | ${x.o.length} | ${x.o.slice(0, 6).join(', ')}${x.o.length > 6 ? ', …' : ''} |`);
const none = docRows.filter((x) => !x.ids.length);
if (none.length) {
  L.push('', '### Documents citing no ledger ID', '');
  L.push('Reference or narrative material with no tracked follow-up; if one holds an action, open a ledger row and link it.', '');
  for (const x of none) L.push(`- [${x.d.replace('docs/', '')}](./${x.d.replace('docs/', '')})`);
}
L.push('');

const START = '<!-- digests:start -->';
const END = '<!-- digests:end -->';
const prev = existsSync(resolve(root, OUT)) ? read(OUT) : '';
const kept = prev.includes(START) && prev.includes(END)
  ? prev.slice(prev.indexOf(START), prev.indexOf(END) + END.length)
  : `${START}\n${END}`;
L.push('## Document digests', '', 'Hand-maintained summaries (preserved on regeneration); the only part of this file that is edited by hand.', '', kept, '');

const out = L.join('\n');
if (check) {
  if (prev !== out) { console.error(`[master-tracker] ${OUT} is stale; run node scripts/buildMasterTracker.mjs`); process.exit(1); }
  console.log('[master-tracker] OK');
} else {
  writeFileSync(resolve(root, OUT), out);
  console.log(`wrote ${OUT}: ${open.length} open of ${rows.length}`);
}
