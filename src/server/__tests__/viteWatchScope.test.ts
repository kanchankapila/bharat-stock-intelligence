import path from 'node:path';
import { resolveConfig } from 'vite';
import { describe, expect, it } from 'vitest';

const root = path.resolve(__dirname, '../../..');

// Vite opens one Windows directory handle per watched file. On 2026-12-24 the server held 23,942 of them,
// mostly backups, feature snapshots and scratch output that no page imports.
describe('vite watcher scope', () => {
  it('skips data and output folders at the repo root, and still watches the app', async () => {
    const config = await resolveConfig({ root, configFile: path.join(root, 'vite.config.ts'), logLevel: 'silent' }, 'serve');
    const rules = [config.server.watch?.ignored ?? []].flat();
    const skips = (file: string) => rules.some((r) => typeof r === 'function' && r(path.join(root, file)));

    for (const f of ['backups/x/a.csv', 'feature_store/a.parquet', 'data/ranker_snapshots/a.json', 'scratch/a.py',
      'research/out/a.csv', 'bharat_alpha/artifacts/a.json', '.cache/a', 'src/server/unified_ranker.py']) {
      expect(skips(f), f).toBe(true);
    }
    for (const f of ['', 'src', 'src/main.tsx', 'src/v1/V1Routes.tsx', 'src/index.css', 'src/shared/glossary.json', 'src/data/stocklist.ts',
      'src/components/data/Table.tsx', 'index.html']) {
      expect(skips(f), f).toBe(false);
    }
  });
});
