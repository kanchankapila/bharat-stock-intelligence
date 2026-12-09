import { describe, expect, it, vi } from 'vitest';

vi.mock('../dbAsync', () => ({
  dbGet: vi.fn(async () => undefined),
  dbAll: vi.fn(async () => [
    { check_id: 'dl-training-coverage', label: 'BiLSTM retrain', category: 'ml', critical: 0,
      status: 'pass', detail: 'Archived retrain trained all symbols' },
    { check_id: 'feature-store-freshness', label: 'feature_store freshness', category: 'ml', critical: 0,
      status: 'pass', detail: 'Latest feature row is fresh' },
  ]),
  dbRun: vi.fn(async () => 0),
  dbExec: vi.fn(async () => {}),
}));

const { getLatestDataQualityResults, runDataQualityChecks } = await import('../dataQualityChecks');
const { dbRun } = await import('../dbAsync');

describe('retired DL coverage does not masquerade as current health', () => {
  it('filters the archived verdict from public results but preserves active feature-store monitoring', async () => {
    expect(await getLatestDataQualityResults()).toMatchObject([{ id: 'feature-store-freshness' }]);
  });

  it('does not regenerate the retired verdict and removes it from the snapshot live set', async () => {
    const results = await runDataQualityChecks(new Date('2026-12-09T02:30:00Z'));
    expect(results.some(r => r.id === 'dl-training-coverage')).toBe(false);
    expect(results.some(r => r.id === 'feature-store-freshness')).toBe(true);
    const purge = vi.mocked(dbRun).mock.calls.find(([sql]) => sql.startsWith('DELETE FROM data_quality_results'));
    expect(purge).toBeDefined();
    expect(purge![1]).not.toContain('dl-training-coverage');
    expect(purge![1]).toContain('feature-store-freshness');
  });
});
