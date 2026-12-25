// Plain-language readings of data already on the page. Every sentence describes what happened; none is a forecast,
// and a missing input drops its sentence rather than reading as zero.

export interface Finding { title: string; text: string }

const ok = (v: number | null | undefined): v is number => v != null && Number.isFinite(v);
const pct = (v: number, d = 1) => `${Math.abs(v).toFixed(d)}%`;
const signed = (v: number, d = 1) => `${v < 0 ? '−' : '+'}${pct(v, d)}`;
const int = (v: number) => Math.round(Math.abs(v)).toLocaleString('en-IN');

// ─── Market ───────────────────────────────────────────────────────────────────

export interface Moves { up: number; down: number; flat: number; median: number }

export function summariseMoves(changes: Array<number | null | undefined>): Moves | null {
  const v = changes.filter(ok).sort((a, b) => a - b);
  if (v.length === 0) return null;
  const m = v.length >> 1;
  return {
    up: v.filter(x => x > 0).length, down: v.filter(x => x < 0).length, flat: v.filter(x => x === 0).length,
    median: v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2,
  };
}

const LITTLE_CHANGED = 0.15;

export function marketHeadline(niftyPct: number | null | undefined, moves: Moves | null): string {
  if (!ok(niftyPct)) return 'Today in the market';
  const more = moves && moves.up !== moves.down ? (moves.up > moves.down ? 'up' : 'down') : null;
  const [did, other] = [more === 'up' ? 'rose' : 'fell', more === 'up' ? 'fell' : 'rose'];
  if (Math.abs(niftyPct) < LITTLE_CHANGED) {
    return `Nifty was little changed${more ? `, while more stocks ${did} than ${other}` : ''}`;
  }
  const verb = niftyPct > 0 ? 'rose' : 'fell';
  const head = `Nifty ${verb} ${pct(niftyPct)}`;
  if (!more) return head;
  return did === verb ? `${head}, and most stocks ${verb} with it` : `${head}, but more stocks ${did} than ${other}`;
}

export interface MarketInputs {
  moves?: Moves | null;
  sectors?: Array<{ name: string; change: number }>;
  /** Newest first. */
  flows?: Array<{ date: string; fii_net: number | null }>;
  niftyPct?: number | null;
  vixPct?: number | null;
  trend?: { distPct: number; fromHighPct: number | null } | null;
}

function breadthFinding({ moves, sectors = [] }: MarketInputs): Finding | null {
  if (!moves || moves.up + moves.down === 0) return null;
  const share = Math.max(moves.up, moves.down) / (moves.up + moves.down);
  const word = moves.down > moves.up ? 'fall' : 'rise';
  const typical = Math.abs(moves.median) < 0.005 ? 'was unchanged' : `${moves.median < 0 ? 'lost' : 'gained'} ${pct(moves.median, 2)}`;
  const title = share < 0.55 ? 'Winners and losers were nearly even'
    : Math.abs(moves.median) < 1 ? `The ${word} was broad, not deep` : `The ${word} was broad and deep`;
  const ranked = [...sectors].sort((a, b) => a.change - b.change);
  const extreme = ranked.length < 3 ? '' : word === 'fall'
    ? ` ${ranked[0].name} (${signed(ranked[0].change)}) and ${ranked[1].name} (${signed(ranked[1].change)}) were weakest.`
    : ` ${ranked.at(-1)!.name} (${signed(ranked.at(-1)!.change)}) and ${ranked.at(-2)!.name} (${signed(ranked.at(-2)!.change)}) were strongest.`;
  return { title, text: `${int(moves.down)} stocks fell and ${int(moves.up)} rose. The typical stock ${typical}.${extreme}` };
}

const WINDOW = 10;

function flowFinding({ flows = [] }: MarketInputs): Finding | null {
  const v = flows.slice(0, WINDOW * 2).map(f => f.fii_net);
  if (v.length < WINDOW * 2 || !v.every(ok)) return null;
  const sum = (a: number[]) => a.reduce((s, x) => s + x, 0);
  const now = sum((v as number[]).slice(0, WINDOW)), before = sum((v as number[]).slice(WINDOW));
  const title = now >= 0
    ? before < 0 ? 'Foreign funds have turned to buying' : now < before / 2 ? 'Foreign buying has slowed' : now > before * 1.5 ? 'Foreign buying has picked up' : 'Foreign funds keep buying'
    : before >= 0 ? 'Foreign funds have turned to selling' : 'Foreign funds keep selling';
  const did = (x: number) => `${x < 0 ? 'sold' : 'bought'} a net ₹${int(x)} crore`;
  return { title, text: `They ${did(now)} in the last ten sessions, after they ${did(before)} in the ten before.` };
}

