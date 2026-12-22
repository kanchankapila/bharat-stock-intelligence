import {
  generateStockAnalysis as generateGeminiStockAnalysis,
  analyzeCompanyProfile as analyzeGeminiCompanyProfile,
} from './geminiService';
import {
  generateStockAnalysis as generateBedrockStockAnalysis,
  analyzeCompanyProfile as analyzeBedrockCompanyProfile
} from './bedrockService';
import {
  generateStockVerdict as generateLmStudioStockAnalysis,
  analyzeCompanyProfile as analyzeLmStudioCompanyProfile,
} from './lmStudioService';

// ponytail: Ollama removed 2026-08-20 (local model didn't fit this box's 8GB VRAM, and the
// AI-sourced signal path measured net-negative anyway — see measurement.md). No third local
// option was added back in; bedrock/gemini were the only two providers. LM Studio (OpenAI-compatible,
// runs on weekends) is used whenever LM_STUDIO_BASE_URL is set, a Gemini key or not (AF-20261202-04,
// 2026-12-17: Gemini only when LM Studio is unconfigured). Bedrock is paid, so AWS keys alone never
// select it, only AI_PROVIDER=bedrock (AF-20261222-41). AI_PROVIDER overrides,
// except a 'gemini' with no key: that leftover .env line failed every profile sync (AF-20261220-03).
export function resolveAiProvider(env: NodeJS.ProcessEnv = process.env): string {
  if (env.AI_PROVIDER && (env.AI_PROVIDER !== 'gemini' || env.GEMINI_API_KEY)) return env.AI_PROVIDER;
  if (env.LM_STUDIO_BASE_URL) return 'lmstudio';
  return 'gemini';
}
const AI_PROVIDER = resolveAiProvider();

export interface StockAnalysis {
  sentiment: string;
  signal: "BUY" | "SELL" | "HOLD";
  entry?: number;
  target?: number;
  stopLoss?: number;
  reasoning: string;
  confidence: number;
  error?: string;
}

export interface ProfileAnalysis {
  high_growth_scope: boolean;
  in_news_for_growth: boolean;
  growth_score: number;
  reasoning: string;
  error?: string;
}

export async function generateStockAnalysis(symbol: string, data: any): Promise<StockAnalysis> {
  if (AI_PROVIDER === 'bedrock') {
    console.log(`[AI] Routing stock analysis for ${symbol} to Amazon Bedrock (Claude)`);
    return generateBedrockStockAnalysis(symbol, data);
  }
  if (AI_PROVIDER === 'lmstudio') {
    console.log(`[AI] Routing stock analysis for ${symbol} to LM Studio`);
    return generateLmStudioStockAnalysis(symbol, data) as any;
  }
  console.log(`[AI] Routing stock analysis for ${symbol} to Google Gemini`);
  return generateGeminiStockAnalysis(symbol, data) as any;
}

export async function analyzeCompanyProfile(symbol: string, description: string): Promise<ProfileAnalysis> {
  if (AI_PROVIDER === 'bedrock') {
    console.log(`[AI] Routing profile analysis for ${symbol} to Amazon Bedrock (Claude)`);
    return analyzeBedrockCompanyProfile(symbol, description);
  }
  if (AI_PROVIDER === 'lmstudio') {
    console.log(`[AI] Routing profile analysis for ${symbol} to LM Studio`);
    return analyzeLmStudioCompanyProfile(symbol, description) as any;
  }
  console.log(`[AI] Routing profile analysis for ${symbol} to Google Gemini`);
  return analyzeGeminiCompanyProfile(symbol, description) as any;
}
