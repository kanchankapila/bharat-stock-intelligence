import fs from 'fs';
import path from 'path';
import express, { type Express } from 'express';

export type FrontendMode = 'build' | 'vite';

/**
 * SERVE_FRONTEND=build serves the release that `npm run web:release` checked and published to dist/.
 * Otherwise Vite serves the working tree, where a saved file is live at once and a broken one blanks
 * the site. NODE_ENV=production keeps its older meaning of "build". With no published build, Vite is
 * used and said so: a missing release must not take the site down.
 */
export function chooseFrontendMode(
  distPath: string,
  env: NodeJS.ProcessEnv = process.env,
): { mode: FrontendMode; warning?: string } {
  const wantsBuild = env.SERVE_FRONTEND ? env.SERVE_FRONTEND === 'build' : env.NODE_ENV === 'production';
  if (!wantsBuild) return { mode: 'vite' };
  if (!fs.existsSync(path.join(distPath, 'index.html'))) {
    return {
      mode: 'vite',
      warning: `A built frontend was requested but ${path.join(distPath, 'index.html')} does not exist. ` +
        'Serving the working tree through Vite instead; run `npm run web:release`, then restart.',
    };
  }
  return { mode: 'build' };
}

export function mountBuiltFrontend(app: Express, distPath: string): void {
  // Asset names carry a content hash, so they never change; index.html names the current ones.
  app.use('/assets', express.static(path.join(distPath, 'assets'), { immutable: true, maxAge: '1y', index: false }));
  // Without this a missing script would fall through to index.html and fail as a MIME error.
  app.use('/assets', (_req, res) => { res.status(404).type('text/plain').send('Not found'); });
  app.use(express.static(distPath, { index: false }));
  app.get('*', (_req, res) => {
    res.set('Cache-Control', 'no-cache');
    res.sendFile(path.join(distPath, 'index.html'));
  });
}
