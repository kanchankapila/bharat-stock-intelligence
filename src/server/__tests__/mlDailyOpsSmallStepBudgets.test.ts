import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';

// 2026-11-30: earnings_beat_features.py (normally 2-5 s) and bse_event_classifier.py (15-35 s) both
// ran past their 60 s budget in the evening's DB contention and failed the whole ml-daily-ops run
// (durations 73.6 s and 65.9 s; the next night ran 1.9 s and 15 s). Budget them like the other
// contention-clipped steps (iv_features, AF-20260919-01): 5 min.
const src = readFileSync(new URL('../queues.ts', import.meta.url), 'utf8').replace(/\r\n/g, '\n');

describe('ml-daily-ops small steps keep contention headroom', () => {
  for (const script of ['earnings_beat_features.py', 'bse_event_classifier.py']) {
    it(`${script} runs with at least a 5 minute timeout`, () => {
      const at = src.indexOf(`runPython('${script}'`);
      expect(at, 'call not found').toBeGreaterThan(0);
      const call = src.slice(at, src.indexOf(')', at + 40) + 1);
      expect(call).toMatch(/\[\],\s*5 \* 60_000\)/);
    });
  }
});
