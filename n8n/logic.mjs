/**
 * Decision logic of the n8n alert workflows. `build.mjs` copies these functions into n8n Code
 * nodes, so each one is self-contained: no imports, no names from outside its own body except the
 * other functions listed beside it in build.mjs.
 */

/**
 * One health check. `probes` holds the raw HTTP results, `state` what earlier runs remembered.
 * Returns the new state and the messages to send. An alert counts as sent only when applySent()
 * records it, so a message Telegram refused goes out again on the next run.
 * A check with `partOf` is a second message on the same fault, so the first one's all-clear covers both.
 */
export function evaluateHealth(prev, probes, now) {
  const MIN = 60_000;
  const CHECKS = {
    site: { after: 5 * MIN, down: 'The website is not responding', up: 'The website is responding again',
      help: 'On the laptop, run <code>pm2 status</code> and check bharat-server.' },
    // 2026-12-31: the frozen site came back only with a restart of Windows, two and a half hours after the first message.
    siteStuck: { after: 20 * MIN, partOf: 'site', once: true, down: 'The website is still down', up: 'The website is responding again',
      help: 'Run <code>pm2 restart bharat-server</code> on the laptop. If pm2 does not answer, or the site is not back after 5 minutes, restart the laptop.' },
    db: { after: 10 * MIN, down: 'The database is not answering', up: 'The database is answering again',
      help: 'Check in Docker Desktop that bharat_timescaledb is running.' },
    ml: { after: 15 * MIN, down: 'The prediction service (ml-api) is not responding', up: 'The prediction service (ml-api) is back',
      help: 'On the laptop, run <code>pm2 status</code> and check ml-api.' },
    scores: { after: 15 * MIN, down: 'The stock score service (alphaquant-api) is not responding', up: 'The stock score service (alphaquant-api) is back',
      help: 'On the laptop, run <code>pm2 status</code> and check alphaquant-api.' },
    worker: { after: 15 * MIN, down: 'The engine worker is not responding', up: 'The engine worker is back',
      help: 'On the laptop, run <code>pm2 status</code> and check engine-worker.' },
    jobs: { after: 15 * MIN, down: 'No news has been collected for 3 hours', up: 'News is being collected again',
      help: 'If the laptop had no internet, this clears within 15 minutes of it coming back. If no all-clear follows, the scheduler is stuck and its own job alerts may be silent too.' },
    unplugged: { after: 10 * MIN, down: 'The laptop is running on battery', up: 'The laptop is plugged in again', power: true,
      help: 'Plug it in: the website and its jobs stop when the battery runs out.' },
    battery: { after: 0, partOf: 'unplugged', down: 'The laptop battery is low', up: 'The laptop is plugged in again', power: true,
      help: 'Plug it in now: the website and its jobs stop when the battery runs out.' },
  };
  const LOW_BATTERY = 30;       // percent; about an hour and a quarter at the rate of 2026-12-31
  const GAP = 6 * MIN;          // no check for this long: the laptop slept or was restarted
  const GRACE = 10 * MIN;       // time for everything to start after that
  const JOBS_NEED_UPTIME = 60 * MIN;
  const REMIND = 12 * 60 * MIN;

  const state = { lastRun: now, graceUntil: prev.graceUntil ?? 0, siteUpSince: prev.siteUpSince ?? null,
    since: { ...prev.since }, alerted: { ...prev.alerted } };
  if (!prev.lastRun || now - prev.lastRun > GAP) {
    state.graceUntil = now + GRACE;
    state.siteUpSince = null;
    for (const k of Object.keys(state.since)) if (!state.alerted[k]) delete state.since[k];
  }

  const ok = (p) => p?.statusCode >= 200 && p.statusCode < 300;
  const siteOk = ok(probes.site);
  if (!siteOk) state.siteUpSince = null;
  else state.siteUpSince ??= now;

  const newsRows = ok(probes.news) ? probes.news.body?.result?.data?.json : undefined;
  const power = ok(probes.worker) ? probes.worker.body?.power : null;
  // Market hours and the evening jobs, weekdays. The laptop may be carried around at other times.
  const ist = new Date(now + 19_800_000);
  const minute = ist.getUTCHours() * 60 + ist.getUTCMinutes();
  const needsMains = ist.getUTCDay() % 6 !== 0 && ((minute >= 540 && minute < 960) || minute >= 1110);
  // true = working, false = failing, null = cannot tell from here, so nothing is concluded.
  const verdict = {
    site: siteOk,
    siteStuck: siteOk,
    unplugged: !power ? null : power.plugged ? true : needsMains ? false : null,
    battery: !power ? null : power.plugged ? true : power.percent != null && power.percent <= LOW_BATTERY ? false : null,
    db: ok(probes.worker) && probes.worker.body?.db === 'ok' ? true
      : Array.isArray(newsRows) ? true
        : (ok(probes.worker) && probes.worker.body?.db) || (siteOk && probes.news?.statusCode >= 500) ? false : null,
    ml: ok(probes.ml),
    scores: ok(probes.scores),
    worker: ok(probes.worker),
    jobs: !Array.isArray(newsRows) || !siteOk ? null
      : newsRows.length > 0 ? true
        : now - state.siteUpSince >= JOBS_NEED_UPTIME ? false : null,
  };

  const clock = (t) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
  const span = (ms) => { const m = Math.max(1, Math.round(ms / MIN)); return m < 90 ? `${m} minutes` : `${Math.round(m / 60)} hours`; };
  const messages = [];
  for (const [key, check] of Object.entries(CHECKS)) {
    if (verdict[key] === null && !state.alerted[key]) delete state.since[key];
    if (verdict[key] === true) {
      if (state.alerted[key] && !state.alerted[check.partOf]) {
        messages.push({ key, kind: 'up', text: `✅ <b>${check.up}</b>${check.power ? '' : `\nIt was down for about ${span(now - state.since[key])}.`}` });
      } else { delete state.since[key]; delete state.alerted[key]; }
    } else if (verdict[key] === false) {
      if (now < state.graceUntil && !state.since[key]) continue;
      state.since[key] ??= now;
      const last = state.alerted[key];
      if (now - state.since[key] >= check.after && (!last || (!check.once && now - last >= REMIND))) {
        const fact = !check.power ? `${last ? 'Still down, since' : 'Since'} ${clock(state.since[key])}. ` : power.percent != null ? `${power.percent}% is left. ` : '';
        messages.push({ key, kind: 'down', text: `🔴 <b>${check.down}</b>\n${fact}${check.help}` });
      }
    }
  }
  return { state, messages };
}

