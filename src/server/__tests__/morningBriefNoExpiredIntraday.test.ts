import { beforeEach, describe, expect, it, vi } from 'vitest';

const renderDigest = vi.fn();
const buildRecommendationsDigest = vi.fn();

vi.mock('../telegramRecommendations', () => ({
  buildRecommendationsDigest: (...args: unknown[]) => buildRecommendationsDigest(...args),
  renderDigest: (...args: unknown[]) => renderDigest(...args),
  splitForTelegram: (text: string) => [text],
}));
vi.mock('../signalAccuracyDigest', () => ({
  buildAccuracyDigest: vi.fn(async () => null),
  formatAccuracyScorecard: vi.fn(),
}));
vi.mock('../dbAsync', () => ({ dbGet: vi.fn(async () => undefined) }));
vi.mock('../telegramService', () => ({
  telegramService: { sendMarkdownMessage: vi.fn(async () => true) },
}));

describe('morning brief lifecycle honesty', () => {
  beforeEach(() => {
    buildRecommendationsDigest.mockReset();
    renderDigest.mockReset();
    buildRecommendationsDigest.mockResolvedValue({
      date: '2026-10-09',
      regime: 'NEUTRAL',
      longTerm: [{ symbol: 'POSITIONAL' }],
      totalBuys: 2,
    });
    renderDigest.mockReturnValue('POSITIONAL PICKS');
  });

  it('asks for no same-day calls and passes the list through as built (AF-20270101-01)', async () => {
    const { buildMorningBrief } = await import('../morningBrief');
    await buildMorningBrief();
    expect(buildRecommendationsDigest).toHaveBeenCalledWith();
    expect(renderDigest.mock.calls[0][0]).not.toHaveProperty('intraday');
  });
});
