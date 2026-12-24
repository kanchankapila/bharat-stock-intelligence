/**
 * Time, peak memory and failures of every Python step of ml-daily-ops (the core run) and
 * ml-nightly-extras (what the ranking does not read), per night, from the server
 * logs (pythonRunner.ts already logs all three; app-*.log is kept 14 days). Read-only.
 *
 *   node scripts/nightlyStepReport.mjs [--logs logs] [--json out.json]
 *
 * A night starts at `backfill_technical_features.py --full-today`, which only ml-daily-ops runs.
 * Steps that are not Python (post-close scan, outcome resolution and scoring over HTTP) are not
 * logged per step: their time, and waits for a Python slot, show up as the gap before the next step.
 */
import fs from 'fs';
import path from 'path';
import zlib from 'zlib';
import { fileURLToPath } from 'url';

const ANCHOR = 'backfill_technical_features.py --full-today';
const NIGHT_MS = 9 * 3_600_000;
const ms = (ts) => Date.parse(`${ts.replace(' ', 'T')}Z`); // log times carry no zone; only differences matter

/** One processor's Python steps in source order, as "script args". */
export function chainSteps(queuesSource, processor = 'processMlDailyOps') {
  const start = queuesSource.indexOf(`async function ${processor}`);
  if (start < 0) return [];
  const body = queuesSource.slice(start, queuesSource.indexOf('\n}', start)).replace(/^\s*\/\/.*$/gm, '');
  return [...body.matchAll(/runPython\(\s*'([^']+)'\s*,\s*\[([^\]]*)\]/g)]
    .map((m) => [m[1], ...[...m[2].matchAll(/'([^']*)'/g)].map((a) => a[1])].join(' '));
}

/** Minutes from the start of the night to the end of its last core step. */
export function coreMinutes(night, coreSteps) {
  const core = new Set(coreSteps);
  const ends = night.runs.filter((r) => core.has(r.step)).map((r) => r.end);
  return ends.length ? (Math.max(...ends) - night.runs[0].start) / 60_000 : null;
}

/** One record per Python run. A run that wrote to both streams logs two lines; keep one. */
export function parseRuns(lines) {
  const runs = new Map();
  for (const line of lines) {
    if (!line.includes('"[PY] ')) continue;
    let r;
    try { r = JSON.parse(line); } catch { continue; }
    if (!r.script || !Number.isFinite(r.durationMs)) continue;
    const step = [r.script, ...(r.args ?? [])].join(' ');
    const key = `${step}|${r.durationMs}|${r.timestamp.slice(0, 16)}`;
    const failed = r.level === 'error' || Boolean(runs.get(key)?.failed);
    const end = ms(r.timestamp);
    runs.set(key, { step, start: end - r.durationMs, end, durationMs: r.durationMs, peakMb: r.peakMemMb ?? null, failed });
  }
  return [...runs.values()].sort((a, b) => a.start - b.start);
}

export function nights(runs, steps) {
  const wanted = new Set(steps);
  const anchors = runs.filter((r) => r.step === ANCHOR);
  return anchors.map((a, i) => {
    const until = Math.min(a.start + NIGHT_MS, anchors[i + 1]?.start ?? Infinity);
    const seen = new Set();
    const own = runs.filter((r) => r.start >= a.start && r.start < until && wanted.has(r.step)
      && !seen.has(r.step) && seen.add(r.step));
    let last = a.start;
    const withGap = own.map((r) => {
      const gapMs = Math.max(0, r.start - last);
      last = Math.max(last, r.end);
      return { ...r, gapMs };
    });
    return {
      start: new Date(a.start).toISOString().slice(0, 16).replace('T', ' '),
      totalMin: (last - a.start) / 60_000,
      missing: steps.filter((s) => !seen.has(s)),
      runs: withGap,
    };
  });
}

const median = (xs) => {
  const s = [...xs].sort((a, b) => a - b);
  const mid = s.length >> 1;
  return s.length % 2 ? s[mid] : (s[mid - 1] + s[mid]) / 2;
};

export function summarise(allNights, steps) {
  return steps.map((step) => {
    const rs = allNights.flatMap((n) => n.runs.filter((r) => r.step === step));
    const peaks = rs.map((r) => r.peakMb).filter((p) => p != null);
    return {
      step,
      nights: rs.length,
      medianMin: rs.length ? median(rs.map((r) => r.durationMs)) / 60_000 : null,
      maxMin: rs.length ? Math.max(...rs.map((r) => r.durationMs)) / 60_000 : null,
      medianGapMin: rs.length ? median(rs.map((r) => r.gapMs)) / 60_000 : null,
      maxPeakMb: peaks.length ? Math.max(...peaks) : null,
      failures: rs.filter((r) => r.failed).length,
    };
  });
}

function main() {
  const arg = (name, dflt) => {
    const i = process.argv.indexOf(name);
    return i > 0 ? process.argv[i + 1] : dflt;
  };
  const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
  const dir = arg('--logs', path.join(root, 'logs'));
  const source = fs.readFileSync(path.join(root, 'src', 'server', 'queues.ts'), 'utf8');
  const core = chainSteps(source);
  const steps = [...new Set([...core, ...chainSteps(source, 'processMlNightlyExtras')])];
  const runs = fs.readdirSync(dir).filter((f) => /^app-\d{4}-\d{2}-\d{2}\.log(\.\d+)?(\.gz)?$/.test(f)).sort().flatMap((f) => {
    const raw = fs.readFileSync(path.join(dir, f));
    return parseRuns((f.endsWith('.gz') ? zlib.gunzipSync(raw) : raw).toString('utf8').split('\n'));
  }).sort((a, b) => a.start - b.start);
  const ns = nights(runs, steps);
  const rows = summarise(ns, steps);
  const out = arg('--json');
  if (out) fs.writeFileSync(out, JSON.stringify({ nights: ns, steps: rows }, null, 1));

  const f = (x, d = 1) => (x == null ? '-' : x.toFixed(d));
  for (const n of ns) {
    console.log(`${n.start}  ${f(n.totalMin, 0)} min, core done after ${f(coreMinutes(n, core), 0)}, ${n.runs.length}/${steps.length} steps, `
      + `failed: ${n.runs.filter((r) => r.failed).map((r) => r.step.split(' ')[0]).join(', ') || 'none'}`);
  }
  console.log('\nstep | nights | median min | max min | gap before (median min) | peak MB | failures');
  for (const r of rows) {
    console.log([r.step, r.nights, f(r.medianMin), f(r.maxMin), f(r.medianGapMin), f(r.maxPeakMb, 0), r.failures].join(' | '));
  }
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) main();
