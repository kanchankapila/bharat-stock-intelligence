// CI gate: the full `npm audit` (dev tooling included) fails on every advisory except the named, expiring exceptions below.
import { execSync } from 'node:child_process';
import { pathToFileURL } from 'node:url';

// { id, until, why } per advisory with no patched release.
export const ACCEPTED = [
  // bullmq 5 bundles cron-parser 4.9.0; 4.x has no fix (patched in 5.10.1) and only bullmq 6 moves to 5.x.
  // bullmq parses only cron patterns written in our code (queues.ts, *.jobs.ts), never user input. AF-20261222-06.
  { id: 'GHSA-r9w7-75q6-r884', until: '2027-02-28', why: 'bullmq 5 nested cron-parser 4.x, code-constant patterns only' },
];

export function unaccepted(audit, accepted = ACCEPTED, today = new Date().toISOString().slice(0, 10)) {
  const live = new Set(accepted.filter(a => a.until >= today).map(a => a.id));
  const bad = new Set();
  for (const [name, v] of Object.entries(audit.vulnerabilities ?? {})) {
    for (const a of v.via.filter(x => typeof x === 'object')) {
      const id = String(a.url ?? '').split('/').pop();
      if (!live.has(id)) bad.add(`${name}: ${a.title} (${id || a.source})`);
    }
  }
  return [...bad];
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  let raw;
  try { raw = execSync('npm audit --include=dev --json', { encoding: 'utf8', maxBuffer: 64e6 }); }
  catch (e) { raw = e.stdout; }
  const audit = JSON.parse(raw);
  if (audit.error) { console.error('npm audit failed:', audit.error.summary ?? audit.error); process.exit(1); }
  const bad = unaccepted(audit);
  if (bad.length) { console.error('Unaccepted advisories:\n' + bad.join('\n')); process.exit(1); }
  console.log(`Dependency security OK (${ACCEPTED.length} accepted exception(s), see scripts/securityCheck.mjs).`);
}
