import { describe, it, expect, vi, afterEach } from 'vitest';
import { resolveAiProvider } from '../../services/aiService';
import { generateStockVerdict } from '../../services/lmStudioService';

describe('LM Studio fallback (AF-20261202-04)', () => {
  afterEach(() => { vi.unstubAllGlobals(); vi.unstubAllEnvs(); });

  it('picks lmstudio whenever it is configured (AI_PROVIDER still wins)', () => {
    expect(resolveAiProvider({ LM_STUDIO_BASE_URL: 'http://x/v1' } as any)).toBe('lmstudio');
    expect(resolveAiProvider({ LM_STUDIO_BASE_URL: 'http://x/v1', GEMINI_API_KEY: 'k' } as any)).toBe('lmstudio');
    expect(resolveAiProvider({ GEMINI_API_KEY: '  ', LM_STUDIO_BASE_URL: 'http://x/v1' } as any)).toBe('lmstudio');
    expect(resolveAiProvider({} as any)).toBe('gemini');
    expect(resolveAiProvider({ AI_PROVIDER: 'gemini', GEMINI_API_KEY: 'k', LM_STUDIO_BASE_URL: 'http://x/v1' } as any)).toBe('gemini');
    expect(resolveAiProvider({ AI_PROVIDER: 'gemini', GEMINI_API_KEY: '', LM_STUDIO_BASE_URL: 'http://x/v1' } as any)).toBe('lmstudio');
  });

  it('never picks the paid provider just because AWS keys exist (AF-20261222-61)', () => {
    const aws = { AWS_ACCESS_KEY_ID: 'a', AWS_SECRET_ACCESS_KEY: 'b' };
    expect(resolveAiProvider(aws as any)).toBe('gemini');
    expect(resolveAiProvider({ ...aws, LM_STUDIO_BASE_URL: 'http://x/v1' } as any)).toBe('lmstudio');
    expect(resolveAiProvider({ ...aws, AI_PROVIDER: 'bedrock' } as any)).toBe('bedrock');
  });

  it('parses a fenced, think-prefixed verdict and clamps confidence', async () => {
    vi.stubEnv('LM_STUDIO_BASE_URL', 'http://x/v1');
    vi.stubGlobal('fetch', vi.fn(async () => ({
      ok: true,
      json: async () => ({ choices: [{ message: { content: '<think>x</think>```json\n{"sentiment":"Bullish","signal":"buy","reasoning":"ok","confidence":140}\n```' } }] }),
    })));
    const out: any = await generateStockVerdict('TCS', { a: 1 });
    expect(out).toMatchObject({ signal: 'BUY', sentiment: 'Bullish', confidence: 100 });
  }, 30_000);

  it('degrades honestly when LM Studio is unreachable', async () => {
    vi.stubEnv('LM_STUDIO_BASE_URL', 'http://x/v1');
    vi.stubGlobal('fetch', vi.fn(async () => { throw new Error('ECONNREFUSED'); }));
    const out: any = await generateStockVerdict('TCS', {});
    expect(out).toMatchObject({ error: 'AI_ANALYSIS_FAILED', signal: 'HOLD', confidence: 0 });
  }, 30_000);
});