/** Records messages Telegram accepted. */
export function applySent(state, messages, now) {
  const next = { ...state, since: { ...state.since }, alerted: { ...state.alerted } };
  for (const m of messages) {
    if (m.kind === 'down') next.alerted[m.key] = now;
    else { delete next.alerted[m.key]; delete next.since[m.key]; }
  }
  return next;
}

/** The part of an NSE filing that says what it is about: "... has informed the Exchange about X |SUBJECT: X". */
export function filingSubject(summary) {
  const m = /\|\s*SUBJECT:\s*(.+?)\s*$/is.exec(summary ?? '');
  return m ? m[1].replace(/\s+/g, ' ') : null;
}

/**
 * NSE publishes most events twice, a letter and a machine-readable copy ("-XBRL", "(Sub-para 4-Para B)"),
 * in either order and minutes to hours apart. `kind` is the same for both.
 */
export function filingKind(subject) {
  const COPY = /-\s*XBRL\s*$|\(\s*Sub-para[^)]*\)?\s*$/i;
  const label = subject.replace(COPY, '').trim();
  const KINDS = [['acquisition', /^acquisition/i], ['merger', /amalgamation|merger/i], ['order', /orders?(\(s\))?\/contracts?/i],
    ['action', /^actions?(\(s\))? ?(taken|initiated)/i], ['capacity', /^capacity addition/i], ['board', /^outcome of board meeting/i]];
  return { copy: COPY.test(subject), label, kind: KINDS.find(([, re]) => re.test(label))?.[0] ?? label.toLowerCase() };
}

