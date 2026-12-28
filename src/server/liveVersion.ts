import fs from 'fs';
import path from 'path';
import { execFile } from 'child_process';
import { promisify } from 'util';
import { dbAll } from './dbAsync';
import { chooseFrontendMode } from './frontendServing';

/**
 * Which commit each running service and the published pages come from, for the n8n "merged but not
 * live" message (n8n/README.md). A service loads its code when it starts, so its version is the commit
 * the repository folder was at then, read from git's own record of that (the reflog). Work is often
 * edited here, restarted and merged afterwards, so the commit alone calls loaded files stale: `edited`
 * lists the files that really changed on disk since.
 * Known limit: `web:release -- --rollback` rewrites index.html, so an older release reads as new. Stamp
 * the commit into dist/ if rollbacks become common.
 */
export interface LiveVersion {
  /** Commit the laptop's folder is at now. */
  checkout: string;
  /** Database changes in the folder that the database has not recorded as applied. */
  migrations: string[];
  web: { commit: string; since: string; edited: string[] } | null;
  /** `loads` lists the Python files the service imports; null for bharat-server. */
  services: { name: string; commit: string; since: string; loads: string[] | null; edited: string[] }[];
}

type Pm2App = { name: string; pm2_env: { status: string; pm_uptime: number } };

const ENTRY: Record<string, string | null> = {
  'bharat-server': null,
  'alphaquant-api': 'backend-python/main.py',
  'ml-api': 'src/server/python_api.py',
  chatbot: 'src/server/chatbot/app.py',
  'engine-worker': 'src/server/worker_service.py',
};
const IMPORT_ROOTS = ['src/server', 'backend-python', 'src/server/chatbot', ''];

/** The repository's own Python files that `entry` imports, directly or not, late imports included. */
export function pythonFilesLoaded(entry: string, root: string): string[] {
  const seen = new Set<string>();
  const queue = [entry];
  const isFile = (f: string) => fs.statSync(path.join(root, f), { throwIfNoEntry: false })?.isFile() ?? false;
  const add = (base: string) => {
    for (const f of [`${base}.py`, `${base}/__init__.py`]) if (!seen.has(f) && isFile(f)) queue.push(f);
  };
  while (queue.length) {
    const file = queue.pop()!;
    if (seen.has(file)) continue;
    seen.add(file);
    const text = fs.readFileSync(path.join(root, file), 'utf8').replace(/^\ufeff/, '');
    for (const m of text.matchAll(/^[ \t]*(?:from[ \t]+(\.*)([\w.]*)[ \t]+import[ \t]+(\([^)]*\)|[^\n]+)|import[ \t]+([^\n]+))/gm)) {
      const names = (m[3] ?? m[4]).replace(/#[^\n]*/g, '').replace(/[()\\]/g, ' ').split(',').map(n => n.trim().split(/\s+/)[0]).filter(n => /^[\w.]+$/.test(n));
      const modules = m[3] ? [m[2], ...names.map(n => [m[2], n].filter(Boolean).join('.'))].filter(Boolean) : names;
      const from = m[1] ? [path.posix.join(path.posix.dirname(file), ...Array<string>(m[1].length - 1).fill('..'))] : IMPORT_ROOTS;
      for (const mod of modules) for (const dir of from) add(path.posix.join(dir, mod.replace(/\./g, '/')));
    }
  }
  return [...seen].sort();
}

/** The tracked files whose content on disk is newer than `ms`. */
export function editedSince(ms: number, tracked: string[], root: string): string[] {
  return tracked.filter(f => (fs.statSync(path.join(root, f), { throwIfNoEntry: false })?.mtimeMs ?? 0) > ms);
}

export function unappliedMigrations(tracked: string[], applied: string[]): string[] {
  const done = new Set(applied);
  return tracked.filter(f => f.startsWith('migrations/')).map(f => path.posix.parse(f).name).filter(n => !done.has(n));
}

export async function buildLiveVersion(deps: {
  root: string;
  webReleasedAt: number | null;
  pm2: () => Promise<Pm2App[]>;
  tracked: () => Promise<string[]>;
  appliedMigrations: () => Promise<string[]>;
  commitAt: (at?: number) => Promise<string>;
}): Promise<LiveVersion> {
  const tracked = await deps.tracked();
  const at = async (ms: number) => ({ commit: await deps.commitAt(ms), since: new Date(ms).toISOString(), edited: editedSince(ms, tracked, deps.root) });
  const running = (await deps.pm2()).filter(a => a.name in ENTRY && a.pm2_env.status === 'online');
  return {
    checkout: await deps.commitAt(),
    migrations: unappliedMigrations(tracked, await deps.appliedMigrations()),
    web: deps.webReleasedAt === null ? null : await at(deps.webReleasedAt),
    services: await Promise.all(running.map(async a => {
      const entry = ENTRY[a.name];
      return { name: a.name, ...await at(a.pm2_env.pm_uptime), loads: entry && pythonFilesLoaded(entry, deps.root) };
    })),
  };
}

const run = promisify(execFile);
const OPTIONS = { windowsHide: true, timeout: 15_000, maxBuffer: 32 * 1024 * 1024 };

async function pm2List(): Promise<Pm2App[]> {
  // pm2 is a .cmd file on Windows, which only cmd.exe can start.
  const { stdout } = process.platform === 'win32'
    ? await run('cmd.exe', ['/d', '/s', '/c', 'pm2', 'jlist'], OPTIONS) : await run('pm2', ['jlist'], OPTIONS);
  return JSON.parse(stdout.slice(stdout.indexOf('[{')));
}

async function commitAt(at?: number): Promise<string> {
  const { stdout } = await run('git', ['rev-parse', at === undefined ? 'HEAD' : `HEAD@{${new Date(at).toISOString()}}`], OPTIONS);
  return stdout.trim();
}

async function trackedFiles(): Promise<string[]> {
  return (await run('git', ['ls-files', '-z'], OPTIONS)).stdout.split('\0').filter(Boolean);
}

async function appliedMigrations(): Promise<string[]> {
  return (await dbAll('SELECT name FROM pgmigrations') as { name: string }[]).map(r => r.name);
}

let cached: { at: number; value: Promise<LiveVersion> } | null = null;

/** Reused for a minute: the route is public and each answer starts a few processes. */
export function getLiveVersion(root = process.cwd()): Promise<LiveVersion> {
  if (cached && Date.now() - cached.at < 60_000) return cached.value;
  const dist = path.join(root, 'dist');
  const webReleasedAt = chooseFrontendMode(dist).mode === 'build' ? fs.statSync(path.join(dist, 'index.html')).mtimeMs : null;
  const value = buildLiveVersion({ root, webReleasedAt, pm2: pm2List, tracked: trackedFiles, appliedMigrations, commitAt });
  cached = { at: Date.now(), value };
  value.catch(() => { cached = null; });
  return value;
}
