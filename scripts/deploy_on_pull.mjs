#!/usr/bin/env node
// Deploys whatever a pull brought in, and proves it. Run on the deployment host (Windows):
//   node scripts/deploy_on_pull.mjs --pull      # fetch + ff-only pull, then deploy (scheduled / manual)
//   node scripts/deploy_on_pull.mjs             # deploy HEAD (what .githooks/post-merge calls)
//   node scripts/deploy_on_pull.mjs --dry-run   # print the plan only
//
// "Without a miss" comes from diffing against the last SUCCESSFULLY deployed sha (logs/deploy-state.json),
// not against the pre-pull HEAD: a run that failed, was deferred for active jobs, or never ran is
// retried by the next run instead of being forgotten. State only advances when every step passes.
//
// The outcome is published as a git note on the deployed commit (refs/notes/deploy), so the Mac
// reads it with `npm run deploy:status` over the same remote it pushes to. Restarts are on by
// default because requesting this mechanism is the approval; DEPLOY_ON_PULL_RESTART=0 turns the
// service-restart step into a reported "pending" instead.
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import 'dotenv/config';
import { planDeploy, isNoop, unknownArgs } from './lib/deployPlan.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const isWin = process.platform === 'win32';
const STATE = path.join(ROOT, 'logs', 'deploy-state.json');
const LOCK = path.join(ROOT, 'logs', 'deploy.lock');
const NOTES_REF = 'refs/notes/deploy';
const args = new Set(process.argv.slice(2));
const unknown = unknownArgs([...args]);
if (unknown.length) {
  console.error(`[deploy] unknown option ${unknown.join(' ')}. Nothing was done. Use --dry-run to see the plan, --pull to pull first, --force to repeat a deployment.`);
  process.exit(2);
}
const log = (m) => console.log(`[deploy] ${m}`);

function run(cmd, a, opts = {}) {
  // .cmd shims (pm2, npm) are not executables on Windows; route them through cmd.exe as argv.
  const win = isWin && ['pm2', 'npm', 'npx'].includes(cmd);
  const [file, fileArgs] = win ? ['cmd.exe', ['/d', '/s', '/c', cmd, ...a]] : [cmd, a];
  return execFileSync(file, fileArgs, {
    cwd: ROOT, encoding: 'utf8', maxBuffer: 32 * 1024 * 1024, stdio: ['ignore', 'pipe', 'pipe'], ...opts,
  }).trim();
}
const git = (...a) => run('git', a);
const venvPy = isWin
  ? path.join(ROOT, 'backend-python', 'venv', 'Scripts', 'python.exe')
  : path.join(ROOT, 'backend-python', 'venv', 'bin', 'python');

function readState() {
  try { return JSON.parse(fs.readFileSync(STATE, 'utf8')); } catch { return {}; }
}
function writeFile(p, obj) {
  fs.mkdirSync(path.dirname(p), { recursive: true });
  fs.writeFileSync(p, JSON.stringify(obj, null, 2));
}

function acquireLock() {
  fs.mkdirSync(path.dirname(LOCK), { recursive: true });
  try {
    fs.writeFileSync(LOCK, String(process.pid), { flag: 'wx' });
  } catch {
    const ageMin = (Date.now() - fs.statSync(LOCK).mtimeMs) / 60_000;
    if (ageMin < 60) throw new Error(`another deploy is running (lock ${ageMin.toFixed(0)}m old)`);
    fs.writeFileSync(LOCK, String(process.pid));
  }
}
const releaseLock = () => { try { fs.unlinkSync(LOCK); } catch { /* already gone */ } };

async function activeQueueJobs() {
  const { default: IORedis } = await import('ioredis');
  const redis = new IORedis({
    host: process.env.REDIS_HOST || '127.0.0.1',
    port: parseInt(process.env.REDIS_PORT || '6379', 10),
    password: process.env.REDIS_PASSWORD || undefined,
    maxRetriesPerRequest: 1, lazyConnect: true,
  });
  try {
    await redis.connect();
    let cursor = '0'; let active = 0;
    do {
      const [next, keys] = await redis.scan(cursor, 'MATCH', 'bull:*:active', 'COUNT', 500);
      cursor = next;
      for (const k of keys) active += await redis.llen(k);
    } while (cursor !== '0');
    return active;
  } finally {
    redis.disconnect();
  }
}