/**
 * Whether a filing is worth a message. Routine ones (meetings, newspaper copies, ESOPs) are not, nor are the ten kinds
 * dropped on 2026-12-28 because they did not visibly move prices (AF-20261228-05): fund raising, start of production,
 * litigation, rating revision, sale or disposal, director resignation, auditor change, scheme of arrangement, record
 * date updates, actions taken.
 */
export function isMajorFiling(summary, source) {
  if (source === 'NSE Financial Results') return true;
  const subject = filingSubject(summary);
  if (!subject) return false;
  const MAJOR = new RegExp([
    '^outcome of board meeting', '^board meeting intimation', '^(financial )?results?\\b', '^record date(?! updates)', '^book closure', '^dividend', '^bonus', 'stock split', 'sub-?division',
    'buy-?back', '^rights issue', '^acquisition', 'amalgamation|merger',
    'orders?(\\(s\\))?/contracts?', 'insolvency', '^disclosure of material issue',
    'key licenses', '^rumour verification', '^news verification', '^monthly business updates',
    '^capacity addition', '\\bdefault\\b', '\\bfraud\\b',
  ].join('|'), 'i');
  if (MAJOR.test(subject)) return true;
  const VAGUE = /^(general updates|updates|press release|clarification)/i;
  const BODY = /\bbonus (issue|shares?|equity)|stock split|sub-?division|buy-?back|rights issue|demerger|\bmerger|open offer|\bfraud\b|\bdefault(ed)? (in|on)\b|\bfire (at|in|broke)|\bboard meeting\b.{0,80}\bresults\b/i;
  return VAGUE.test(subject) && BODY.test(summary);
}

/**
 * News on the current picks. `inputs`: picks (getBuyRecommendations), flags (getEarningsFlags),
 * actions (getCorporateActionsCalendar), news (one array per getNewsItems request),
 * cut (true when newsCut() found one of them incomplete).
 * The first run only remembers the filings already published and sends the coming events.
 */
