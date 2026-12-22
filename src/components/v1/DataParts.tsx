import React from 'react';
import { cn } from '../../lib/utils';
import { DASH, formatNumber, formatPct } from '../../lib/format';
import type { Freshness } from './freshness';

// Data display parts in DashboardPage's visual language (glass card, Archivo micro-labels,
// IBM Plex Mono figures). What they add is accuracy: missing is a dash, every figure can carry
// its source and capture time, small samples are flagged.

type Kind = 'pct' | 'price' | 'num';

const LABEL = 'font-display text-[9px] font-bold uppercase tracking-[3px] text-slate-500';

/** One number. Missing is a dash titled "No data", never 0; only percentages carry direction. */
export function Value({ value, kind = 'pct', digits = 2, stale, arrow, className }: {
  value: number | null | undefined; kind?: Kind; digits?: number; stale?: boolean; arrow?: boolean; className?: string;
}) {
  const missing = value == null || !Number.isFinite(value);
  if (missing) return <span className={cn('font-data tabular-nums text-slate-500', className)} data-state="missing" title="No data">{DASH}</span>;
  const dir = stale ? 'stale' : kind !== 'pct' ? null : value > 0 ? 'up' : value < 0 ? 'down' : 'flat';
  let text = kind === 'pct' ? formatPct(value, digits, value !== 0) : formatNumber(value, digits);
  if (arrow && (dir === 'up' || dir === 'down')) text = `${dir === 'up' ? '▲' : '▼'} ${text}`;
  return (
    <span
      className={cn('font-data tabular-nums whitespace-nowrap',
        dir === 'up' && 'v1-text-bullish', dir === 'down' && 'v1-text-bearish', dir === 'flat' && 'text-slate-400',
        dir === 'stale' && 'text-slate-500 underline decoration-dotted underline-offset-2', className)}
      data-state={dir ?? undefined}
      title={stale ? 'Stale value' : undefined}
    >{text}</span>
  );
}