// Restart only at a zero-active boundary. If it never arrives the deploy is DEFERRED (state not
// advanced), so the next run retries rather than interrupting running jobs or forgetting the change.
async function waitForIdle(maxMinutes) {
  const deadline = Date.now() + maxMinutes * 60_000;
  for (;;) {
    let n;
    try { n = await activeQueueJobs(); } catch (e) { throw new Error(`cannot read queue state (${e.message}); refusing to restart blind`); }
    if (n === 0) return;
    if (Date.now() > deadline) throw new Error(`deferred: ${n} queue job(s) still active after ${maxMinutes}m`);
    log(`${n} active queue job(s); waiting`);
    await new Promise((r) => setTimeout(r, 30_000));
  }
}

function pm2List() { return JSON.parse(run('pm2', ['jlist'])); }

function verifyService(name, sha, startedAfterMs) {
  const p = pm2List().find((x) => x.name === name);
  if (!p) throw new Error(`${name}: not registered in pm2`);
  if (p.pm2_env?.status !== 'online') throw new Error(`${name}: status ${p.pm2_env?.status}`);
  if ((p.pm2_env?.pm_uptime ?? 0) < startedAfterMs) throw new Error(`${name}: did not restart`);
  if (p.pm2_env?.DEPLOY_SHA !== sha) throw new Error(`${name}: running DEPLOY_SHA=${p.pm2_env?.DEPLOY_SHA}, expected ${sha.slice(0, 12)}`);
}

async function heartbeat(ok, detail) {
  try {
    const { Pool } = await import('pg');
    const cs = process.env.POSTGRES_URL
      || `postgresql://${process.env.POSTGRES_USER || 'bharat'}:${encodeURIComponent(process.env.POSTGRES_PASSWORD || 'bharat')}`
      + `@${process.env.POSTGRES_HOST || '127.0.0.1'}:${process.env.POSTGRES_PORT || '5433'}/${process.env.POSTGRES_DB || 'bharat_intel'}`;
    const pool = new Pool({ connectionString: cs, max: 1, connectionTimeoutMillis: 10_000 });
    const now = Date.now();
    await pool.query(
      `INSERT INTO job_heartbeat (job_name, last_status, last_run_at, last_success_at, last_error, run_count, fail_count)
       VALUES ($1,$2,$3,$4,$5,1,$6)
       ON CONFLICT (job_name) DO UPDATE SET last_status=excluded.last_status, last_run_at=excluded.last_run_at,
         last_success_at=COALESCE(excluded.last_success_at, job_heartbeat.last_success_at), last_error=excluded.last_error,
         run_count=job_heartbeat.run_count+1, fail_count=job_heartbeat.fail_count+$6`,
      ['deploy-on-pull', ok ? 'success' : 'failed', now, ok ? now : null, ok ? null : detail.slice(0, 2000), ok ? 0 : 1],
    );
    await pool.end();
  } catch (e) {
    log(`WARNING: heartbeat not recorded: ${e.message}`);
  }
}

function publish(record) {
  try {
    git('notes', '--ref=deploy', 'add', '-f', '-m', JSON.stringify(record), record.sha);
    git('push', '--force', 'origin', NOTES_REF);
    log('deploy record pushed to origin (refs/notes/deploy)');
  } catch (e) {
    log(`WARNING: could not publish deploy record: ${String(e.stderr || e.message).slice(0, 300)}`);
  }
}

