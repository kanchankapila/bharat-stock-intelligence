import { readFileSync } from 'node:fs';
import yaml from 'js-yaml';
import { expect, it } from 'vitest';

type Step = { name?: string; run?: string; if?: string };
const { jobs } = yaml.load(readFileSync('.github/workflows/ci.yml', 'utf8')) as { jobs: Record<string, { steps: Step[] }> };

// AF-20261222-19: a dependency advisory stopped the job, so the unit tests were skipped in 54 of 63 red runs.
it('runs the dependency check in a job that holds no tests', () => {
  const holders = Object.values(jobs).filter(j => j.steps.some(s => s.run?.includes('security:check')));
  expect(holders).toHaveLength(1);
  expect(holders[0].steps.filter(s => s.run)).toHaveLength(1);
});

it('runs the unit tests even when an earlier check in the same job failed', () => {
  const step = jobs['build-test'].steps.find(s => s.run === 'npm test');
  expect(step?.if).toContain('!cancelled()');
});

// AF-20261226-27: every pull request commit was tested twice, once for the push and once for the pull request.
it.each(['ci.yml', 'bharat-alpha.yml'])('%s tests a pull request commit once, and drops a run a newer commit replaced', (file) => {
  const wf = yaml.load(readFileSync(`.github/workflows/${file}`, 'utf8')) as any;
  expect(wf.on.push.branches).toEqual(['main']);
  expect(wf.on.pull_request.branches).toEqual(['main']);
  expect(wf.concurrency).toEqual({
    group: '${{ github.workflow }}-${{ github.event.pull_request.number || github.sha }}',
    'cancel-in-progress': true,
  });
});
