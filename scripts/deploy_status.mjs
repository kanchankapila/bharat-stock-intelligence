#!/usr/bin/env node
// Mac side: is what I pushed what Windows is running? Reads the deploy record Windows publishes
// to refs/notes/deploy. Exit 0 only when origin/main's newest commit has an 'ok' record.
//   npm run deploy:status
import { execFileSync } from 'node:child_process';

const git = (...a) => execFileSync('git', a, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] }).trim();

try {
  git('fetch', 'origin', 'main');
  try {
    git('fetch', 'origin', '+refs/notes/deploy:refs/notes/deploy');
  } catch (e) {
    // Before Windows's first deploy the ref does not exist; that is "no record", not a fetch failure.
    if (!/couldn't find remote ref/.test(String(e.stderr))) throw e;
  }
} catch (e) {
  console.error(`[deploy-status] fetch failed: ${String(e.stderr || e.message).slice(0, 200)}`);
  process.exit(2);
}

const pushed = git('rev-parse', 'origin/main');
const recent = git('rev-list', '--max-count=200', 'origin/main').split('\n');
let found = null;
for (const sha of recent) {
  let raw = '';
  try { raw = git('notes', '--ref=deploy', 'show', sha); } catch { continue; }
  try { found = { sha, ...JSON.parse(raw) }; break; } catch { /* unreadable note: keep looking */ }
}

if (!found) {
  console.log(`pushed ${pushed.slice(0, 12)}; no deploy record yet -- Windows has not run deploy_on_pull.mjs`);
  process.exit(1);
}
const behind = recent.indexOf(found.sha);
const failedSteps = (found.steps || []).filter((s) => !s.ok).map((s) => s.name);
console.log(`pushed   ${pushed.slice(0, 12)}`);
console.log(`deployed ${found.sha.slice(0, 12)} at ${found.at} on ${found.host} -> ${found.status}${failedSteps.length ? ` (failed: ${failedSteps.join(', ')})` : ''}`);
if (found.error) console.log(`error    ${found.error}`);
if (found.pendingRestart) console.log(`pending restart: ${found.pendingRestart.join(', ')}`);
if (found.manual) found.manual.forEach((m) => console.log(`manual   ${m}`));
if (behind > 0) console.log(`Windows is ${behind} commit(s) behind origin/main`);
process.exit(behind === 0 && found.status === 'ok' ? 0 : 1);