function vixFinding({ niftyPct, vixPct }: MarketInputs): Finding | null {
  if (!ok(niftyPct) || !ok(vixPct)) return null;
  const day = niftyPct < -LITTLE_CHANGED ? 'a falling day' : niftyPct > LITTLE_CHANGED ? 'a rising day' : 'a flat day';
  const text = `India VIX, the price of insuring against big moves, ${vixPct < 0 ? 'fell' : 'rose'} ${pct(vixPct)} on ${day}.`;
  if (niftyPct < -LITTLE_CHANGED) return { title: vixPct < 0 ? 'Nobody rushed for protection' : vixPct >= 5 ? 'Traders paid up for protection' : 'Demand for protection edged up', text };
  return { title: vixPct >= 5 ? 'Traders are paying more for protection' : vixPct <= -5 ? 'Demand for protection dropped' : 'Demand for protection barely moved', text };
}

function trendFinding({ trend }: MarketInputs): Finding | null {
  if (!trend || !ok(trend.distPct)) return null;
  const high = !ok(trend.fromHighPct) ? '' : Math.abs(trend.fromHighPct) < 0.05 ? ' and at its one-year high' : ` and ${pct(trend.fromHighPct)} below its one-year high`;
  return {
    title: trend.distPct >= 0 ? 'The long trend still points up' : 'The long trend points down',
    text: `Nifty is ${pct(trend.distPct)} ${trend.distPct >= 0 ? 'above' : 'below'} its 200-day average${high}.`,
  };
}

export const marketFindings = (x: MarketInputs): Finding[] =>
  [breadthFinding(x), flowFinding(x), vixFinding(x), trendFinding(x)].filter((f): f is Finding => f !== null);

// ─── One stock ────────────────────────────────────────────────────────────────

/** Share of trades that must reach the target for the plan to pay for its stops and costs. `costPct` is the round trip. */
export function breakEvenWinRate(price: number | null | undefined, stop: number | null | undefined, target: number | null | undefined, costPct: number): number | null {
  if (!ok(price) || !ok(stop) || !ok(target) || stop >= price) return null;
  const win = (target / price - 1) * 100 - costPct;
  const loss = (1 - stop / price) * 100 + costPct;
  return win > 0 ? loss / (win + loss) : null;
}

export interface StockInputs {
  price?: number | null; sma50?: number | null; sma200?: number | null; rsi?: number | null; yearPct?: number | null;
  rating?: string | null; score?: number | null;
  bullish?: number | null; bearish?: number | null;
  /** Oldest first, percent of the company. */
  foreign?: number[]; promoterPledgePct?: number | null;
  pe?: number | null; forwardPe?: number | null; earningsGrowth?: number | null;
  brokers?: { positive: number; negative: number; total: number } | null;
  sectorRet21d?: number | null; daysToResults?: number | null; debtRatio?: number | null; interestCover?: number | null;
}

