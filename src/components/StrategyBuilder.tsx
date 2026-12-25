import React, { useState } from 'react';
import { trpc } from '../lib/trpc';
import { Play, Settings2, ShieldCheck, Target, Zap } from 'lucide-react';
import { motion } from 'motion/react';

export default function StrategyBuilder() {
  const [evalDays, setEvalDays] = useState(15);
  const [iterations, setIterations] = useState(10);
  const [strategies, setStrategies] = useState('Momentum, Value');

  const optimizeMutation = trpc.optimizeScreenerWeights.useMutation();

  const handleRunOptimizer = () => {
    optimizeMutation.mutate({
      horizonDays: evalDays === 5 ? 5 : 15,
      iterations: Math.max(50, iterations),
    });
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="v1-title-page">
          Visual Strategy Builder
        </h2>
        <p className="text-slate-400 text-sm mt-1">Search for screener weights that would have done better on past outcomes. A report only: live weights never change from here.</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          <div className="v1-card p-6">
            <h3 className="v1-title-card mb-6 flex items-center gap-2">
              <Settings2 className="w-5 h-5 text-indigo-400" />
              Optimization Parameters
            </h3>
            
            <div className="space-y-6">
              <div>
                <div className="flex justify-between mb-2">
                  <label className="text-sm font-medium text-slate-300">Evaluation Horizon (Days)</label>
                  <span className="text-indigo-400 font-data">{evalDays}</span>
                </div>
                <input 
                  type="range" 
                  min="5" 
                  max="60" 
                  value={evalDays}
                  onChange={(e) => setEvalDays(Number(e.target.value))}
                  className="w-full h-2 bg-slate-700 rounded-lg appearance-none cursor-pointer accent-indigo-500"
                />
              </div>

              <div>
                <div className="flex justify-between mb-2">
                  <label className="text-sm font-medium text-slate-300">Evolution Iterations (Generations)</label>
                  <span className="text-purple-400 font-data">{iterations}</span>
                </div>
                <input 
                  type="range" 
                  min="5" 
                  max="50" 
                  value={iterations}
                  onChange={(e) => setIterations(Number(e.target.value))}
                  className="w-full h-2 bg-slate-700 rounded-lg appearance-none cursor-pointer accent-purple-500"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-slate-300 mb-2">Target Strategies</label>
                <input 
                  type="text" 
                  value={strategies}
                  onChange={(e) => setStrategies(e.target.value)}
                  className="w-full bg-slate-800 border border-slate-700 rounded-lg px-4 py-2 text-ink focus:ring-2 focus:ring-indigo-500"
                />
              </div>
            </div>

            <div className="mt-8 pt-6 border-t border-ink/10">
              <button
                onClick={handleRunOptimizer}
                disabled={optimizeMutation.isPending}
                className="w-full flex items-center justify-center gap-2 px-6 py-3 bg-indigo-600 hover:bg-indigo-500 text-white rounded-[10px] font-bold transition-all disabled:opacity-50"
              >
                {optimizeMutation.isPending ? (
                  <motion.div animate={{ rotate: 360 }} transition={{ repeat: Infinity, duration: 1 }} className="w-5 h-5 border-2 border-ink/30 border-t-white rounded-full" />
                ) : (
                  <Play className="w-5 h-5" />
                )}
                {optimizeMutation.isPending ? 'Optimizer Running in Background...' : 'Run optimizer (report only)'}
              </button>
            </div>
          </div>
        </div>

        <div className="space-y-6">
          <div className="v1-card-neutral p-6">
            <h3 className="v1-title-card mb-4 flex items-center gap-2">
              <Zap className="w-5 h-5 text-yellow-400" />
              Live Impact
            </h3>
            <p className="text-sm text-slate-400 mb-4">
              Running the optimizer will trigger the Differential Evolution engine to test thousands of weight combinations against historical data.
            </p>
            <p className="text-sm text-slate-400">
              Nothing is applied. No forward test backs these weights, so live scoring keeps its current ones.
            </p>
            <OptimizerResult m={optimizeMutation} />
          </div>
        </div>
      </div>
    </div>
  );
}

const pct = (v: number | null) => (v == null ? '—' : `${(v * 100).toFixed(1)}%`);

type Report = { improvementPct: number | null; baselineWinRate: number | null; optimisedWinRate: number | null; baselineTest: number | null; optimisedTest: number | null; samples: number | null };

function OptimizerResult({ m }: { m: { isError: boolean; error: { message: string } | null; data?: Report } }) {
  if (m.isError) return <p className="mt-4 text-sm v1-text-bearish">The optimizer failed: {m.error?.message}</p>;
  const d = m.data;
  if (!d) return null;
  if (d.improvementPct == null) return <p className="mt-4 text-sm text-slate-400">Too few graded outcomes to search; nothing to report.</p>;
  const heldOutWorse = d.optimisedTest != null && d.baselineTest != null && d.optimisedTest < d.baselineTest;
  return (
    <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-1 text-sm">
      <dt className="text-slate-400">Win rate on the fitted 80%</dt><dd className="font-data">{pct(d.baselineWinRate)} → {pct(d.optimisedWinRate)}</dd>
      <dt className="text-slate-400">Held-out 20%</dt><dd className={heldOutWorse ? 'v1-text-bearish' : 'font-data'}>{heldOutWorse ? 'worse than current weights' : 'not worse than current weights'}</dd>
      <dt className="text-slate-400">Graded outcomes used</dt><dd className="font-data">{d.samples ?? '—'}</dd>
    </dl>
  );
}
