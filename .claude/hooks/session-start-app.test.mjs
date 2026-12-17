// AF-20261217-01: on 2026-12-16 node_modules was half-wiped (95 packages without package.json,
// tsx/dist/cli.mjs gone). After the 22:33 IST reboot pm2 listed bharat-server and engine-worker
// "online" while both crashed at import, for ~10 h, and this hook still said "looks wired
// correctly": it only checked that the node_modules DIRECTORY existed and never asked the server.
import { describe, expect, it } from 'vitest';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pickBash } from './run-session-start.mjs';

const source = readFileSync(new URL('./session-start.sh', import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const start = source.indexOf('  # pm2 starts bharat-server');
const end = source.indexOf('  if [ -d backend-python/venv ]');
const block = source.slice(start, end);
const command = `say() { printf '%s\\n' "$*"; }; problems=0;\n${block}\necho "problems=$problems app_down=$app_down"`;

// Async: spawnSync would block this process's event loop, so the test's own server could not answer.
async function runIn(cwd, port) {
  const { stdout } = await promisify(execFile)(pickBash(), ['-c', command], {
    cwd, env: { ...process.env, PORT: String(port) }, encoding: 'utf8', timeout: 8000,
  });
  return stdout;
}

describe('session-start / node_modules and app-server probes', () => {
  it('finds both probes in the script', () => {
    expect(start).toBeGreaterThan(0);
    expect(end).toBeGreaterThan(start);
  });

  it('does not close with "looks wired correctly" while the server is down', async () => {
    const summary = source.slice(source.indexOf('  if [ "$problems" -gt 0 ]; then'), source.indexOf('  exit 0\nfi'));
    expect(summary).toContain('looks wired correctly');
    const run = async (appDown) => (await promisify(execFile)(pickBash(), ['-c',
      `say() { printf '%s\\n' "$*"; }; problems=0; app_down=${appDown};\n${summary}`], { encoding: 'utf8' })).stdout;
    expect(await run(1)).toContain('bharat-server is DOWN');
    expect(await run(1)).not.toContain('looks wired correctly');
    expect(await run(0)).toContain('looks wired correctly');
  });

  it('flags a node_modules that exists but lost the pm2 entry file, and a server that does not answer', async () => {
    const half = mkdtempSync(join(tmpdir(), 'ss-half-'));
    const whole = mkdtempSync(join(tmpdir(), 'ss-whole-'));
    mkdirSync(join(half, 'node_modules', 'tsx', 'dist'), { recursive: true });
    mkdirSync(join(whole, 'node_modules', 'tsx', 'dist'), { recursive: true });
    writeFileSync(join(whole, 'node_modules', 'tsx', 'dist', 'cli.mjs'), '');
    const server = createServer((req, res) => { res.statusCode = req.url === '/api/health' ? 200 : 404; res.end(); });
    await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
    const port = server.address().port;
    try {
      const broken = await runIn(half, port);
      expect(broken).toContain('node_modules incomplete');
      expect(broken).toContain('problems=1');

      const healthy = await runIn(whole, port);
      expect(healthy).not.toContain('node_modules incomplete');
      expect(healthy).toContain(`bharat-server answers on 127.0.0.1:${port}`);
      expect(healthy).toContain('problems=0 app_down=0');
    } finally {
      await new Promise(resolve => server.close(resolve));
    }
    try {
      const down = await runIn(whole, port);
      expect(down).toContain(`bharat-server NOT answering on 127.0.0.1:${port}`);
      expect(down).toContain('problems=0 app_down=1');
    } finally {
      rmSync(half, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
      rmSync(whole, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
    }
  }, 20_000);
});
