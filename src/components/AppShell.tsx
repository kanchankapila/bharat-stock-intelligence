import React, { useState, useEffect, useRef, useMemo } from 'react';
import {
  LayoutDashboard, Trophy, BarChart2, Activity, Filter, Target, Zap,
  Crosshair,
  Search, History, PieChart, Bookmark, Users, Globe, CheckCircle2,
  Star, TrendingUp, Radio, Settings2, Briefcase, Calendar, Sparkles,
  FlaskConical, Layers, MonitorDot, ChartLine, X, MessageSquare, Gauge, FileDown,
  Sunrise, Shield, SlidersHorizontal, ChartCandlestick, Bell, Lightbulb, LayoutGrid,
} from 'lucide-react';
import { cn } from '../lib/utils';
import { useEscapeKey, SkipLink, MAIN_CONTENT_ID } from '../lib/a11y';
import { useNseStocks } from '../data/lazyStockData';
import type { MarketData } from '../services/marketService';
import type { SessionUser } from '../lib/session';
import { alertText, useWebSocket } from '../hooks/useWebSocket';
import { notifyAlert } from '../lib/browserNotify';
import { CommandPalette } from './CommandPalette';
import { AlertPreferencesToggle } from './AlertPreferencesToggle';
import { PriceFreshnessBadge } from './PriceFreshnessBadge';
import '../styles/v6-theme.css';

// ─── Nav Config ───────────────────────────────────────────────────────────────

export interface NavItem { icon: React.ElementType; label: string; id: string; }
export interface NavGroup { label: string; items: NavItem[]; }

