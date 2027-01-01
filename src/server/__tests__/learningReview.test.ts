import { describe, it, expect, vi } from 'vitest';

vi.mock('../dbAsync', () => ({ dbAll: vi.fn(async () => []) }));
vi.mock('../telegramService', () => ({
  sanitizeMarkdown: (s: string) => s,
  telegramService: { sendMarkdownMessage: vi.fn(async () => true) },
}));

import { formatLearningReview, sendLearningReview } from '../learningReview';
import { telegramService } from '../telegramService';

const att = {
  horizon: 5, calls: 120, hits: 50, misses: 70,
  overall: { hit_rate: 50 / 120, mean_excess_pct: -0.21, eff_dates: 9.4, low_data: true },
  cause_share: { WRONG_PICK: 0.6, STOP_TOO_TIGHT: 0.25, COST: 0.15, EVENT: 0 },
  buckets: { adt_band: { '1-10cr': { mean_excess_pct: -0.9, t_eff: -2.6, low_data: false }, '50cr+': { mean_excess_pct: 0.2, t_eff: 0.4, low_data: false } } },
  stops: { winner_mae_p80_pct: -4.2, median_stop_dist_pct: -3.1, winners_whose_mae_crossed_stop: 0.31 },
};

describe('weekly learning review (AF-20261119)', () => {
  it('reports the cause mix, the stop study and reliable losing buckets', () => {
    const text = formatLearningReview(att, { status: 'OK', candidates: [], arms: { reblend_learned: { verdict: 'LOW-DATA' } } }, '2026-11-20');
    expect(text).toContain('Buys for days, held 5 sessions (120)');
    expect(text).toContain('LOW-DATA');
    expect(text.indexOf('wrong pick')).toBeLessThan(text.indexOf('stop too tight'));
    expect(text).not.toContain('event (ex-date');                        // a zero share is not listed
    expect(text).toContain('80% of the Buys that beat the average stock dipped no more than 4.2%');
    expect(text).toContain('adt_band 1-10cr');
    expect(text).not.toContain('adt_band 50cr+');
    expect(text).toContain('no arm has earned promotion');
  });

  it('leads with money beside a random stock, each Buy over its own plan, the rest as background (AF-20270101-01)', () => {
    const own = { hit_rate_per_date: 0.45, random_hit_rate: 0.44, mean_net_return_pct: -0.5, random_net_return_pct: -0.45, win_rate: 0.41, random_win_rate: 0.4, eff_dates: 14.8, low_data: true };
    const text = formatLearningReview({
      ...att, overall: own, miss_lagged_sector_share: 0.878, random_miss_lagged_sector_share: 0.888,
      horizons: {
        '0': { horizon: 0, calls: 900, calls_shown: 0, overall: own },
        '15': { horizon: 15, calls: 300, overall: { ...own, mean_net_return_pct: 0.8 } },
        '63': { horizon: 63, calls: 2000, overall: own },
      },
    }, null, 'd');
    expect(text).toContain('Buys for days, held 5 sessions (120): an average Buy lost ₹50, a random stock lost ₹45. Made money 41% of the time (random 40%). ' +
      'Beat the average stock 45% (random 44%). 14.8 independent windows, LOW-DATA.');
    expect(text).toContain('Buys for weeks, held 15 sessions (300): an average Buy made ₹80');
    const background = text.indexOf('Background only');
    expect(text.indexOf('held 15')).toBeLessThan(background);
    for (const t of ['Same day, never shown', 'held 63']) expect(text.indexOf(t)).toBeGreaterThan(background);
    expect(text).toContain('88% of them lagged their own sector; for a random stock that did worse it is 89%');
    expect(text).toContain('We have no long-term picks.');
    expect(text).not.toMatch(/\bhit\b/);
  });

  it('names a promotion candidate and flags an invalid gate', () => {
    expect(formatLearningReview(att, { status: 'OK', candidates: ['reblend_learned'] }, 'd')).toContain('Promotion candidate:* reblend_learned');
    expect(formatLearningReview(null, { status: 'INVALID' }, 'd')).toContain('INVALID');
  });

  it('sends only on Fridays IST', async () => {
    expect(await sendLearningReview(new Date('2026-11-19T14:00:00Z'))).toBe(false);   // Thursday
    expect(telegramService.sendMarkdownMessage).not.toHaveBeenCalled();
    expect(await sendLearningReview(new Date('2026-11-20T14:00:00Z'))).toBe(true);    // Friday
  });
});
