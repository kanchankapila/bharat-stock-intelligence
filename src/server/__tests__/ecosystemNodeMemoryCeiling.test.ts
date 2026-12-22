import { createRequire } from 'node:module';
import path from 'node:path';
import { Worker } from 'node:worker_threads';
import { describe, expect, it } from 'vitest';
import { quantWorkerExecArgv } from '../quantScoringService';

const ROOT = path.resolve(__dirname, '..', '..', '..');
const { apps } = createRequire(import.meta.url)(path.join(ROOT, 'ecosystem.config.cjs')) as { apps: any[] };

describe('bharat-server memory limits', () => {
  // tsx's CLI starts a second node process without node_args, so pm2 measured and limited the
  // launcher (15 MB) while the server itself had neither limit (2026-12-22).
  it('runs the server in the process pm2 starts, with both limits on it', () => {
    const app = apps.find((a) => a.name === 'bharat-server');
    expect(path.relative(ROOT, app.script)).toBe('server.ts');
    expect(app.node_args).toContain('--import tsx');
    expect(app.node_args).toMatch(/--max-old-space-size=\d+/);
    expect(app.max_memory_restart).toBeTruthy();
  });

  it('still lets the quant-scoring worker thread start under those node args', async () => {
    const app = apps.find((a) => a.name === 'bharat-server');
    const worker = new Worker("require('node:worker_threads').parentPort.postMessage('started')", {
      eval: true,
      execArgv: quantWorkerExecArgv(app.node_args.split(' ')),
    });
    expect(await new Promise((resolve, reject) => { worker.once('message', resolve); worker.once('error', reject); })).toBe('started');
  });
});