// Nav restructuring (2026-08-04 UX audit follow-up): the old flat 18-item "Intelligence" group
// mixed the canonical cross-engine ranking (unified_recommendations, via unified_ranker.py --
// see CLAUDE.md's "Scoring Authority" section) with several independent/alternative scoring
// models and pure diagnostics tools, with no visual signal for which to trust first. Split into
// three groups by what each tab actually is, verified against each page's own backend query
// and on-page copy (several -- Best Picks, Strategy -- already self-label "independent scoring
// model, not the unified cross-engine model" in their own UI; that framing is now reflected in
// the nav itself instead of only showing up once you've already opened the page):
//   - "Top Picks": canonical, unified_recommendations-backed. Placed right after Markets.
//   - "Alternative Screens": independent scoring models -- a different lens, not a duplicate.
//   - "Signal Tools": logs/diagnostics/research, not ranked "buy this" lists at all.
// The old "Advanced" hide-behind-a-toggle mechanism (top-rated/signals/todays-picks/research)
// is dropped in favor of this grouping -- each new group is small enough (4-7 items) to show
// everything without an extra click, matching the density of the un-collapsed "Analysis" group.
//
// 2026-08-04 follow-up: "Top Picks" is capped at exactly the 2 pages worth trusting for a real
// decision. Alpha (CommandCenterDashboard) and Buy Recs/Alpha Cockpit all ran the literal same
// query (getBuyRecommendations -> unified_recommendations) under three different names -- Buy
// Recs and Alpha Cockpit now redirect to /alpha (App.tsx) rather than exist as separate pages,
// so there's no longer a real choice to make between them. Top Rated moved out -- it renders
// stock_scores only (one INPUT to the canonical blend, not the merge itself) and already carries
// its own LegacyScoreBanner -- it belongs beside Strategy/Strategy Builder in Alternative Screens,
// not implying equal standing with the canonical page.
export const NAV_GROUPS: NavGroup[] = [
  {
    label: 'Markets',
    items: [
      { icon: Gauge,           label: 'Market Command',     id: 'market-command'        },
      { icon: Search,          label: 'Stock Intelligence', id: 'stock-intelligence-hub' },
      { icon: LayoutDashboard, label: 'Today',      id: 'dashboard'   },
      { icon: BarChart2,       label: 'Indices',    id: 'indices'     },
      { icon: TrendingUp,      label: 'Index Valuation', id: 'index-valuation' },
      { icon: PieChart,        label: 'Sectors',    id: 'sectors'     },
      { icon: Activity,        label: 'Market Map', id: 'market-map'  },
      { icon: Sunrise,         label: 'Pre-Market', id: 'premarket'   },
      { icon: Radio,           label: 'Intraday',   id: 'intraday'    },
    ],
  },
  {
    label: 'Market Lab',
    items: [
      { icon: ChartLine,    label: 'Overview',          id: 'market-lab' },
      { icon: TrendingUp,   label: 'Market Movers',     id: 'market-lab-movers' },
      { icon: Activity,     label: 'Sector Rotation',   id: 'market-lab-sector-map' },
      { icon: FlaskConical, label: 'Strategy Research', id: 'market-lab-strategy-research' },
    ],
  },
  {
    label: 'Top Picks',
    items: [
      { icon: Crosshair,    label: 'Decision Matrix Pro', id: 'decision-matrix' },
      { icon: Zap,          label: 'Ranked Plans',        id: 'alpha'         },
      { icon: Sparkles,     label: 'Trade Cockpit',       id: 'trade-cockpit' },
      { icon: Radio,        label: 'ET Calls',            id: 'et-calls'      },
    ],
  },
  {
    label: 'Analysis',
    items: [
      { icon: Filter,  label: 'Screener',   id: 'screener'    },
      { icon: FlaskConical, label: 'Valuation Lab', id: 'valuation-lab' },
      { icon: Layers,  label: 'Screener Browser', id: 'screener-browser' },
      { icon: Filter,  label: 'Live Screener', id: 'live-screener' },
      { icon: History, label: 'EOD Screener',  id: 'eod-screener'  },
      { icon: Target,  label: 'F&O Intel',  id: 'fno-scanners'},
      { icon: TrendingUp, label: 'Options Intel', id: 'options' },
      { icon: TrendingUp, label: 'Options Desk', id: 'options-desk' },
      { icon: Zap,     label: 'Trendlyne',  id: 'trendlyne'   },
      { icon: ChartCandlestick, label: 'Chart Patterns', id: 'chart-patterns' },
      { icon: ChartCandlestick, label: 'Swing Lab', id: 'swing-lab' },
      { icon: Star,    label: 'Premium Screeners', id: 'premium-screeners' },
      { icon: Search,     label: 'Discover',    id: 'discover'    },
      { icon: Briefcase,  label: 'Smart Money', id: 'smart-money' },
      { icon: Briefcase,  label: 'Institutional Flow', id: 'institutional-flow' },
      { icon: Briefcase,  label: 'Block Deals', id: 'block-deals' },
      { icon: Users,      label: 'Money Flow',  id: 'money-flow'  },
      { icon: Calendar,   label: 'Earnings',    id: 'earnings'    },
      { icon: Calendar,   label: 'Earnings Desk', id: 'earnings-desk' },
      { icon: Calendar,   label: 'Earnings Preview', id: 'earnings-preview' },
      { icon: Shield,     label: 'Risk',        id: 'risk'        },
    ],
  },
  {
    label: 'Alternative Screens',
    items: [
      { icon: Crosshair, label: 'Best Picks',           id: 'best-picks'            },
      { icon: Trophy,    label: 'Top Rated',            id: 'top-rated'             },
      { icon: Star,      label: 'Strategy',             id: 'strategy'              },
      { icon: Target,    label: 'Strategy Builder',     id: 'strategy-builder'      },
      { icon: Layers,    label: 'Signal Intel',         id: 'signal-intelligence'   },
      { icon: BarChart2, label: 'Screener Intel',       id: 'screener-intelligence' },
      { icon: Zap,       label: 'Early Spotter',        id: 'early-spotter'         },
      { icon: Zap,       label: "Today's Picks",        id: 'todays-picks'          },
    ],
  },
  {
    label: 'Signal Tools',
    items: [
      { icon: Activity,     label: 'Live Orderflow',     id: 'live-orderflow'     },
      { icon: Radio,        label: 'Signal Ledger',      id: 'signal-tracking'    },
      { icon: Bell,         label: '15m Telegram Alerts', id: 'telegram-alerts'   },
      { icon: Radio,        label: 'Signals',            id: 'signals'            },
      { icon: ChartLine,    label: 'Signal Report Card', id: 'signal-report-card' },
      { icon: ChartLine,    label: 'Signal Review',      id: 'signal-review'      },
      { icon: Activity,     label: 'Sentiment',          id: 'sentiment'          },
      { icon: Radio,        label: 'News Intelligence',  id: 'news'               },
      { icon: FlaskConical, label: 'Deep Learning',      id: 'deep-learning'      },
      { icon: History,      label: 'Backtest',           id: 'backtest'           },
      { icon: Settings2,    label: 'ML Builder',         id: 'builder'            },
      { icon: FlaskConical, label: 'Research',           id: 'research'           },
      { icon: FlaskConical, label: 'Model Studio',       id: 'models'             },
    ],
  },
  {
    label: 'Portfolio',
    items: [
      { icon: PieChart,  label: 'Portfolio',  id: 'portfolio'  },
      { icon: PieChart,  label: 'Portfolio Tracker', id: 'portfolio-tracker' },
      { icon: Bookmark,  label: 'Watchlist',  id: 'watchlist'  },
      { icon: Users,     label: 'Superstars', id: 'superstars' },
      { icon: Star,      label: 'My Profile', id: 'profile'    },
    ],
  },
  {
    label: 'Agent Intelligence',
    items: [
      { icon: BarChart2,   label: 'Data Scientist', id: 'agent-data-scientist' },
      { icon: Target,      label: 'Strategist',     id: 'agent-strategist'     },
      { icon: Activity,    label: 'Auditor',        id: 'agent-auditor'        },
      { icon: Settings2,   label: 'Optimizer',      id: 'agent-optimizer'      },
    ],
  },
  {
    label: 'Tools',
    items: [
      { icon: MessageSquare, label: 'AI Chat',    id: 'chat'      },
      // 'Switch to V5' stood here pointing at id 'v5' -- a route that ceased to exist when the
      // v2-v6 shells were retired (2026-08-31, see App.tsx's consolidation comment): clicking it
      // navigated to /v5, matched V1Routes' `path="/*"` catch-all, and rendered nothing at all.
      // Replaced (2026-09-20) with the one created-but-unlinked surface, the /details deep-dive
      // page that hosts the new Derivatives / Ownership & Flows tabs -- previously reachable only
      // from the SlideOutDrawer's "Full analysis" button, i.e. never from the sidebar.
      { icon: Layers,        label: 'Stock Deep Dive', id: 'details' },
      { icon: Globe,         label: 'Economics',  id: 'economics' },
      { icon: CheckCircle2,  label: 'ToDo',       id: 'todo'      },
      { icon: SlidersHorizontal, label: 'Settings', id: 'settings' },
      { icon: MonitorDot,    label: 'System Monitor', id: 'monitor'   },
      { icon: Calendar,      label: 'Job Console',    id: 'jobs'      },
      { icon: FileDown,      label: 'Export Portfolio', id: 'export-picks' },
    ],
  },
];

