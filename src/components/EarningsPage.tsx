import React, { useState } from 'react';
import { trpc } from '../lib/trpc';
import { TrendingUp, Calendar, Zap, BarChart2, RefreshCw, Search } from 'lucide-react';
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell, ReferenceLine
} from 'recharts';
import { motion } from 'motion/react';
import { cn } from '../lib/utils';

interface EarningsPageProps {
  onSelectStock?: (symbol: string) => void;
}

type EarningsTab = 'today' | 'calendar' | 'beatmiss' | 'shockers';

const STATUS_LABEL: Record<string, string> = { beat: 'Up', miss: 'Down', neutral: 'Flat' };

const fmtGrowth = (v: number | null) =>
  v == null ? '—' : `${v >= 0 ? '+' : ''}${v.toLocaleString('en-IN', { maximumFractionDigits: 1 })}%`;

const EARNINGS_TABS: { key: EarningsTab; label: string; icon: React.ElementType }[] = [
  { key: 'today',    label: "Today's Results", icon: Zap       },
  { key: 'calendar', label: 'Calendar',         icon: Calendar  },
  { key: 'beatmiss', label: 'Beat / Miss',      icon: BarChart2 },
  { key: 'shockers', label: 'Price Shockers',   icon: TrendingUp},
];

export const EarningsPage: React.FC<EarningsPageProps> = ({ onSelectStock }) => {
  const [activeTab, setActiveTab] = useState<EarningsTab>('today');
  const [selectedDate, setSelectedDate] = useState<string>(new Date().toISOString().split('T')[0]);
  const [searchSymbol, setSearchSymbol] = useState<string>('');

  const { data, isLoading, refetch } = trpc.getEarnings.useQuery(
    { date: selectedDate },
    { staleTime: 5 * 60 * 1000, refetchOnWindowFocus: false }
  );

  if (isLoading) return (
    <div className="flex items-center justify-center h-64">
      <div className="animate-spin w-10 h-10 border-2 border-emerald-500 border-t-transparent rounded-full" />
    </div>
  );

  const d = data as any;
  const dashboard = d?.dashboard?.data;
  const calendarList: any[] = (d?.calendar?.data?.resultCalendar || []).filter((item: any) => searchSymbol ? (item.symbol || '').toUpperCase().includes(searchSymbol.toUpperCase()) : true);
  const earningsList: any[] = (d?.earningsData?.data?.earningsData || d?.earningsData?.data?.list || []).filter((item: any) => searchSymbol ? (item.symbol || '').toUpperCase().includes(searchSymbol.toUpperCase()) : true);
  const rapidBPList: any[] = (d?.rapidBP?.data?.list || []).filter((item: any) => searchSymbol ? (item.symbol || '').toUpperCase().includes(searchSymbol.toUpperCase()) : true);
  const priceShockerList: any[] = (d?.priceShockers?.data?.list || []).filter((item: any) => searchSymbol ? (item.symbol || '').toUpperCase().includes(searchSymbol.toUpperCase()) : true);
  const actualEstimateList: any[] = (d?.actualEstimate?.data?.list || []).filter((item: any) => searchSymbol ? (item.symbol || '').toUpperCase().includes(searchSymbol.toUpperCase()) : true);

  const beatMissData = rapidBPList.filter((item: any) => item.estimate != null).slice(0, 12).map((item: any) => ({
    name: item.companyShortName || item.symbol || (item.companyName || '').slice(0, 8),
    actual: parseFloat(item.actual || item.actualGrowth || 0),
    estimate: parseFloat(item.estimate || item.estimateGrowth || 0),
  }));

  const shockerData = priceShockerList.filter((item: any) => item.gainSinceResult != null).slice(0, 10).map((item: any) => ({
    name: item.companyShortName || item.symbol || (item.companyName || '').slice(0, 8),
    chg: item.gainSinceResult as number,
  })).sort((a, b) => Math.abs(b.chg) - Math.abs(a.chg));

  return (
    <div className="v1-page space-y-6">
      <div className="v1-header">
        <div className="v1-header-left">
          <h1 className="v1-title-page">Earnings Tracker</h1>
          <p className="text-sm text-slate-400">Quarterly results, growth and price shockers</p>
        </div>
        <div className="v1-header-actions">
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder="Filter Symbol..."
              value={searchSymbol}
              onChange={e => setSearchSymbol(e.target.value)}
              className="v1-input w-32 pl-9 text-xs"
            />
          </div>
          <input
            type="date"
            value={selectedDate}
            onChange={e => setSelectedDate(e.target.value)}
            className="v1-input text-xs"
          />
          <button
            onClick={() => refetch()}
            className="v1-btn-secondary text-xs"
          >
            <RefreshCw className="w-3 h-3" /> Refresh
          </button>
        </div>
      </div>

      {dashboard && (
        <div className="v1-grid-4">
          {[
            { label: 'Reporting Today',  value: dashboard.totalResults || dashboard.todayCount || '—', cardClass: 'v1-stat-pill' },
            { label: 'Up on the year',   value: dashboard.beat || '—',                                  cardClass: 'v1-stat-pill v1-stat-pill-up' },
            { label: 'Down on the year', value: dashboard.miss || dashboard.missed || '—',              cardClass: 'v1-stat-pill v1-stat-pill-down' },
          ].map((card, i) => (
            <div key={i} className={card.cardClass}>
              <div className="v1-data-value">{card.value}</div>
              <div className="v1-data-label">{card.label}</div>
            </div>
          ))}
        </div>
      )}

      <div className="flex gap-1 bg-slate-800/40 rounded-xl p-1 overflow-x-auto">
        {EARNINGS_TABS.map(tab => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            className={cn(
              'flex items-center gap-1.5 py-2 px-4 rounded-lg text-xs font-semibold transition-all whitespace-nowrap',
              activeTab === tab.key
                ? 'bg-indigo-600 text-white'
                : 'text-slate-400 hover:text-slate-300'
            )}
          >
            <tab.icon className="w-3.5 h-3.5" />
            {tab.label}
          </button>
        ))}
      </div>

      {activeTab === 'today' && (
        <div className="v1-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-slate-900/60">
                <tr>
                  {['Company', 'Revenue', 'Net Profit', 'YoY Revenue', 'YoY Profit', 'Profit trend'].map(h => (
                    <th key={h} className="text-left py-2.5 px-3 text-xs font-semibold text-slate-400 whitespace-nowrap">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {earningsList.slice(0, 25).map((item: any, i: number) => {
                  const revGrowth: number | null = item.revGrowth ?? null;
                  const profitGrowth: number | null = item.netProfitGrowth ?? null;
                  return (
                    <motion.tr
                      key={i}
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      transition={{ delay: i * 0.02 }}
                      className="border-b border-slate-800/20 hover:bg-slate-700/20 cursor-pointer"
                      onClick={() => item.symbol && onSelectStock?.(item.symbol)}
                    >
                      <td className="py-2.5 px-3">
                        <div className="text-xs font-bold text-slate-100">{item.companyName || item.name}</div>
                        <div className="text-xs text-slate-400">{item.symbol}</div>
                      </td>
                      <td className="py-2.5 px-3 text-xs text-slate-300">₹{item.revenue || item.sales || '—'}Cr</td>
                      <td className="py-2.5 px-3 text-xs text-slate-300">₹{item.netProfit || item.profit || '—'}Cr</td>
                      <td className="py-2.5 px-3">
                        <span className={cn('text-xs font-bold', revGrowth == null ? 'text-slate-400' : revGrowth >= 0 ? 'text-emerald-400' : 'text-rose-400')}>
                          {fmtGrowth(revGrowth)}
                        </span>
                      </td>
                      <td className="py-2.5 px-3">
                        <span className={cn('text-xs font-bold', profitGrowth == null ? 'text-slate-400' : profitGrowth >= 0 ? 'text-emerald-400' : 'text-rose-400')}>
                          {fmtGrowth(profitGrowth)}
                        </span>
                      </td>
                      <td className="py-2.5 px-3">
                        <span className={cn('text-xs px-1.5 py-0.5 rounded font-semibold',
                          item.resultStatus === 'beat' ? 'bg-emerald-500/20 text-emerald-400' :
                          item.resultStatus === 'miss' ? 'bg-rose-500/20 text-rose-400' :
                          'bg-slate-800 text-slate-300'
                        )}>
                          {STATUS_LABEL[item.resultStatus] ?? '—'}
                        </span>
                      </td>
                    </motion.tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {activeTab === 'calendar' && calendarList.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {calendarList.map((item: any, i: number) => (
            <div
              key={i}
              className="v1-card p-3 cursor-pointer hover:border-emerald-500/40 transition-colors"
              onClick={() => item.symbol && onSelectStock?.(item.symbol)}
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-xs font-bold text-slate-100">{item.companyName || item.name}</div>
                  <div className="text-xs text-slate-400">{item.symbol}</div>
                </div>
                <div className="text-xs text-cyan-400 font-data shrink-0">{item.resultDate || item.date}</div>
              </div>
              {item.boardMeetingPurpose && (
                <div className="text-xs text-slate-400 mt-1.5 leading-snug">{item.boardMeetingPurpose}</div>
              )}
            </div>
          ))}
        </div>
      )}

      {activeTab === 'beatmiss' && beatMissData.length === 0 && (
        <div className="v1-card p-6 text-center text-sm text-slate-400">No result has both an actual and an estimate to compare right now.</div>
      )}

      {activeTab === 'beatmiss' && beatMissData.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="v1-card p-4">
            <div className="text-sm font-semibold text-slate-300 mb-3">Actual vs Estimate Growth (%)</div>
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={beatMissData} margin={{ left: -10, right: 8 }}>
                <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#4a5a65' }} angle={-30} textAnchor="end" height={50} />
                <YAxis tick={{ fontSize: 12, fill: '#4a5a65' }} />
                <Tooltip
                  contentStyle={{ background: '#dde5e9', border: '1px solid #c5d0d6', borderRadius: 8 }}
                  formatter={(v: any) => [`${v.toFixed(1)}%`, '']}
                />
                <ReferenceLine y={0} stroke="#5f6e78" />
                <Bar dataKey="estimate" name="Estimate" fill="#5a6973" radius={[2, 2, 0, 0]} />
                <Bar dataKey="actual" name="Actual" radius={[2, 2, 0, 0]}>
                  {beatMissData.map((entry, idx) => (
                    <Cell key={idx} fill={entry.actual >= entry.estimate ? '#15794c' : '#bd3529'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="v1-card overflow-hidden">
            <div className="px-3 py-2 bg-slate-900/60 border-b border-slate-800/30">
              <span className="text-xs font-bold text-slate-300">Actual vs Estimate Detail</span>
            </div>
            <div className="overflow-y-auto max-h-80">
              {actualEstimateList.slice(0, 15).map((item: any, i: number) => {
                const actualNum = parseFloat(item.actual);
                const estimateNum = parseFloat(item.estimate);
                const hasBoth = Number.isFinite(actualNum) && Number.isFinite(estimateNum);
                const beat = hasBoth ? actualNum >= estimateNum : null;
                return (
                  <div key={i} className="flex items-center justify-between px-3 py-2 border-b border-slate-800/20 hover:bg-slate-700/20 cursor-pointer"
                       onClick={() => item.symbol && onSelectStock?.(item.symbol)}>
                    <div>
                      <div className="text-xs font-bold text-slate-100">{item.companyName || item.symbol}</div>
                      <div className="text-xs text-slate-400">{item.metric || 'Net Profit'}</div>
                    </div>
                    <div className="text-right">
                      <div className={cn('text-xs font-bold', beat == null ? 'text-slate-500' : beat ? 'text-emerald-400' : 'text-rose-400')}>
                        {beat == null ? '—' : beat ? '✓ Beat' : '✗ Miss'}
                      </div>
                      <div className="text-xs text-slate-400">{item.actual} vs {item.estimate}</div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}

      {activeTab === 'shockers' && priceShockerList.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {shockerData.length > 0 && <div className="v1-card p-4">
            <div className="text-sm font-semibold text-slate-300 mb-3">Price Change Since Results (%)</div>
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={shockerData} layout="vertical" margin={{ left: 60, right: 20 }}>
                <XAxis type="number" tick={{ fontSize: 12, fill: '#4a5a65' }} />
                <YAxis type="category" dataKey="name" tick={{ fontSize: 12, fill: '#4a5a65' }} width={60} />
                <Tooltip
                  contentStyle={{ background: '#dde5e9', border: '1px solid #c5d0d6' }}
                  formatter={(v: any) => [`${v.toFixed(2)}%`, 'Since results']}
                />
                <ReferenceLine x={0} stroke="#5f6e78" />
                <Bar dataKey="chg" radius={[0, 3, 3, 0]}>
                  {shockerData.map((entry, idx) => (
                    <Cell key={idx} fill={entry.chg >= 0 ? '#15794c' : '#bd3529'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>}
          <div className="v1-card overflow-hidden">
            <div className="px-3 py-2 bg-slate-900/60 border-b border-slate-800/30">
              <span className="text-xs font-bold text-slate-300">Price Shockers List</span>
            </div>
            <div className="overflow-y-auto max-h-80">
              {priceShockerList.slice(0, 15).map((item: any, i: number) => {
                const chg = parseFloat(item.pChange || item.change || 0);
                return (
                  <div key={i} className="flex items-center justify-between px-3 py-2.5 border-b border-slate-800/20 hover:bg-slate-700/20 cursor-pointer"
                       onClick={() => item.symbol && onSelectStock?.(item.symbol)}>
                    <div>
                      <div className="text-xs font-bold text-slate-100">{item.companyName || item.symbol}</div>
                      <div className="text-xs text-slate-400">₹{item.price || item.lastPrice}</div>
                    </div>
                    <div className={cn('text-sm font-bold', chg >= 0 ? 'text-emerald-400' : 'text-rose-400')}>
                      {chg >= 0 ? '+' : ''}{chg.toFixed(2)}%
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default EarningsPage;
