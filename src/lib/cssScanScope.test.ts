import { readFileSync } from 'node:fs';
import { expect, it } from 'vitest';

// AF-20261221-22: with no source(), Tailwind scans the whole repo. A deleted dependency copy left in that scan made
// index.css fail to build, and every page went blank.
it('Tailwind scans only the app source', () => {
  expect(readFileSync('src/index.css', 'utf8')).toMatch(/^@import "tailwindcss" source\("\.\.\/src"\);/m);
});
