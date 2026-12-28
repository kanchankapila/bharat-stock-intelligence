import { describe, expect, test } from 'vitest';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { buildLiveVersion, editedSince, pythonFilesLoaded, unappliedMigrations } from '../liveVersion';

const COMMIT = 'a'.repeat(40);
const app = (name: string, status = 'online') => ({ name, pm2_env: { status, pm_uptime: Date.parse('2026-12-28T03:40:31Z'), POSTGRES_URL: 'postgres://secret' } });

describe('pythonFilesLoaded', () => {
  test('follows imports through files, late imports and package modules, and leaves out the rest', () => {
    const root = fs.mkdtempSync(path.join(os.tmpdir(), 'live-'));
    const write = (f: string, text: string) => { fs.mkdirSync(path.dirname(path.join(root, f)), { recursive: true }); fs.writeFileSync(path.join(root, f), text); };
    write('backend-python/main.py', '\ufefffrom app import (\n    pcr,\n)\n\ndef f():\n    import scorer as s, json\n');
    write('backend-python/app/__init__.py', '');
    write('backend-python/app/pcr.py', 'import numpy\n');
    write('src/server/scorer.py', 'from db_compat import connect\nimport scorer\n');
    write('src/server/db_compat.py', '');
    write('src/server/unused_fetcher.py', '');
    expect(pythonFilesLoaded('backend-python/main.py', root)).toEqual([
      'backend-python/app/__init__.py', 'backend-python/app/pcr.py', 'backend-python/main.py', 'src/server/db_compat.py', 'src/server/scorer.py']);
  });

  test('finds the shared modules the real services import', () => {
    const root = path.resolve(__dirname, '../../..');
    expect(pythonFilesLoaded('backend-python/main.py', root)).toContain('src/server/db_compat.py');
    expect(pythonFilesLoaded('src/server/python_api.py', root)).toContain('src/server/db_compat.py');
  });
});

test('editedSince lists the tracked files changed after a time, and skips deleted ones', () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'live-'));
  const T = Date.parse('2026-12-28T03:40:31Z');
  for (const [f, at] of [['old.ts', T - 1000], ['new.ts', T + 1000]] as const) { fs.writeFileSync(path.join(root, f), ''); fs.utimesSync(path.join(root, f), at / 1000, at / 1000); }
  expect(editedSince(T, ['old.ts', 'new.ts', 'deleted.ts'], root)).toEqual(['new.ts']);
});

test('unappliedMigrations compares the tracked files with what the database recorded', () => {
  expect(unappliedMigrations(['migrations/1_a.sql', 'migrations/2_b.sql', 'src/server/a.ts'], ['1_a'])).toEqual(['2_b']);
});

describe('buildLiveVersion', () => {
  const root = path.resolve(__dirname, '../../..');
  test('reports running services only, with the commit of their start time, and nothing else from pm2', async () => {
    const asked: string[] = [];
    const v = await buildLiveVersion({ root, webReleasedAt: null, pm2: async () => [app('bharat-server'), app('ml-api'), app('chatbot', 'stopped'), app('pm2-logrotate')],
      tracked: async () => ['migrations/1_a.sql', 'migrations/2_b.sql', 'deleted.ts'], appliedMigrations: async () => ['1_a'],
      commitAt: async (at) => { asked.push(at ? new Date(at).toISOString() : 'now'); return COMMIT; } });
    expect(v.services.map(s => s.name)).toEqual(['bharat-server', 'ml-api']);
    expect(v.services[0]).toEqual({ name: 'bharat-server', commit: COMMIT, since: '2026-12-28T03:40:31.000Z', loads: null, edited: expect.any(Array) });
    expect(v.migrations).toEqual(['2_b']);
    expect(v.services[1].loads).toContain('src/server/python_api.py');
    expect(v.web).toBeNull();
    expect(asked).toContain('now');
    expect(JSON.stringify(v)).not.toContain('secret');
  });
});
