import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import express from 'express';
import fs from 'fs';
import http from 'http';
import os from 'os';
import path from 'path';
import type { AddressInfo } from 'net';
import { chooseFrontendMode, mountBuiltFrontend } from '../frontendServing';
import { missingAssets, publish, rollback } from '../../../scripts/webRelease.mjs';

let root: string;
const at = (...p: string[]) => path.join(root, ...p);
const write = (file: string, text: string) => { fs.mkdirSync(path.dirname(file), { recursive: true }); fs.writeFileSync(file, text); };
const build = (dir: string, hash: string) => {
  write(at(dir, 'index.html'), `<link href="https://fonts.example/x.css"><script type="module" src="/assets/index-${hash}.js"></script>`);
  write(at(dir, 'assets', `index-${hash}.js`), `// ${hash}`);
};
beforeEach(() => { root = fs.mkdtempSync(path.join(os.tmpdir(), 'web-release-')); });
afterEach(() => { fs.rmSync(root, { recursive: true, force: true }); });

describe('which frontend is served', () => {
  it('stays on Vite unless a build is asked for', () => {
    build('dist', 'a');
    expect(chooseFrontendMode(at('dist'), {})).toEqual({ mode: 'vite' });
    expect(chooseFrontendMode(at('dist'), { SERVE_FRONTEND: 'vite', NODE_ENV: 'production' })).toEqual({ mode: 'vite' });
    expect(chooseFrontendMode(at('dist'), { SERVE_FRONTEND: 'build' })).toEqual({ mode: 'build' });
    expect(chooseFrontendMode(at('dist'), { NODE_ENV: 'production' })).toEqual({ mode: 'build' });
  });

  it('falls back to Vite, with a warning, when nothing was published', () => {
    const r = chooseFrontendMode(at('dist'), { SERVE_FRONTEND: 'build' });
    expect(r.mode).toBe('vite');
    expect(r.warning).toMatch(/web:release/);
  });

  it('serves pages uncached, assets cached, and 404s a missing asset instead of sending HTML', async () => {
    build('dist', 'a');
    const app = express();
    mountBuiltFrontend(app, at('dist'));
    const server = http.createServer(app);
    await new Promise<void>(r => server.listen(0, '127.0.0.1', r));
    const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
    try {
      for (const url of ['/', '/stock/TCS']) {
        const page = await fetch(base + url);
        expect(await page.text()).toContain('index-a.js');
        expect(page.headers.get('cache-control')).toBe('no-cache');
      }
      expect((await fetch(`${base}/assets/index-a.js`)).headers.get('cache-control')).toMatch(/immutable/);
      expect((await fetch(`${base}/assets/gone.js`)).status).toBe(404);
    } finally { await new Promise(r => server.close(r)); }
  });
});

describe('publishing a release', () => {
  it('refuses an incomplete build and leaves the live one alone', () => {
    build('dist', 'a');
    build('next', 'b');
    fs.unlinkSync(at('next', 'assets', 'index-b.js'));
    expect(missingAssets(at('next'))).toEqual(['/assets/index-b.js']);
    expect(() => publish(at('next'), at('dist'))).toThrow(/incomplete/);
    expect(fs.readFileSync(at('dist', 'index.html'), 'utf8')).toContain('index-a.js');
  });

  it('keeps recent old assets for open tabs, drops old ones, and can roll back', () => {
    build('dist', 'a');
    write(at('dist', 'assets', 'ancient.js'), 'x');
    fs.utimesSync(at('dist', 'assets', 'ancient.js'), 1, 1);
    build('next', 'b');
    publish(at('next'), at('dist'));
    expect(fs.readFileSync(at('dist', 'index.html'), 'utf8')).toContain('index-b.js');
    expect(fs.existsSync(at('dist', 'assets', 'index-a.js'))).toBe(true);
    expect(fs.existsSync(at('dist', 'assets', 'ancient.js'))).toBe(false);
    rollback(at('dist'));
    expect(fs.readFileSync(at('dist', 'index.html'), 'utf8')).toContain('index-a.js');
  });
});

// dist/ is the live site (SERVE_FRONTEND=build). Only scripts/webRelease.mjs may write there.
describe('nothing but web:release touches the live dist/ (AF-20261226-28)', () => {
  const read = (f: string) => fs.readFileSync(path.resolve(f), 'utf8');

  it('a plain vite build writes elsewhere', async () => {
    const { resolveConfig } = await import('vite');
    const config = await resolveConfig({ configFile: path.resolve('vite.config.ts'), logLevel: 'silent' }, 'build');
    expect(config.build.outDir).toBe('dist-next');
  });

  it('npm run clean leaves it alone, and a deploy after a pull releases instead of building over it', () => {
    expect(JSON.parse(read('package.json')).scripts.clean).toBe('rm -rf dist-next');
    expect(read('scripts/deploy_on_pull.mjs')).toContain("['run', 'web:release']");
    expect(read('scripts/deploy_on_pull.mjs')).not.toContain("['run', 'build']");
  });

  it('the container image, which serves dist/ too, still builds into it', () => {
    expect(read('docker/bharat-server.Dockerfile')).toContain('npm run build -- --outDir dist');
  });
});
