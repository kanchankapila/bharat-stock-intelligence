import { readFileSync } from 'node:fs';
import { expect, it } from 'vitest';

// AF-20261220-02: compose loads the override file automatically. Without a profile, a plain `docker compose up -d`
// started stale app containers that took production jobs off the shared Redis queues and marked them done unrun.
it('every app service in docker-compose.override.yml needs --profile apps', () => {
  const text = readFileSync('docker-compose.override.yml', 'utf8').replace(/\r\n/g, '\n');
  const blocks = text.slice(text.indexOf('\nservices:\n') + 11).split(/^(?=  [a-z][\w-]*:$)/m).filter(b => /^  [a-z]/.test(b));
  expect(blocks.length).toBe(4);
  expect(blocks.filter(b => !b.includes('profiles: ["apps"]')).map(b => b.split('\n')[0].trim())).toEqual([]);
});