const IST_HM = new Intl.DateTimeFormat('en-IN', { timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit', hour12: false });
const IST_DATE = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata' });

function ago(ms: number) {
  const m = Math.round(ms / 60_000);
  if (m < 1) return 'now';
  if (m < 60) return `${m}m`;
  const h = Math.round(m / 60);
  return h < 48 ? `${h}h` : `${Math.round(h / 24)}d`;
}

/** "source · time IST · age". A date-only value shows the date; a missing time says so. */
export function ProvenanceTag({ source, capturedAt, now, dateOnly: forceDate, className }: {
  source: React.ReactNode; capturedAt: string | number | Date | null | undefined; now?: Date; dateOnly?: boolean; className?: string;
}) {
  // A bare YYYY-MM-DD parses as UTC midnight; printing it as "05:30 IST · 6h ago" would invent a capture time.
  const dateOnly = forceDate || (typeof capturedAt === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(capturedAt));
  const t = capturedAt == null || capturedAt === '' ? null : new Date(capturedAt);
  const ok = t != null && Number.isFinite(t.getTime());
  return (
    <span className={cn('font-data text-[10px] leading-snug text-slate-500', className)} title={ok ? t!.toISOString() : undefined}>
      {source}
      {!ok ? ' · time not reported'
        : dateOnly ? ` · ${String(capturedAt).slice(0, 10)}`
        : ` · ${IST_DATE.format(t!) === IST_DATE.format(now ?? new Date()) ? '' : `${IST_DATE.format(t!)} `}${IST_HM.format(t!)} IST`}
      {ok && now && !dateOnly ? ` · ${ago(now.getTime() - t!.getTime())} ago` : null}
    </span>
  );
}

const CHIP: Record<Freshness, string> = { fresh: 'Fresh', stale: 'Stale', error: 'Error', unknown: 'Unknown' };
export function FreshnessChip({ state, children, title }: { state: Freshness; children?: React.ReactNode; title?: string }) {
  return (
    <span role="status" title={title} data-state={state}
      className={cn('bsi-healthchip', state === 'fresh' && 'bsi-healthchip-fresh', state === 'stale' && 'bsi-healthchip-stale',
        state === 'error' && 'bsi-healthchip-error', state === 'unknown' && 'border border-slate-600/50 text-slate-400')}>
      {children ?? CHIP[state]}
    </span>
  );
}

/** Dashboard's SectionLabel: a ruled micro-heading. */
export function SectionLabel({ children, right }: { children: React.ReactNode; right?: React.ReactNode }) {
  return (
    <div className={cn(LABEL, 'tracking-[4px] mb-2.5 flex items-center gap-1.5')}>
      <span className="inline-block w-4 h-px bg-slate-500" />
      <span className="shrink-0">{children}</span>
      <span className="inline-block flex-1 h-px bg-white/5" />
      {right}
    </div>
  );
}

export function Panel({ title, status, actions, footer, flush, tone = 'accent', className, children, ...rest }: {
  title: React.ReactNode; status?: React.ReactNode; actions?: React.ReactNode; footer?: React.ReactNode; flush?: boolean;
  tone?: 'accent' | 'up' | 'down' | 'neutral' | 'plain'; className?: string; children?: React.ReactNode;
} & Omit<React.HTMLAttributes<HTMLElement>, 'title'>) {
  const card = { accent: 'v1-card', up: 'v1-card-up', down: 'v1-card-down', neutral: 'v1-card-neutral', plain: 'v1-card-accent' }[tone];
  return (
    <section className={cn(card, 'min-w-0 overflow-hidden', className)} {...rest}>
      <header className="flex flex-wrap items-center gap-2 px-4 pt-3 pb-2">
        <h2 className="v1-title-card m-0 flex-1 min-w-0 truncate">{title}</h2>
        {actions}{status}
      </header>
      <div className={flush ? undefined : 'px-4 pb-4'}>{children}</div>
      {footer ? <footer className="flex flex-wrap gap-x-3 gap-y-1 px-4 py-2 border-t border-white/5">{footer}</footer> : null}
    </section>
  );
}

/** Dashboard's KpiChip plus a sample: under 20 independent dates is LOW-DATA (CLAUDE.md quant standard). */
export function StatTile({ label, value, kind, digits, stale, figure, sample, sampleUnit = 'dates', provenance, title, tone }: {
  label: React.ReactNode; value?: number | null; kind?: Kind; digits?: number; stale?: boolean; figure?: React.ReactNode;
  sample?: number | null; sampleUnit?: string; provenance?: React.ReactNode; title?: string; tone?: 'up' | 'down' | 'neutral';
}) {
  return (
    <div title={title}
      className={cn('glass border border-slate-800/50 border-t-2 rounded-[10px] px-4 py-3 flex flex-col gap-1 min-w-0',
        tone === 'up' ? 'border-t-emerald-500/70' : tone === 'down' ? 'border-t-rose-500/70' : tone === 'neutral' ? 'border-t-orange-500/80' : 'border-t-indigo-500/70')}>
      <span className={LABEL}>{label}</span>
      <div className="text-lg font-bold text-slate-50 tracking-tight break-words">
        {figure ?? <Value value={value} kind={kind} digits={digits} stale={stale} />}
      </div>
      <span className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
        {sample != null && <span className="font-data text-[10px] text-slate-500">n = {sample} {sampleUnit}</span>}
        {sample != null && sample < 20 && <span className="font-data text-[10px] font-semibold tracking-wider text-amber-400">LOW-DATA</span>}
        {provenance}
      </span>
    </div>
  );
}

const TIER_BADGE: Record<string, string> = {
  S_ELITE: 'v1-badge v1-badge-s', A_HIGH: 'v1-badge v1-badge-a', B_MEDIUM: 'v1-badge v1-badge-b', C_LOW: 'v1-badge v1-badge-c',
  D_MARGINAL: 'v1-badge border border-zinc-700/40 bg-zinc-800/60 text-zinc-500',
};
const TIER_TEXT: Record<string, string> = { S_ELITE: 'S · Elite', A_HIGH: 'A · High', B_MEDIUM: 'B · Medium', C_LOW: 'C · Low', D_MARGINAL: 'D · Marginal' };
export function TierMeter({ tier }: { tier: string | null | undefined }) {
  return (
    <span className={cn('text-[10px] font-bold whitespace-nowrap', tier ? TIER_BADGE[tier] ?? 'v1-badge' : 'text-slate-500')}
      title="Rank bucket, not a probability. Direction-agnostic: read the rating.">
      {tier ? TIER_TEXT[tier] ?? tier : DASH}
    </span>
  );
}

/** A 0-100 rank bar. Missing engine = empty track and a dash, never a zero-width bar. */
export function Meter({ label, value, color = 'bg-indigo-500' }: { label: string; value: number | null | undefined; color?: string }) {
  const ok = value != null && Number.isFinite(value);
  return (
    <div className="grid grid-cols-[84px_1fr_32px] items-center gap-2 text-[10px]">
      <span className="text-slate-500 truncate">{label}</span>
      <span className="h-1 rounded-full bg-slate-800 overflow-hidden">
        {ok && <span className={cn('block h-full rounded-full', color)} style={{ width: `${Math.max(0, Math.min(100, value!))}%` }} />}
      </span>
      <Value value={value} kind="num" digits={0} className="text-right text-slate-300" />
    </div>
  );
}

export function Seg<T extends string>({ value, options, onChange, label }: {
  value: T; options: { val: T; label: string }[]; onChange: (v: T) => void; label: string;
}) {
  return (
    <span className="flex items-center gap-1 bg-slate-800 rounded-lg p-0.5" role="group" aria-label={label}>
      {options.map(o => (
        <button key={o.val} type="button" aria-pressed={o.val === value} onClick={() => onChange(o.val)}
          className={cn('px-2.5 py-1 rounded text-[11px] font-medium transition-colors',
            o.val === value ? 'bg-slate-600 text-white' : 'text-slate-400 hover:text-slate-200')}>
          {o.label}
        </button>
      ))}
    </span>
  );
}
