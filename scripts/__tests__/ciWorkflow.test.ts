import { readFileSync } from 'node:fs';
import yaml from 'js-yaml';
import { expect, it } from 'vitest';

type Step = { name?: string; run?: string; if?: string };
const { jobs } = yaml.load(readFileSync('.github/workflows/ci.yml', 'utf8')) as { jobs: Record<string, { steps: Step[] }> };

// AF-20261222-14: a dependency advisory stopped the job, so the unit tests were skipped in 54 of 63 red runs.
it('runs the dependency check in a job that holds no tests', () => {
  const holders = Object.values(jobs).filter(j => j.steps.some(s => s.run?.includes('security:check')));
  expect(holders).toHaveLength(1);
  expect(holders[0].steps.filter(s => s.run)).toHaveLength(1);
});

it('runs the unit tests even when an earlier check in the same job failed', () => {
  const step = jobs['build-test'].steps.find(s => s.run === 'npm test');
  expect(step?.if).toContain('!cancelled()');
});