// The six pages for everyday use sit in the header. NAV_GROUPS stays the complete list, behind "All pages".
export interface PrimaryNavItem extends NavItem { covers: (group: string, id: string) => boolean; }
export const PRIMARY_NAV: PrimaryNavItem[] = [
  { icon: LayoutDashboard, label: 'Today',     id: 'dashboard',              covers: (_, id) => id === 'dashboard' },
  { icon: Lightbulb,       label: 'Ideas',     id: 'alpha',                  covers: g => g === 'Top Picks' || g === 'Alternative Screens' },
  { icon: Gauge,           label: 'Markets',   id: 'market-command',         covers: g => g === 'Markets' || g === 'Market Lab' },
  { icon: ChartCandlestick, label: 'Stocks',   id: 'stock-intelligence-hub', covers: (_, id) => id === 'stock-intelligence-hub' || id === 'details' },
  { icon: PieChart,        label: 'Portfolio', id: 'portfolio-tracker',      covers: g => g === 'Portfolio' },
  { icon: History,         label: 'Record',    id: 'signal-report-card',     covers: (_, id) => ['signal-report-card', 'signal-review', 'signal-tracking'].includes(id) },
];
const PHONE_NAV_IDS = ['dashboard', 'alpha', 'market-command', 'stock-intelligence-hub'];