async function main() {
  if (args.has('--pull')) {
    git('fetch', 'origin', 'main');
    git('merge', '--ff-only', 'origin/main');
  }
  const sha = git('rev-parse', 'HEAD');
  const state = readState();
  const from = state.lastDeployedSha;
  if (from === sha && !args.has('--force')) { log(`HEAD ${sha.slice(0, 12)} already deployed`); return; }

  let changed;
  if (from) {
    changed = git('diff', '--name-only', from, sha).split('\n').filter(Boolean);
  } else {
    // First run: no baseline, so assume everything moved.
    changed = ['server.ts', 'src/server/_.py', 'src/server/chatbot/_.py', 'backend-python/_.py', 'migrations/_', 'src/_.tsx'];
    log('no deploy baseline; planning a full deploy');
  }
  const plan = planDeploy(changed);
  log(`${from ? from.slice(0, 12) : '(none)'} -> ${sha.slice(0, 12)}: ${changed.length} files; plan=${JSON.stringify({ ...plan, reasons: undefined })}`);
  if (args.has('--dry-run')) return;

  const record = { sha, from: from ?? null, at: new Date().toISOString(), host: process.env.COMPUTERNAME || process.env.HOSTNAME || 'unknown', steps: [], status: 'running' };
  const step = (name, fn) => {
    const t = Date.now();
    try { fn(); record.steps.push({ name, ok: true, ms: Date.now() - t }); log(`ok: ${name}`); }
    catch (e) { record.steps.push({ name, ok: false, error: String(e.stderr || e.message).slice(0, 500) }); throw e; }
  };

  acquireLock();
  try {
    const restartAllowed = process.env.DEPLOY_ON_PULL_RESTART !== '0';
    if (plan.restart.length && restartAllowed) await waitForIdle(Number(process.env.DEPLOY_IDLE_WAIT_MIN || 45));

    if (plan.npmInstall) step('npm install', () => run('npm', ['install', '--no-audit', '--no-fund']));
    if (plan.pipInstall.length) {
      // Windows cannot replace a .pyd a running service holds open, so stop importers first.
      if (isWin && restartAllowed) plan.restart.filter((s) => s !== 'bharat-server').forEach((s) => step(`pm2 stop ${s}`, () => run('pm2', ['stop', s])));
      for (const t of plan.pipInstall) {
        const req = t === 'root' ? 'requirements.txt' : 'backend-python/requirements.txt';
        step(`pip install ${req}`, () => run(venvPy, ['-m', 'pip', 'install', '-r', req]));
      }
    }
    if (plan.migrate) {
      step('migrate:up', () => run('npm', ['run', 'migrate:up']));
      step('schema:drift', () => run('npm', ['run', 'schema:drift']));
    }
    if (plan.build) step('web:release', () => run('npm', ['run', 'web:release']));

    const startedAfter = Date.now();
    if (plan.restart.length && !restartAllowed) {
      record.pendingRestart = plan.restart;
      log(`restart disabled; pending: ${plan.restart.join(', ')}`);
    } else {
      for (const s of plan.restart) {
        step(`pm2 restart ${s}`, () => run('pm2', ['restart', s, '--update-env'], { env: { ...process.env, DEPLOY_SHA: sha } }));
      }
      if (plan.restart.length) await new Promise((r) => setTimeout(r, 15_000));
      for (const s of plan.restart) step(`verify ${s}`, () => verifyService(s, sha, startedAfter));
    }
    if (plan.ecosystemReload) {
      record.manual = ['ecosystem.config.cjs changed: run `pm2 startOrReload ecosystem.config.cjs --update-env` after an idle check'];
    }

    const clean = !record.pendingRestart && !record.manual;
    record.status = clean ? 'ok' : 'partial';
    if (clean) writeFile(STATE, { lastDeployedSha: sha, at: record.at });
    await heartbeat(clean, (record.pendingRestart || record.manual || []).join('; '));
    publish(record);
    process.exitCode = clean ? 0 : 1;
  } catch (e) {
    record.status = /^deferred/.test(e.message) ? 'deferred' : 'failed';
    record.error = e.message.slice(0, 500);
    log(`${record.status.toUpperCase()}: ${record.error}`);
    await heartbeat(false, record.error);
    publish(record);
    process.exitCode = 1;
  } finally {
    releaseLock();
  }
}

main().catch((e) => { console.error(`[deploy] fatal: ${e.stack || e}`); process.exitCode = 1; });