export function evaluatePickNews(prev, inputs, now) {
  const DAY = 86_400_000;
  const IST = 19_800_000;
  const RESULTS_AHEAD = 7;
  const COPY_WAIT = 45 * 60_000;
  const esc = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  const isoDay = (ms) => new Date(ms).toISOString().slice(0, 10);
  const niceDay = (iso) => new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-IN', { timeZone: 'UTC', weekday: 'short', day: 'numeric', month: 'short' });
  const today = isoDay(now + IST);

  const seen = {};
  for (const [k, t] of Object.entries(prev.seen ?? {})) if (now - t < 45 * DAY) seen[k] = t;
  const symbols = new Set(inputs.picks.map((p) => p.symbol));
  const items = [];

  for (const f of inputs.flags.rows ?? []) {
    const days = f.days_to_next_results == null ? NaN : Number(f.days_to_next_results);
    if (!symbols.has(f.symbol) || !Number.isFinite(days)) continue;
    const date = isoDay(Date.parse(`${String(f.date).slice(0, 10)}T00:00:00Z`) + days * DAY);
    const ahead = (Date.parse(date) - Date.parse(today)) / DAY;
    if (ahead < 0 || ahead > RESULTS_AHEAD) continue;
    items.push({ key: `results:${f.symbol}:${date}`, group: 'events', line: `📅 <b>${esc(f.symbol)}</b>: results due ${niceDay(date)}` });
  }

  const ACTIONS = { SPLIT: 'stock split', BONUS: 'bonus issue', RIGHTS: 'rights issue' };
  for (const a of inputs.actions) {
    const type = ACTIONS[String(a.action_type).toUpperCase()];
    const date = String(a.ex_date).slice(0, 10);
    if (!symbols.has(a.symbol) || !type || date < today) continue;
    items.push({ key: `action:${a.symbol}:${type}:${date}`, group: 'events',
      line: `🔀 <b>${esc(a.symbol)}</b>: ${type}, price adjusts on ${niceDay(date)}` });
  }

  const firstRun = !prev.lastRun;
  const quietKeys = [];
  const filings = [];
  const texts = new Set();
  for (const n of inputs.news.flat()) {
    if (n.source !== 'NSE Announcements' && n.source !== 'NSE Financial Results') continue;
    let tagged = [];
    try { tagged = JSON.parse(n.symbols_json ?? '[]'); } catch { /* an unreadable tag list names no stock */ }
    // The filer comes first in the list; later names are only mentioned.
    const symbol = Array.isArray(tagged) ? tagged[0] : null;
    if (!symbols.has(symbol) || !isMajorFiling(n.summary, n.source)) continue;
    const at = Date.parse(n.published_at ?? '');
    if (Number.isFinite(at) && now - at > 1.5 * DAY) continue;
    const key = `filing:${n.id}`;
    if (firstRun) { quietKeys.push(key); continue; }
    const { copy, label: subject, kind } = filingKind(n.source === 'NSE Financial Results' ? 'Financial results filed' : filingSubject(n.summary));
    const body = String(n.summary ?? '').replace(/\|\s*SUBJECT:.*$/is, '').replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ')
      .replace(/^.*?has informed the Exchange (about|regarding|that)\s*/i, '').trim();
    const same = `${symbol}|${subject}|${body}`.toLowerCase();
    if (texts.has(same)) { quietKeys.push(key); continue; }
    texts.add(same);
    const more = body && filingKind(body).label.toLowerCase() !== subject.toLowerCase() ? `\n${esc(body.length > 220 ? `${body.slice(0, 217)}...` : body)}` : '';
    const time = Number.isFinite(at)
      ? new Date(at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : null;
    const link = /^https:\/\/\S+$/.test(n.url ?? '') ? `<a href="${esc(n.url)}">Open the filing</a>` : null;
    const foot = [time, link].filter(Boolean).join(' · ');
    filings.push({ key, copy, at, event: `event:${symbol}:${kind}`, group: 'filings', line: `📄 <b>${esc(symbol)}</b>: ${esc(subject)}${more}${foot ? `\n${foot}` : ''}` });
  }

  const fresh = [];
  const taken = new Set(Object.keys(seen));
  for (const it of items) if (!taken.has(it.key)) { taken.add(it.key); fresh.push({ ...it, keys: [it.key] }); }
  // Letters first, so that a copy arriving in the same run is the one left out. A letter is left out only when its copy went first.
  const recent = (k) => seen[k] != null && now - seen[k] < DAY;
  const sentNow = new Set();
  for (const it of filings.sort((a, b) => Number(a.copy) - Number(b.copy))) {
    if (taken.has(it.key)) continue;
    // The letter says more than its copy, so a new copy waits for it. Not remembered: the next run looks again.
    if (it.copy && now - it.at < COPY_WAIT && !recent(it.event) && !sentNow.has(it.event)) continue;
    taken.add(it.key);
    const early = `copyfirst:${it.event}`;
    if (it.copy ? recent(it.event) || sentNow.has(it.event) : recent(early)) {
      quietKeys.push(it.key);
      if (!it.copy) delete seen[early];
      continue;
    }
    sentNow.add(it.event);
    fresh.push({ ...it, keys: it.copy ? [it.key, it.event, early] : [it.key, it.event] });
  }

  const messages = [];
  for (const [group, title] of [['events', '🗓 <b>Coming up for your current picks</b>'], ['filings', '📢 <b>New NSE filings on your current picks</b>']]) {
    let current = null;
    for (const it of fresh.filter((x) => x.group === group)) {
      if (!current || current.text.length + it.line.length > 3500) { current = { text: title, keys: [] }; messages.push(current); }
      current.text += `\n\n${it.line}`;
      current.keys.push(...it.keys);
    }
  }
  const cutKey = `cut:${today}`;
  if (inputs.cut && seen[cutKey] == null) {
    messages.push({ text: '⚠️ The news list was too long to read in full, so some NSE filings on your picks may be missing today.', keys: [cutKey] });
  }
  for (const k of quietKeys) seen[k] = now;
  return { state: { lastRun: now, seen }, messages };
}

/**
 * Broker buy calls from the site's news_broker_calls table (getNewsBrokerCalls). A call is sent when the headline
 * says buy or states an upside; holds, sells and bare mentions stay on the site.
 * The first run only remembers what is already stored.
 */
export function evaluateBrokerCalls(prev, rows, now) {
  const DAY = 86_400_000;
  const esc = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  const seen = {};
  for (const [k, t] of Object.entries(prev.seen ?? {})) if (now - t < 30 * DAY) seen[k] = t;

  // The same call often comes from two sites with the stock spelled differently, so the first word and the target identify it.
  const callKey = (r) => (r.target_price != null
    ? ['call', String(r.stock_name ?? r.symbol).split(' ')[0], r.broker, r.target_price]
    : ['call', r.symbol ?? r.stock_name, r.broker, r.action, r.upside_pct]).join('|').toLowerCase();

  const entries = new Map();
  const taken = new Set();
  for (const r of rows) {
    if (r.action !== 'BUY' && !(r.action === 'UNRATED' && r.upside_pct > 0)) continue;
    const keys = [`id:${r.id}`, callKey(r)];
    if (!prev.started) { for (const k of keys) seen[k] = now; continue; }
    if (keys.some((k) => seen[k] != null || taken.has(k))) continue;
    for (const k of keys) taken.add(k);
    const entry = entries.get(r.url) ?? { ...r, stocks: [], brokers: [], keys: [] };
    const stock = r.symbol ?? r.stock_name;
    if (!entry.stocks.includes(stock)) entry.stocks.push(stock);
    if (r.broker && !entry.brokers.includes(r.broker)) entry.brokers.push(r.broker);
    entry.keys.push(...keys);
    entries.set(r.url, entry);
  }

  const messages = [];
  let current = null;
  for (const e of entries.values()) {
    const time = new Date(e.published_at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
    const facts = [e.brokers.join(', '), e.target_price != null && `Target ₹${Number(e.target_price).toLocaleString('en-IN')}`,
      e.upside_pct != null && `${e.upside_pct}% upside`, e.publisher, time].filter(Boolean).map(esc).join(' · ');
    const link = /^https?:\/\/\S+$/.test(e.url) ? `\n<a href="${esc(e.url)}">Read</a>` : '';
    const line = `<b>${esc(e.stocks.join(', '))}</b>: ${esc(e.headline)}\n${facts}${link}`;
    if (!current || current.text.length + line.length > 3500) { current = { text: '📈 <b>New broker buy calls</b>', keys: [] }; messages.push(current); }
    current.text += `\n\n${line}`;
    current.keys.push(...e.keys);
  }
  return { state: { started: true, seen }, messages };
}

/**
 * Merged changes that are not live. `live` is getLiveVersion, `compares` GitHub's answer per commit ("commit...main"),
 * `plan` is planDeploy from scripts/lib/deployPlan.mjs. A merged file is stale when it was edited on the laptop after
 * the service started, or when the laptop does not have the merged version yet. Only tells; nothing is restarted.
 */
export function evaluateNotLive(prev, live, compares, now, plan) {
  const HOUR = 3_600_000;
  const WAIT = 2 * HOUR;      // whoever merged is usually about to restart
  const REPEAT = 12 * HOUR;
  const GITHUB_LIMIT = 300;   // files GitHub lists in one comparison
  const loads = Object.fromEntries(live.services.filter((s) => s.loads).map((s) => [s.name, s.loads]));
  // The files merged since `commit`, or null when GitHub does not have that commit.
  const merged = (commit) => {
    const r = compares[commit];
    if (r?.statusCode === 404) return null;
    if (r?.statusCode !== 200 || !Array.isArray(r.body?.files)) throw new Error(`GitHub did not compare ${commit}: ${r?.statusCode ?? 'no answer'}`);
    return r.body.files.map((f) => f.filename);
  };
  const missing = merged(live.checkout) ?? [];
  const stale = (part) => {
    const files = merged(part.commit);
    if (!files) return null;
    const edited = new Set(part.edited);
    // A cut list cannot be trusted to name every file, so all edited ones count.
    const changed = files.length >= GITHUB_LIMIT ? [...new Set([...part.edited, ...missing])] : files.filter((f) => edited.has(f) || missing.includes(f));
    return plan(changed, loads).reasons;
  };
  const clock = (t) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
  const count = (files) => `${files.length} changed ${files.length === 1 ? 'file' : 'files'}`;

  const items = [];
  for (const s of live.services) {
    const reasons = stale(s);
    const key = `${s.name}@${s.commit}`;
    if (!reasons) { items.push({ key, line: `• <b>${s.name}</b>: runs a commit that is not on GitHub, so it cannot be compared (started ${clock(s.since)})` }); continue; }
    if (reasons[s.name]) items.push({ key, line: `• <b>${s.name}</b>: ${count(reasons[s.name])} since it started ${clock(s.since)}\n<code>pm2 restart ${s.name}</code>` });
  }
  if (live.web) {
    const build = stale(live.web)?.build;
    if (build) items.push({ key: `web@${live.web.commit}`, line: `• <b>Website pages</b>: ${count(build)} since the release of ${clock(live.web.since)}\n<code>npm run web:release</code>` });
  }
  if (live.migrations.length) {
    items.push({ key: `database@${live.migrations[0]}`, line: `• <b>Database</b>: ${live.migrations.length} not applied (${live.migrations.slice(0, 5).join(', ')})\n<code>npm run migrate:up</code>` });
  }

  const since = Object.fromEntries(items.map((i) => [i.key, prev.since?.[i.key] ?? now]));
  const due = items.filter((i) => now - since[i.key] >= WAIT);
  const state = { since, lastSent: prev.lastSent ?? 0 };
  if (!due.length || now - state.lastSent < REPEAT) return { state, messages: [] };

  const text = ['🚚 <b>Merged but not live</b>', ...due.map((i) => i.line),
    missing.length > 0 && 'The laptop folder is behind GitHub too, so pull before restarting.',
    'A restart also loads any unfinished edits in the folder.'].filter(Boolean).join('\n\n');
  return { state, messages: [{ text }] };
}

/** Hours of news to request: what was fetched since the last run, with room for a slow news job. */
export function newsHours(lastRun, now) {
  return lastRun ? Math.min(72, Math.max(2, Math.ceil((now - lastRun) / 3_600_000) + 1)) : 2;
}

/**
 * True when a news request hit its 200-row limit before reaching the last run, so filings may be missing.
 * The site returns HIGH items first, then MEDIUM, then LOW, each newest first. Only the last level reached is
 * judged: a list full of HIGH items hides MEDIUM and LOW ones, which was about 1% of filings (30 days to 2026-12-26).
 */
export function newsCut(rows, lastRun) {
  if (rows.length < 200 || !lastRun) return false;
  const level = rows[rows.length - 1].impact;
  const times = rows.filter((r) => r.impact === level).map((r) => Date.parse(r.published_at ?? '')).filter(Number.isFinite);
  return !times.length || Math.min(...times) > lastRun;
}