export function groupOf(id: string): NavGroup | undefined {
  return NAV_GROUPS.find(g => g.items.some(i => i.id === id));
}
/** The header item to highlight: the one whose own page this is, else the one whose area it belongs to. */
export function activePrimary(id: string): string | undefined {
  const group = groupOf(id)?.label ?? '';
  return (PRIMARY_NAV.find(p => p.id === id)
    ?? PRIMARY_NAV.find(p => ['dashboard', 'stock-intelligence-hub', 'signal-report-card'].includes(p.id) && p.covers(group, id))
    ?? PRIMARY_NAV.find(p => p.covers(group, id)))?.id;
}

// ─── Stock search ─────────────────────────────────────────────────────────────

const StockSearch: React.FC<{ stocks: MarketData[]; onSelectStock: (s: string) => void; className?: string; autoFocus?: boolean; onDone?: () => void }> = ({
  stocks, onSelectStock, className, autoFocus, onDone,
}) => {
  const [query, setQuery] = useState('');
  const [active, setActive] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const listId = React.useId();

  useEffect(() => {
    if (autoFocus) return;
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      if (e.key === '/' && !['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName) && !el.isContentEditable) {
        e.preventDefault();
        inputRef.current?.focus();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [autoFocus]);

  const all = useNseStocks(query.length >= 2);
  const changes = useMemo(() => new Map(stocks.map(s => [s.symbol, s.changePct ?? null])), [stocks]);
  const results = useMemo(() => {
    if (query.length < 2 || !all) return [];
    const q = query.toLowerCase();
    const hits = all.filter(s => s.symbol?.toLowerCase().includes(q) || s.name?.toLowerCase().includes(q));
    const rank = (s: { symbol: string }) => (s.symbol.toLowerCase() === q ? 0 : s.symbol.toLowerCase().startsWith(q) ? 1 : 2);
    return hits.sort((a, b) => rank(a) - rank(b)).slice(0, 7);
  }, [query, all]);

  const pick = (symbol: string) => { onSelectStock(symbol); setQuery(''); onDone?.(); };

  return (
    <div className={cn('relative', className)}>
      <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500 pointer-events-none" aria-hidden="true" />
      <input
        ref={inputRef}
        autoFocus={autoFocus}
        type="search"
        role="combobox"
        aria-label="Search any stock"
        aria-expanded={results.length > 0}
        aria-controls={listId}
        placeholder="Search any stock"
        value={query}
        onChange={e => { setQuery(e.target.value); setActive(0); }}
        onBlur={() => setTimeout(() => setQuery(''), 150)}
        onKeyDown={e => {
          if (e.key === 'ArrowDown') { e.preventDefault(); setActive(i => Math.min(i + 1, results.length - 1)); }
          else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(i => Math.max(i - 1, 0)); }
          else if (e.key === 'Enter' && results[active]) pick(results[active].symbol);
          else if (e.key === 'Escape') { setQuery(''); inputRef.current?.blur(); onDone?.(); }
        }}
        className="v1-input h-10 !pl-9"
      />
      {results.length > 0 && (
        <div id={listId} role="listbox" className="absolute top-full mt-1.5 inset-x-0 min-w-72 glass-strong rounded-lg overflow-hidden z-50">
          {results.map((s, i) => {
            const change = changes.get(s.symbol) ?? null;
            return (
              <button
                key={s.symbol} type="button" role="option" aria-selected={i === active}
                onMouseDown={e => e.preventDefault()} onMouseEnter={() => setActive(i)} onClick={() => pick(s.symbol)}
                className={cn('w-full min-h-11 px-3 py-2 flex items-center justify-between gap-3 text-left', i === active && 'bg-indigo-950')}
              >
                <span className="min-w-0">
                  <span className="block text-sm font-semibold text-ink">{s.symbol}</span>
                  <span className="block text-[13px] text-slate-400 truncate">{s.name}</span>
                </span>
                {change != null && (
                  <span className={cn('text-[13px] font-semibold shrink-0', change >= 0 ? 'text-emerald-400' : 'text-rose-400')}>
                    {change > 0 ? '+' : change < 0 ? '−' : ''}{Math.abs(change).toFixed(2)}%
                  </span>
                )}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
};

// ─── All pages ────────────────────────────────────────────────────────────────

export const AllPages: React.FC<{ activeTab: string; onNavigate: (id: string) => void; onClose: () => void }> = ({ activeTab, onNavigate, onClose }) => {
  const [filter, setFilter] = useState('');
  useEscapeKey(true, onClose);
  const q = filter.trim().toLowerCase();
  const groups = NAV_GROUPS
    .map(g => ({ ...g, items: g.items.filter(i => !q || i.label.toLowerCase().includes(q) || g.label.toLowerCase().includes(q)) }))
    .filter(g => g.items.length > 0);
  return (
    <div className="fixed inset-0 z-[60] bg-ink/40 md:p-6" onClick={onClose}>
      <div
        role="dialog" aria-modal="true" aria-label="All pages" onClick={e => e.stopPropagation()}
        className="h-full md:h-auto md:max-h-full max-w-6xl mx-auto bg-white md:rounded-xl flex flex-col overflow-hidden"
      >
        <div className="flex items-center gap-3 px-5 md:px-7 pt-5 pb-4 shrink-0">
          <h2 className="v1-title-section flex-1">All pages</h2>
          <input autoFocus aria-label="Find a page" placeholder="Find a page" value={filter} onChange={e => setFilter(e.target.value)} className="v1-input h-10 !w-40 sm:!w-64" />
          <button type="button" aria-label="Close" onClick={onClose} className="v1-btn-ghost w-10 h-10"><X className="w-5 h-5" /></button>
        </div>
        <nav aria-label="All pages" className="overflow-y-auto px-5 md:px-7 pb-7 sm:columns-2 lg:columns-4 gap-8">
          {groups.map(g => (
            <section key={g.label} className="break-inside-avoid mb-6">
              <h3 className="text-sm font-bold text-ink pb-1.5 mb-1 border-b border-slate-800">{g.label}</h3>
              {g.items.map(item => (
                <button
                  key={item.id} type="button" aria-current={activeTab === item.id ? 'page' : undefined}
                  onClick={() => { onNavigate(item.id); onClose(); }}
                  className={cn('w-full min-h-10 -mx-2 px-2 flex items-center gap-2.5 rounded-md text-left text-sm hover:bg-indigo-950',
                    activeTab === item.id ? 'bg-indigo-900 font-semibold text-ink' : 'text-slate-300')}
                >
                  <item.icon className="w-4 h-4 text-slate-500 shrink-0" aria-hidden="true" />
                  {item.label}
                </button>
              ))}
            </section>
          ))}
          {groups.length === 0 && <p className="text-sm text-slate-400">No page matches “{filter}”.</p>}
        </nav>
      </div>
    </div>
  );
};

// ─── Shell ────────────────────────────────────────────────────────────────────

export interface AppShellProps {
  user: SessionUser | null;
  onLogin: () => void;
  activeTab: string;
  setActiveTab: (tab: string) => void;
  stocks: MarketData[];
  onSelectStock: (symbol: string) => void;
  displayIndices: Array<{ name: string; value: number; change: number; isUp: boolean }>;
  onSelectIndexByName: (name: string) => void;
  /** Timestamp (ms) the live stock quotes were last fetched from the server. */
  dataUpdatedAt?: number;
  children: React.ReactNode;
}

const INDEX_NAMES: Record<string, string> = { 'NIFTY 50': 'Nifty 50', 'NIFTY BANK': 'Bank Nifty', SENSEX: 'Sensex' };

/** Scrolls only the row itself, never the page, so the current page's name is always in view. */
function showInRow(el: HTMLElement | null) {
  const row = el?.parentElement;
  if (el && row) row.scrollLeft = el.offsetLeft - row.offsetLeft - (row.clientWidth - el.clientWidth) / 2;
}

export const AppShell: React.FC<AppShellProps> = ({
  user, onLogin, activeTab, setActiveTab,
  stocks, onSelectStock, displayIndices, onSelectIndexByName, dataUpdatedAt, children,
}) => {
  const [allPagesOpen, setAllPagesOpen] = useState(false);
  const [phoneSearch, setPhoneSearch] = useState(false);
  const opener = React.useRef<HTMLElement | null>(null);
  const openAllPages = (e: React.MouseEvent<HTMLElement>) => { opener.current = e.currentTarget; setAllPagesOpen(true); };
  const closeAllPages = React.useCallback(() => { setAllPagesOpen(false); opener.current?.focus(); }, []);

  const primary = activePrimary(activeTab);
  // Today and the stock pages stand alone; elsewhere the second row holds the neighbouring pages.
  const group = primary === 'dashboard' || primary === 'stock-intelligence-hub' ? undefined : groupOf(activeTab);
  const siblings = group?.items.filter(i => i.id === primary || !PRIMARY_NAV.some(p => p.id === i.id)) ?? [];

  const [toastMessage, setToastMessage] = useState<any>(null);
  const wsUrl = import.meta.env.VITE_WS_URL || 'ws://localhost:3000/signals';
  const { lastMessage } = useWebSocket({ url: wsUrl });

  useEffect(() => {
    if (!lastMessage) return;
    // The server replays the latest ranking on every connect: announce each session's picks once.
    if (lastMessage.type === 'picks_snapshot') {
      if (localStorage.getItem('picksSnapshotSeen') === lastMessage.day) return;
      localStorage.setItem('picksSnapshotSeen', lastMessage.day ?? '');
    }
    setToastMessage(lastMessage);
    const { title, body } = alertText(lastMessage);
    notifyAlert(title, body);
  }, [lastMessage]);

  useEffect(() => {
    if (!toastMessage) return;
    const timer = setTimeout(() => setToastMessage(null), 5000);
    return () => clearTimeout(timer);
  }, [toastMessage]);

  return (
    <div className="v6-root min-h-screen flex flex-col pb-16 lg:pb-0">
      <SkipLink />
      <header className="sticky top-0 z-40 bg-white border-b border-slate-800">
        <div className="max-w-[1440px] mx-auto h-16 px-4 md:px-8 flex items-center gap-3 xl:gap-4">
          <button type="button" onClick={() => setActiveTab('dashboard')} className="text-[19px] font-bold text-ink shrink-0" style={{ letterSpacing: '-0.02em' }}>
            Bharat Stock
          </button>
          <nav aria-label="Main" className="hidden lg:flex items-center gap-0.5 flex-1 min-w-0">
            {PRIMARY_NAV.map(item => (
              <button
                key={item.id} type="button" onClick={() => setActiveTab(item.id)}
                aria-current={primary === item.id ? 'page' : undefined}
                className={cn('min-h-10 px-2.5 xl:px-3 rounded-lg text-[15px] transition-colors',
                  primary === item.id ? 'bg-indigo-900 font-bold text-ink' : 'font-medium text-slate-200 hover:bg-indigo-950')}
              >
                {item.label}
              </button>
            ))}
          </nav>
          <div className="flex-1 lg:hidden" />
          <StockSearch stocks={stocks} onSelectStock={onSelectStock} className="hidden xl:block w-56" />
          <button type="button" aria-label="Search any stock" onClick={() => setPhoneSearch(v => !v)} className="v1-btn-ghost xl:!hidden w-10 h-10"><Search className="w-5 h-5" /></button>
          <button type="button" aria-label="Watchlist" title="Watchlist" onClick={() => setActiveTab('watchlist')} className="v1-btn-ghost w-10 h-10 shrink-0"><Star className="w-5 h-5" /></button>
          <AlertPreferencesToggle />
          <button type="button" onClick={openAllPages} aria-haspopup="dialog" className="hidden lg:flex min-h-10 px-2 items-center text-[15px] font-medium text-slate-400 hover:text-ink whitespace-nowrap">All pages</button>
          {user ? (
            <button type="button" onClick={() => setActiveTab('profile')} title={user.name ?? user.email} aria-label="My profile" className="shrink-0 w-8 h-8 rounded-full bg-indigo-900 font-bold text-ink">
              {(user.name ?? user.email).charAt(0).toUpperCase()}
            </button>
          ) : (
            <button type="button" onClick={onLogin} className="v1-btn-secondary shrink-0 whitespace-nowrap">Sign in</button>
          )}
        </div>
        {phoneSearch && (
          <div className="xl:hidden px-4 md:px-8 pb-3">
            <StockSearch stocks={stocks} onSelectStock={onSelectStock} autoFocus onDone={() => setPhoneSearch(false)} />
          </div>
        )}
      </header>

      {group && (
        <div className="border-b border-slate-800 bg-slate-900">
          <div className="max-w-[1440px] mx-auto px-4 md:px-8 flex items-center gap-6">
            <nav aria-label={`${group.label} pages`} className="flex-1 min-w-0 flex gap-5 overflow-x-auto hide-scrollbar">
              {siblings.map(item => (
                <button
                  key={item.id} type="button" onClick={() => setActiveTab(item.id)}
                  aria-current={activeTab === item.id ? 'page' : undefined}
                  ref={activeTab === item.id ? showInRow : undefined}
                  className={cn('min-h-11 text-sm whitespace-nowrap border-b-2',
                    activeTab === item.id ? 'border-indigo-500 font-semibold text-ink' : 'border-transparent text-slate-400 hover:text-ink')}
                >
                  {item.label}
                </button>
              ))}
            </nav>
            <div className={cn('hidden items-center gap-5 shrink-0', siblings.length <= 9 && 'xl:flex')}>
              {displayIndices.map(idx => (
                <button key={idx.name} type="button" onClick={() => onSelectIndexByName(idx.name)} className="text-[13px] text-slate-400 hover:text-ink">
                  {INDEX_NAMES[idx.name] ?? idx.name}{' '}
                  <span className="font-semibold text-ink">{idx.value.toLocaleString('en-IN')}</span>{' '}
                  <span className={cn('font-semibold', idx.isUp ? 'text-emerald-400' : 'text-rose-400')}>{idx.isUp ? '+' : '−'}{Math.abs(idx.change).toFixed(2)}%</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      <main id={MAIN_CONTENT_ID} tabIndex={-1} className="flex-1 min-w-0 focus:outline-none">
        {children}
      </main>

      <footer className="max-w-[1440px] w-full mx-auto px-4 md:px-8 pb-6 flex flex-wrap gap-x-6 gap-y-1 text-[13px] text-slate-500">
        <PriceFreshnessBadge updatedAt={dataUpdatedAt} label="Prices fetched" thresholdMs={10 * 60_000} className="!text-[13px]" />
        <span>Rankings are unproven research, not advice or a forecast.</span>
      </footer>

      <nav aria-label="Main" className="lg:hidden fixed bottom-0 inset-x-0 z-40 bg-white border-t border-slate-800 grid grid-cols-5" style={{ paddingBottom: 'env(safe-area-inset-bottom)' }}>
        {PRIMARY_NAV.filter(i => PHONE_NAV_IDS.includes(i.id)).map(item => (
          <button
            key={item.id} type="button" onClick={() => setActiveTab(item.id)} aria-current={primary === item.id ? 'page' : undefined}
            className={cn('min-h-14 flex flex-col items-center justify-center gap-0.5 text-[13px]', primary === item.id ? 'font-bold text-indigo-400' : 'font-medium text-slate-400')}
          >
            <item.icon className="w-5 h-5" aria-hidden="true" />{item.label}
          </button>
        ))}
        <button type="button" onClick={openAllPages} aria-haspopup="dialog" className="min-h-14 flex flex-col items-center justify-center gap-0.5 text-[13px] font-medium text-slate-400">
          <LayoutGrid className="w-5 h-5" aria-hidden="true" />More
        </button>
      </nav>

      {allPagesOpen && <AllPages activeTab={activeTab} onNavigate={setActiveTab} onClose={closeAllPages} />}

      {toastMessage && (
        <div role="status" className="fixed bottom-20 lg:bottom-6 right-4 md:right-6 z-50 w-80 glass-strong rounded-lg p-4 flex items-start gap-3">
          <Radio className="w-5 h-5 text-indigo-400 shrink-0 mt-0.5" aria-hidden="true" />
          <div className="flex-1 min-w-0">
            <h2 className="text-sm font-bold text-ink">{alertText(toastMessage).title}</h2>
            <p className="text-[13px] text-slate-400 mt-0.5">{alertText(toastMessage).body}</p>
          </div>
          <button type="button" aria-label="Dismiss" onClick={() => setToastMessage(null)} className="v1-btn-ghost -mt-1 -mr-1"><X className="w-4 h-4" /></button>
        </div>
      )}

      <CommandPalette navGroups={NAV_GROUPS} onNavigate={setActiveTab} onSelectStock={onSelectStock} stocks={stocks} />
    </div>
  );
};
