import { describe, it, expect } from 'vitest';
// @ts-expect-error plain .mjs module
import { planDeploy, isNoop, unknownArgs } from '../deployPlan.mjs';

describe('planDeploy', () => {
  it('restarts bharat-server for server .ts but not for tests or docs', () => {
    expect(planDeploy(['src/server/jobWatchdog.ts']).restart).toEqual(['bharat-server']);
    expect(isNoop(planDeploy(['src/server/__tests__/a.test.ts', 'docs/session-log.md', 'CLAUDE.md']))).toBe(true);
  });

  it('restarts every Python importer for a shared src/server module', () => {
    // alphaquant-api puts src/server on sys.path and imports dozens of its modules (AF-20261228-20).
    expect(planDeploy(['src/server/unified_ranker.py']).restart).toEqual(['ml-api', 'chatbot', 'engine-worker', 'alphaquant-api']);
  });

  it('restarts only the services that load the file, when told what each one loads', () => {
    const loads = { 'ml-api': ['src/server/ml_ensemble.py'], 'engine-worker': [], 'alphaquant-api': ['src/server/ml_ensemble.py'] };
    expect(planDeploy(['src/server/ml_ensemble.py'], loads).restart).toEqual(['ml-api', 'alphaquant-api']);
    expect(isNoop(planDeploy(['src/server/some_fetcher.py'], loads))).toBe(true);
  });

  it('restarts only chatbot for chatbot code and only alphaquant-api for backend-python', () => {
    expect(planDeploy(['src/server/chatbot/app.py']).restart).toEqual(['chatbot']);
    expect(planDeploy(['backend-python/main.py']).restart).toEqual(['alphaquant-api']);
  });

  it('migrates for a migration and installs for manifests, into the right target', () => {
    expect(planDeploy(['migrations/1700_x.sql']).migrate).toBe(true);
    const p = planDeploy(['package.json', 'backend-python/requirements.txt', 'requirements.txt']);
    expect(p.npmInstall).toBe(true);
    expect([...p.pipInstall].sort()).toEqual(['backend-python', 'root']);
    expect(p.restart).toEqual(['bharat-server', 'ml-api', 'chatbot', 'engine-worker', 'alphaquant-api']);
  });

  it('rebuilds the frontend for src UI files without restarting the server', () => {
    const p = planDeploy(['src/v1/V1Routes.tsx']);
    expect(p.build).toBe(true);
    expect(p.restart).toEqual([]);
  });

  it('normalizes Windows separators and flags ecosystem changes', () => {
    expect(planDeploy(['src\\server\\queues.ts']).restart).toEqual(['bharat-server']);
    expect(planDeploy(['ecosystem.config.cjs']).ecosystemReload).toBe(true);
  });
});

describe('unknownArgs', () => {
  it('names every option the deploy script does not know, so --help never starts a deployment', () => {
    expect(unknownArgs(['--help'])).toEqual(['--help']);
    expect(unknownArgs(['--dry-run', '--dryrun', 'x'])).toEqual(['--dryrun', 'x']);
    expect(unknownArgs(['--pull', '--force', '--dry-run'])).toEqual([]);
    expect(unknownArgs([])).toEqual([]);
  });
});
