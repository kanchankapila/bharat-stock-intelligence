import React from 'react';
import { cn } from '../lib/utils';
import { tileColour } from './charts/market';
import { trpc } from '../lib/trpc';
import { motion } from 'motion/react';
import { Activity, LayoutGrid } from 'lucide-react';

const FnOHeatmap: React.FC<{ onSelectStock: (s: string) => void }> = ({ onSelectStock }) => {
  const { data: heatmapData, isLoading } = trpc.getTrendlyneFnoHeatmap.useQuery(undefined, {
    staleTime: 300000 // 5 mins
  });

  if (isLoading) return <div className="h-96 bg-slate-900/50 animate-pulse rounded-3xl" />;

  const stocks = heatmapData?.data || [];

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-[12px] font-bold text-slate-500 flex items-center gap-2 sentence">
          <LayoutGrid className="w-3 h-3" /> F&O price map
        </h3>
        <span className="text-[13px] text-slate-400">Colour is the futures price change today: green up, red down.</span>
      </div>

      {stocks.length > 0 ? (
        <div className="grid grid-cols-4 sm:grid-cols-6 md:grid-cols-10 lg:grid-cols-12 gap-1 overflow-x-clip">
          {stocks.map((s: any, idx: number) => (
            <motion.div
              key={idx}
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ delay: idx * 0.005 }}
              onClick={() => onSelectStock(s.code)}
              className="h-12 rounded-sm cursor-pointer relative group flex items-center justify-center px-1"
              style={{ backgroundColor: tileColour(s.current_change) }}
            >
              <span className="text-[11px] font-semibold text-white truncate">{s.code}</span>
              
              {/* Tooltip on hover */}
              <div className="absolute bottom-full left-1/2 -translate-x-1/2 mb-2 w-32 p-2 bg-slate-900 border border-slate-800 rounded-lg opacity-0 group-hover:opacity-100 transition-all pointer-events-none z-50 shadow-2xl">
                <p className="text-[12px] font-bold text-ink truncate">{s.name}</p>
                <div className="flex justify-between mt-1">
                  <span className="text-[11px] font-bold text-slate-500">Price:</span>
                  <span className={cn("text-[11px] font-bold", s.current_change >= 0 ? "text-emerald-400" : "text-rose-400")}>
                    {s.current_change >= 0 ? '+' : ''}{s.current_change.toFixed(2)}%
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-[11px] font-bold text-slate-500">OI Chg:</span>
                  <span className={cn("text-[11px] font-bold", s.oi_change >= 0 ? "text-emerald-400" : "text-rose-400")}>
                    {s.oi_change >= 0 ? '+' : ''}{s.oi_change.toFixed(2)}%
                  </span>
                </div>
              </div>
            </motion.div>
          ))}
        </div>
      ) : (
        <div className="h-48 flex flex-col items-center justify-center v1-card">
           <Activity className="w-8 h-8 text-slate-200 mb-3" />
           <p className="text-[12px] font-bold text-slate-600 font-display sentence">Sectoral heatmap currently unavailable</p>
        </div>
      )}
    </div>
  );
};

export default FnOHeatmap;