export function stockFindings(x: StockInputs): { forIt: Finding[]; against: Finding[]; verdict: Finding } {
  const forIt: Finding[] = [], against: Finding[] = [];
  const add = (good: boolean, title: string, text: string) => (good ? forIt : against).push({ title, text });

  if (ok(x.price) && ok(x.sma200) && x.sma200 > 0) {
    const d = (x.price / x.sma200 - 1) * 100;
    const year = ok(x.yearPct) ? `, and it has ${x.yearPct < 0 ? 'lost' : 'gained'} ${pct(x.yearPct, 0)} in a year` : '';
    add(d >= 0, d >= 0 ? 'Above its long-term average' : 'Below its long-term average', `The price is ${pct(d)} ${d >= 0 ? 'above' : 'below'} its 200-day average${year}.`);
  }
  if (ok(x.price) && ok(x.sma50) && x.sma50 > 0) {
    const d = (x.price / x.sma50 - 1) * 100;
    const rsi = ok(x.rsi) ? ` RSI is ${x.rsi.toFixed(0)}${x.rsi >= 70 ? ', which counts as overbought' : x.rsi <= 30 ? ', which counts as oversold' : ''}.` : '';
    add(d >= 0, d >= 0 ? 'Firm over recent weeks' : 'Weak over recent weeks', `It trades ${pct(d)} ${d >= 0 ? 'above' : 'below'} its 50-day average.${rsi}`);
  }
  if (x.foreign && x.foreign.length >= 2) {
    const [a, b] = [x.foreign[0], x.foreign.at(-1)!];
    if (Math.abs(b - a) >= 0.5) add(b > a, b > a ? 'Foreign funds are adding' : 'Foreign funds are leaving', `Their holding went from ${a.toFixed(1)}% to ${b.toFixed(1)}% over ${x.foreign.length} quarters.`);
  }
  if (ok(x.earningsGrowth) && Math.abs(x.earningsGrowth) >= 0.05) {
    const g = x.earningsGrowth * 100;
    add(g > 0, g > 0 ? 'Profits are growing' : 'Profits are shrinking', `Earnings ${g > 0 ? 'rose' : 'fell'} ${pct(g, 0)} from a year earlier.`);
  }
  if (ok(x.pe) && x.pe > 0 && ok(x.forwardPe) && x.forwardPe > 0) {
    const cheaper = x.forwardPe < x.pe;
    add(cheaper, cheaper ? 'Analysts expect earnings to grow' : 'Analysts expect earnings to fall', `It costs ${x.pe.toFixed(1)} times past earnings and ${x.forwardPe.toFixed(1)} times next year’s estimate.`);
  }
  if (x.brokers && x.brokers.total >= 3) {
    const { positive, negative, total } = x.brokers;
    if (positive !== negative) add(positive > negative, positive > negative ? 'Brokers lean positive' : 'Brokers lean negative', `${positive} of ${total} rate it buy or outperform, and ${negative} rate it below hold.`);
  }
  if (ok(x.bullish) && ok(x.bearish) && x.bullish !== x.bearish) {
    add(x.bullish > x.bearish, x.bullish > x.bearish ? 'More screeners are bullish' : 'More screeners are bearish', `It appears in ${x.bullish} bullish and ${x.bearish} bearish screeners.`);
  }
  if (ok(x.sectorRet21d) && Math.abs(x.sectorRet21d) >= 1) {
    add(x.sectorRet21d > 0, x.sectorRet21d > 0 ? 'Its sector is strong' : 'Its sector is weak', `The sector ${x.sectorRet21d > 0 ? 'gained' : 'lost'} ${pct(x.sectorRet21d)} over the last 21 sessions.`);
  }
  if (ok(x.debtRatio) && x.debtRatio > 2) add(false, 'It carries heavy debt', `Debt is ${x.debtRatio.toFixed(1)} times shareholders’ equity.`);
  if (ok(x.interestCover) && x.interestCover < 1.5) add(false, 'Interest is hard to cover', `Operating profit covers interest ${x.interestCover.toFixed(1)} times.`);
  if (ok(x.promoterPledgePct) && x.promoterPledgePct > 0) add(false, 'Promoters have pledged shares', `${pct(x.promoterPledgePct)} of the promoters’ holding is pledged to lenders.`);
  if (ok(x.daysToResults) && x.daysToResults >= 0 && x.daysToResults <= 10) {
    add(false, 'Results are close', x.daysToResults === 0 ? 'Results are due today, and prices can jump either way.' : `Results are due in ${x.daysToResults} day${x.daysToResults === 1 ? '' : 's'}, and prices can jump either way.`);
  }
  return { forIt, against, verdict: verdict(x, forIt.length, against.length) };
}

function verdict(x: StockInputs, good: number, bad: number): Finding {
  if (!x.rating && good + bad === 0) return { title: 'Not enough data for a view', text: 'We hold too little on this stock to weigh it up.' };
  const count = `${good} fact${good === 1 ? '' : 's'} below ${good === 1 ? 'leans' : 'lean'} in its favour and ${bad} against.`;
  if (!x.rating) return { title: 'We have not ranked this stock', text: count };
  const side = /Buy/.test(x.rating) ? 1 : /Sell/.test(x.rating) ? -1 : 0;
  const scored = ok(x.score) ? `It scores ${x.score.toFixed(1)} out of 100, which is a rank and not a chance of winning. ` : '';
  if (side === 0) return { title: `Rated ${x.rating}: no call either way`, text: scored + count };
  const [agree, disagree] = side > 0 ? [good, bad] : [bad, good];
  const tail = agree + disagree < 2 ? 'with little evidence to check it against' : agree >= disagree * 2 && agree - disagree > 1 ? 'and most of the evidence agrees'
    : disagree >= agree * 2 && disagree - agree > 1 ? 'but most of the evidence disagrees' : 'but the evidence is split';
  return { title: `Rated ${x.rating}, ${tail}`, text: scored + count };
}
