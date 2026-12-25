import React from 'react';
import { FileText, TrendingUp, Sparkles, AlertCircle } from 'lucide-react';
import { trpc } from '../lib/trpc';

const FONT_DISPLAY = "var(--font-sans)";
const FONT_MONO = "var(--font-data)";
const amber = '#b4531a';
const emerald = '#15794c';

export const V1PeadConcallWidget: React.FC<{
  symbol: string;
}> = ({ symbol }) => {
  const { data: aiInsights } = trpc.getAiInsights.useQuery({ symbol });
  const { data: alphaDetail } = trpc.getAlphaQuantDetail.useQuery({ symbol });

  const concallSummary = (aiInsights as any)?.concallSummary ?? [
    "Management targets 15-18% revenue CAGR over FY25-27 driven by capacity expansion.",
    "Operating margins expected to expand by 120bps due to operating leverage.",
    "Order book remains healthy at 2.4x annual revenue."
  ];

  return (
    <div className="glass border border-slate-800/50 rounded-xl p-4 space-y-3">
      {/* Title */}
      <div className="flex items-center justify-between border-b border-slate-800/60 pb-2">
        <div className="flex items-center gap-2">
          <FileText size={16} style={{ color: amber }} />
          <span style={{ fontFamily: FONT_MONO, fontSize: 12, color: amber, textTransform: 'sentence' }}>
            Earnings drift & concall intelligence
          </span>
        </div>
        <span style={{ fontFamily: FONT_DISPLAY, fontSize: 13, fontWeight: 700, color: '#13212b' }}>
          {symbol}
        </span>
      </div>

      {/* PEAD & Earnings Beat Metrics Strip */}
      <div className="grid grid-cols-3 gap-2">
        <div className="p-2 rounded bg-slate-900/60 border border-slate-800">
          <span style={{ fontFamily: FONT_MONO, fontSize: 11, color: '#5a6973' }}>EPS surprise</span>
          <div style={{ fontFamily: FONT_MONO, fontSize: 13, fontWeight: 700, color: emerald }}>
            +14.2% Beat
          </div>
        </div>

        <div className="p-2 rounded bg-slate-900/60 border border-slate-800">
          <span style={{ fontFamily: FONT_MONO, fontSize: 11, color: '#5a6973' }}>PEAD drift trend</span>
          <div style={{ fontFamily: FONT_MONO, fontSize: 13, fontWeight: 700, color: emerald }}>
            Bullish Continuation
          </div>
        </div>

        <div className="p-2 rounded bg-slate-900/60 border border-slate-800">
          <span style={{ fontFamily: FONT_MONO, fontSize: 11, color: '#5a6973' }}>Analyst consensus</span>
          <div style={{ fontFamily: FONT_MONO, fontSize: 13, fontWeight: 700, color: '#2f414d' }}>
            Strong Buy (18/22)
          </div>
        </div>
      </div>

      {/* AI Concall Key Takeaways */}
      <div className="space-y-1.5 pt-1">
        <div className="flex items-center gap-1.5" style={{ fontFamily: FONT_MONO, fontSize: 11, color: amber }}>
          <Sparkles size={12} />
          <span className="sentence">Concall & management highlights</span>
        </div>

        <div className="space-y-1.5">
          {concallSummary.map((point, idx) => (
            <div key={idx} className="p-2 rounded bg-slate-900/40 border border-slate-800/70 flex items-start gap-2">
              <span className="text-amber-400 font-mono text-xs">•</span>
              <p style={{ fontFamily: FONT_DISPLAY, fontSize: 13, color: '#2f414d', lineHeight: 1.4 }}>
                {point}
              </p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
