#!/usr/bin/env node
/**
 * Publish a checked frontend build to dist/, which bharat-server serves when SERVE_FRONTEND=build.
 *
 *   npm run web:release              type-check, build, open the page in a browser, publish
 *   npm run web:release -- --rollback     put the previous release back
 *   npm run web:release -- --no-browser   publish even if no browser is installed to test with
 *
 * No restart is needed: index.html is read per request. Nothing in dist/ changes unless every check
 * passes. Old assets stay for KEEP_DAYS so a tab opened before a release can still load its pages.
 */
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const KEEP_DAYS = 14;

/** Local files index.html loads that are missing from the build. An empty list means it is complete. */
export function missingAssets(buildDir) {
  const indexPath = path.join(buildDir, 'index.html');
  if (!fs.existsSync(indexPath)) return ['index.html'];
  const html = fs.readFileSync(indexPath, 'utf8');
  const refs = [...html.matchAll(/(?:src|href)="(\/[^"/][^"]*)"/g)].map(m => m[1].split('?')[0]);
  if (!refs.some(r => r.endsWith('.js'))) return ['a script tag'];
  return refs.filter(r => !fs.existsSync(path.join(buildDir, r)));
}

/** rename that rides out Windows refusing while a request holds the target open. */
function replaceFile(from, to) {
  for (let attempt = 0; ; attempt++) {
    try { fs.renameSync(from, to); return; } catch (err) {
      if (attempt >= 20 || !['EPERM', 'EBUSY', 'EACCES'].includes(err.code)) throw err;
      Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 100);
    }
  }
}

export function publish(buildDir, distDir, now = Date.now()) {
  const missing = missingAssets(buildDir);
  if (missing.length) throw new Error(`Build is incomplete, missing: ${missing.join(', ')}`);
  fs.mkdirSync(distDir, { recursive: true });
  const current = new Set();
  for (const rel of fs.readdirSync(buildDir, { recursive: true }).map(String)) {
    const from = path.join(buildDir, rel);
    if (rel === 'index.html' || !fs.statSync(from).isFile()) continue;
    const to = path.join(distDir, rel);
    fs.mkdirSync(path.dirname(to), { recursive: true });
    fs.copyFileSync(from, to);
    fs.utimesSync(to, now / 1000, now / 1000);
    current.add(path.resolve(to));
  }
  // index.html goes last, in one rename: visitors get the old release or the new one, never a mix.
  const live = path.join(distDir, 'index.html');
  if (fs.existsSync(live)) fs.copyFileSync(live, path.join(distDir, 'index.previous.html'));
  fs.copyFileSync(path.join(buildDir, 'index.html'), path.join(distDir, 'index.next.html'));
  replaceFile(path.join(distDir, 'index.next.html'), live);

  const assets = path.join(distDir, 'assets');
  if (!fs.existsSync(assets)) return;
  for (const name of fs.readdirSync(assets)) {
    const file = path.join(assets, name);
    if (!current.has(path.resolve(file)) && fs.statSync(file).mtimeMs < now - KEEP_DAYS * 86_400_000) fs.unlinkSync(file);
  }
}

export function rollback(distDir) {
  const previous = path.join(distDir, 'index.previous.html');
  if (!fs.existsSync(previous)) throw new Error('No previous release to return to.');
  const html = fs.readFileSync(previous, 'utf8');
  const gone = [...html.matchAll(/(?:src|href)="(\/assets\/[^"]+)"/g)].map(m => m[1])
    .filter(r => !fs.existsSync(path.join(distDir, r)));
  if (gone.length) throw new Error(`The previous release's files were already removed: ${gone.join(', ')}`);
  fs.copyFileSync(previous, path.join(distDir, 'index.next.html'));
  replaceFile(path.join(distDir, 'index.next.html'), path.join(distDir, 'index.html'));
}

const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.json': 'application/json' };

/** Open the build in a real browser with no backend. True = it rendered, null = no browser here. */
export async function rendersInBrowser(buildDir) {
  const { chromium } = await import('playwright');
  // Playwright's own browser first, then the Edge or Chrome already on the machine.
  const choices = process.env.WEB_RELEASE_BROWSER
    ? [{ executablePath: process.env.WEB_RELEASE_BROWSER }] : [{}, { channel: 'msedge' }, { channel: 'chrome' }];
  let browser;
  for (const options of choices) {
    browser = await chromium.launch(options).catch(() => undefined);
    if (browser) break;
  }
  if (!browser) return null;
  const server = http.createServer((req, res) => {
    const url = (req.url ?? '/').split('?')[0];
    if (url.startsWith('/api')) { res.writeHead(503).end(); return; }
    let file = path.join(buildDir, path.normalize(url));
    if (!file.startsWith(buildDir) || !fs.existsSync(file) || !fs.statSync(file).isFile()) file = path.join(buildDir, 'index.html');
    res.writeHead(200, { 'Content-Type': MIME[path.extname(file)] ?? 'application/octet-stream' });
    fs.createReadStream(file).pipe(res);
  });
  try {
    await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(`http://127.0.0.1:${server.address().port}/`, { waitUntil: 'domcontentloaded' });
    const drew = await page.waitForFunction(() => (document.getElementById('root')?.innerText ?? '').trim().length > 0,
      undefined, { timeout: 30_000 }).then(() => true, () => false);
    if (!drew) console.error(`[web-release] The page stayed blank. ${errors.slice(0, 3).join(' | ')}`);
    return drew;
  } finally {
    await browser.close();
    server.closeAllConnections();
    server.close();
  }
}

function run(label, script, args) {
  console.log(`[web-release] ${label} ...`);
  const r = spawnSync(process.execPath, [path.join(ROOT, 'node_modules', script), ...args], { cwd: ROOT, stdio: 'inherit' });
  if (r.status !== 0) throw new Error(`${label} failed. The live site was not changed.`);
}

async function main() {
  const distDir = path.join(ROOT, 'dist');
  if (process.argv.includes('--rollback')) {
    rollback(distDir);
    console.log('[web-release] The previous release is live again.');
    return;
  }
  const buildDir = path.join(ROOT, 'dist-next');
  run('Type check', 'typescript/bin/tsc', ['--noEmit']);
  run('Build', 'vite/bin/vite.js', ['build', '--outDir', buildDir, '--emptyOutDir']);
  console.log('[web-release] Open the page in a browser ...');
  const rendered = await rendersInBrowser(buildDir);
  if (rendered === false) throw new Error('The built page did not render. The live site was not changed.');
  if (rendered === null && !process.argv.includes('--no-browser')) {
    throw new Error('No browser to test the page with. The live site was not changed. Pass --no-browser to publish untested.');
  }
  publish(buildDir, distDir);
  console.log('[web-release] Published. Open pages pick it up on their next reload.');
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main().catch(err => { console.error(`[web-release] ${err.message}`); process.exit(1); });
}
