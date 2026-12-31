import React from 'react';
import { trpc } from '../lib/trpc';
import { V1PageFrame } from './v1/V1PageFrame';

function formatIstDateTime(raw: string | null | undefined): string {
  if (!raw) return '—';
  const d = new Date(raw.includes('T') || raw.includes('+') || raw.endsWith('Z') ? raw : `${raw}T00:00:00+05:30`);
  if (Number.isNaN(d.getTime())) return raw;
  return new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(d);
}

/** The messages as sent. How the plans did is on the Track Record, beside random stocks (AF-20261231-08). */
export const TelegramAlertsPage: React.FC = () => {
  const { data, isLoading, isError } = trpc.getSentTelegramAlerts.useQuery(undefined, { refetchInterval: 60_000 });
  const sent = data ?? [];
  return (
    <V1PageFrame title="Telegram Alerts Sent" description="The latest stop and target alerts, as they were sent. How the plans did is on the Track Record.">
      {isLoading ? <p className="text-sm text-slate-500">Loading…</p>
        : isError ? <p className="text-sm text-rose-400">Could not read the message log.</p>
        : sent.length === 0 ? <p className="text-sm text-slate-500">No stop or target alerts sent recently.</p>
        : (
          <ul className="space-y-2.5">
            {sent.map(d => (
              <li key={d.id} className="v1-card p-3">
                <div className="mb-1.5 flex items-center justify-between text-[12px]">
                  <span className="font-semibold text-slate-400">{formatIstDateTime(d.sent_at)} IST</span>
                  <span className={d.ok ? 'text-emerald-400' : 'text-rose-400'}>{d.ok ? 'Delivered' : 'Failed'}</span>
                </div>
                <pre className="whitespace-pre-wrap font-sans text-sm text-slate-300">{d.text}</pre>
              </li>
            ))}
          </ul>
        )}
    </V1PageFrame>
  );
};

export default TelegramAlertsPage;
