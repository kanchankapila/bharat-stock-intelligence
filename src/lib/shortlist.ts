/** Wording shared by the pages and the Telegram message for the Shortlist (AF-20261231-03). */

export const SHORTLIST_NAME = 'Shortlist: stocks to look into';

/** Said wherever our picks are listed (owner, 2027-01-01). */
export const NO_OTHER_PICKS = 'We have no long-term picks. Every plan here is for days or weeks.';

/** Same-day calls are recorded and graded (plan_ledger.py) but never listed: they lost more than random stocks (AF-20270101-01). */
export const NOT_SAME_DAY_SQL = `upper(COALESCE(timeframe, '')) <> 'INTRADAY'`;

export function ordinal(n: number): string {
  const suffix = n % 100 >= 11 && n % 100 <= 13 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] ?? 'th';
  return `${n.toLocaleString('en-IN')}${suffix}`;
}

/** "3rd of 946": what the published label actually measures. */
export const rankLabel = (rank: number | null | undefined, of: number | null | undefined): string =>
  rank != null && of ? `${ordinal(rank)} of ${of.toLocaleString('en-IN')}` : 'Not ranked';

/** Our own label as shown to a reader. "Strong" claimed a confidence nothing has shown; stored labels are unchanged. */
export const plainRating = (label: string | null | undefined): string | null => label?.replace(/^strong\s+/i, '') ?? null;

/** shortlist.py --grade. Points are % of the whole list's money: each place is a tenth of it. */
export interface ShortlistRecord {
  since: string; as_of: string; session_no: number; result: number; own_return: number; average_stock: number; random_middle: number;
  closed: number; made_money: number; open: number; not_bought: number; status: 'TOO_EARLY' | 'REMOVE' | 'PASS' | 'NOT_PROVEN';
}

const pts = (v: number) => `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toFixed(2)}%`;

const VERDICT: Record<ShortlistRecord['status'], string> = {
  TOO_EARLY: 'Too early to judge.',
  REMOVE: 'Halfway check failed: it did worse than the middle random list.',
  PASS: 'It passed its test.',
  NOT_PROVEN: 'Its test ended without proof that it works.',
};

/** The running result in one line, never without the random lists and the verdict beside it. */
export function recordLine(r: ShortlistRecord | null | undefined): string {
  if (!r) return 'No result yet: its first session has not been graded.';
  return `${VERDICT[r.status]} After ${r.session_no} session${r.session_no === 1 ? '' : 's'} it is ${pts(r.result)} against the average stock, after costs; `
    + `the middle random list is ${pts(r.random_middle)}.`;
}
