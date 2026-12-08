import { createHash } from 'node:crypto';

const IST_OFFSET_MS = 5.5 * 60 * 60 * 1000;
const DAY_MS = 24 * 60 * 60 * 1000;

function localDateKey(localUtcDate) {
  const y = localUtcDate.getUTCFullYear();
  const m = String(localUtcDate.getUTCMonth() + 1).padStart(2, '0');
  const d = String(localUtcDate.getUTCDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

/**
 * Latest NSE intraday slot that should have completed by now.
 *
 * Dates are evaluated in fixed Asia/Kolkata time (India has no DST), weekends and recorded NSE
 * holidays are excluded, and a grace window keeps an occurrence from becoming late while its
 * worker can still be finishing. Returning the actual due epoch lets the doctor compare the
 * heartbeat directly instead of applying a calendar-hour threshold across closed days.
 */
export function latestExpectedNseIntradaySlot(
  now,
  holidayDates = [],
  {
    openHour = 9,
    openMinute = 30,
    closeHour = 15,
    closeMinute = 30,
    intervalMinutes = 15,
    graceMinutes = 20,
    lookbackDays = 35,
  } = {},
) {
  const nowMs = now instanceof Date ? now.getTime() : Number(now);
  if (!Number.isFinite(nowMs)) throw new TypeError('now must be a valid Date or epoch');

  const holidays = new Set(holidayDates.map(String));
  const localNow = new Date(nowMs + IST_OFFSET_MS);
  const localTodayMs = Date.UTC(
    localNow.getUTCFullYear(),
    localNow.getUTCMonth(),
    localNow.getUTCDate(),
  );
  const eligibleThrough = nowMs - graceMinutes * 60_000;
  const firstSlotMinute = openHour * 60 + openMinute;
  const lastSlotMinute = closeHour * 60 + closeMinute;
  let latest = null;

  for (let offset = lookbackDays; offset >= 0; offset -= 1) {
    const localDay = new Date(localTodayMs - offset * DAY_MS);
    const weekday = localDay.getUTCDay();
    if (weekday === 0 || weekday === 6 || holidays.has(localDateKey(localDay))) continue;

    for (let minute = firstSlotMinute; minute <= lastSlotMinute; minute += intervalMinutes) {
      const slotMs = Date.UTC(
        localDay.getUTCFullYear(),
        localDay.getUTCMonth(),
        localDay.getUTCDate(),
        Math.floor(minute / 60),
        minute % 60,
      ) - IST_OFFSET_MS;
      if (slotMs <= eligibleThrough) latest = slotMs;
    }
  }
  return latest;
}

/** Latest weekday NSE job run whose own completion grace has elapsed. */
export function latestExpectedNseDailyRun(
  now,
  holidayDates = [],
  {
    hourUtc,
    minuteUtc = 0,
    graceMinutes = 0,
    lookbackDays = 35,
  } = {},
) {
  const nowMs = now instanceof Date ? now.getTime() : Number(now);
  if (!Number.isFinite(nowMs)) throw new TypeError('now must be a valid Date or epoch');
  if (!Number.isInteger(hourUtc) || hourUtc < 0 || hourUtc > 23) {
    throw new TypeError('hourUtc must be an integer from 0 to 23');
  }

  const holidays = new Set(holidayDates.map(String));
  const localNow = new Date(nowMs + IST_OFFSET_MS);
  const localTodayMs = Date.UTC(
    localNow.getUTCFullYear(),
    localNow.getUTCMonth(),
    localNow.getUTCDate(),
  );
  let latest = null;

  for (let offset = lookbackDays; offset >= 0; offset -= 1) {
    const localDay = new Date(localTodayMs - offset * DAY_MS);
    const weekday = localDay.getUTCDay();
    if (weekday === 0 || weekday === 6 || holidays.has(localDateKey(localDay))) continue;
    const runMs = Date.UTC(
      localDay.getUTCFullYear(),
      localDay.getUTCMonth(),
      localDay.getUTCDate(),
      hourUtc,
      minuteUtc,
    );
    if (runMs + graceMinutes * 60_000 <= nowMs) latest = runMs;
  }
  return latest;
}

/** NSE session date whose first intraday slot is already due, in YYYY-MM-DD. */
export function latestNseSessionDate(now, holidayDates = []) {
  const slotMs = latestExpectedNseIntradaySlot(now, holidayDates);
  if (slotMs == null) return null;
  return localDateKey(new Date(slotMs + IST_OFFSET_MS));
}

/**
 * Only signatures demonstrated to be transient are suppressed in the 48-hour summary.
 * A provider name, HTTP 404, or generic "steps failed" text is not evidence of recovery.
 */
export function isKnownTransientFailure(message) {
  const text = String(message || '');
  return /waf|captcha|429|execution budget|failed to send|Live Market Screener.*(?:timeout|aborted)|niftytrader.*(?:timeout|aborted|unauthorized|403)|trendlyne.*(?:timeout|aborted|waf|captcha)|marketsmojo.*(?:timeout|aborted|rate.?limit)|(?:connection|server) (?:closed|reset).*unexpectedly/i.test(text);
}

/** Failures still requiring action: neither a known transient nor followed by a success. */
export function unrecoveredFailureRows(rows) {
  return rows.filter(row => !row.recovered && !isKnownTransientFailure(row.err));
}

const EVIDENCE_LANE_DQ = new Set(['ur-engine-dispersion-collapse']);

/** Keep known no-edge evidence visible without letting it mask an unrelated hard DQ failure. */
export function classifyLatestDq(rows) {
  const failing = rows.filter(row => row.status === 'fail' || row.status === 'error');
  const blocking = failing.filter(row => !EVIDENCE_LANE_DQ.has(row.check_id));
  const counts = new Map();
  for (const row of rows) {
    const current = counts.get(row.status) || { n: 0, crit: 0 };
    current.n += 1;
    if (Number(row.critical)) current.crit += 1;
    counts.set(row.status, current);
  }
  const summary = [...counts.entries()]
    .map(([status, count]) => `${status}=${count.n}${count.crit ? `(crit ${count.crit})` : ''}`)
    .join(' / ');
  if (blocking.length) {
    return { status: 'FAIL', detail: `${summary}; blocking: ${blocking.map(row => row.check_id).join(', ')}` };
  }
  if (failing.length) {
    return {
      status: 'WARN',
      detail: `${summary}; evidence-lane: ${failing.map(row => row.check_id).join(', ')}`,
    };
  }
  return { status: 'PASS', detail: summary };
}

// AF-20261028-20: pm2-out.log reached 387 MB in two months with no rotation module. A live log far
// above pm2-logrotate's 50 MB max_size means rotation is not running even if the module exists.
export function logRotationVerdict({ moduleInstalled, logBytes }) {
  const mb = Math.round((logBytes ?? 0) / 1e6);
  if (!moduleInstalled) return { status: 'FAIL', detail: `pm2-logrotate not installed; pm2-out.log ${mb} MB` };
  if ((logBytes ?? 0) > 200e6) return { status: 'FAIL', detail: `pm2-out.log ${mb} MB: rotation is not running` };
  return { status: 'PASS', detail: `pm2-logrotate installed; pm2-out.log ${mb} MB` };
}

// 2026-11-07: app logs are named and rotated at IST midnight (yesterday becomes app-<day>.log.gz).
// The scan used UTC dates and plain .log only, so just after midnight IST it read no file at all
// and reported "0 error lines" as PASS. Name the days in IST and fall back to the rotated .gz.
export function appLogFilesForScan(now, logDir, exists) {
  const istDay = (ms) => new Date(ms + 5.5 * 3_600_000).toISOString().slice(0, 10);
  const files = [];
  for (const day of [istDay(now.getTime()), istDay(now.getTime() - 86_400_000)]) {
    const plain = `${logDir}/app-${day}.log`;
    if (exists(plain)) files.push({ day, path: plain, gz: false });
    else if (exists(`${plain}.gz`)) files.push({ day, path: `${plain}.gz`, gz: true });
  }
  return files;
}

// AF-20260910-27: a server restart tears down its own sockets and children, and the log lines that
// leaves (ECONNRESET, HOST/OS TERMINATION) were re-triaged by hand after every restart. They are
// benign only when the process demonstrably came back: a boot marker within `beforeMs` after the
// line (or `afterMs` before it, for resets logged while starting). The same text with no boot
// nearby stays unclassified, so a real network fault still surfaces.
export const RESTART_TEARDOWN_RE = /read ECONNRESET|HOST\/OS TERMINATION/;
export const BOOT_MARKER = 'Server running on http';

export function logLineTimeMs(timestamp) {
  const ms = Date.parse(String(timestamp ?? '').replace(' ', 'T'));
  return Number.isFinite(ms) ? ms : null;
}

export function isRestartTeardown(message, tsMs, bootTimesMs, { beforeMs = 10 * 60_000, afterMs = 2 * 60_000 } = {}) {
  if (tsMs === null || !RESTART_TEARDOWN_RE.test(String(message))) return false;
  return bootTimesMs.some(b => tsMs >= b - beforeMs && tsMs <= b + afterMs);
}

function redactLogEvidence(message) {
  return String(message)
    .replace(/\b([a-z][a-z0-9+.-]*:\/\/)[^\s/@:]*:[^\s/@]+@/gi, '$1[REDACTED]@')
    .replace(/(https?:\/\/[^\s?"']+)\?[^\s"']*/gi, '$1?[REDACTED]')
    .replace(/\b(Bearer|Basic)\s+[^\s"',;]+/gi, '$1 [REDACTED]')
    .replace(/\b((?:[a-z0-9]+[_-])*(?:authorization|api[_-]?key|access[_-]?token|token|password|cookie|secret))(["']?\s*[:=]\s*)(?:"[^"]*"|'[^']*'|[^\s"',;]+)/gi, '$1$2[REDACTED]')
    .replace(/\b(?:gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+)\b/g, '[REDACTED]')
    .replace(/\beyJ[\w-]+\.[\w-]+\.[\w-]+\b/g, '[REDACTED]');
}

function redactLogField(key, value) {
  if (/^(?:.*[_-])?(?:authorization|api[_-]?key|(?:access|refresh|bot)?[_-]?token|password|secret|cookie)$/i.test(key)) {
    return '[REDACTED]';
  }
  return typeof value === 'string' ? redactLogEvidence(value) : value;
}

export function collectLogFindings(files, benignPatterns = []) {
  const entries = [];
  const boots = [];
  for (const { file, text } of files) {
    for (const line of text.split('\n')) {
      let record;
      try {
        record = JSON.parse(line);
      } catch {
        if (!/\b(?:warn(?:ing)?|[\w.]*error|traceback)\b/i.test(line)) continue;
        record = {
          level: /\bwarn(?:ing)?\b/i.test(line) ? 'warn' : 'error',
          message: `Unstructured diagnostic: ${line}`,
        };
      }
      if (!record || typeof record !== 'object') continue;
      const message = redactLogEvidence(
        [record.message, record.stack].filter(value => value != null).join('\n'),
      );
      const ts = logLineTimeMs(record.timestamp);
      if (message.includes(BOOT_MARKER) && ts !== null) boots.push(ts);
      if (!['warn', 'warning', 'error'].includes(record.level)) continue;
      const context = JSON.parse(JSON.stringify(Object.fromEntries(
        Object.entries(record).filter(([key]) => !['message', 'stack', 'timestamp', 'level'].includes(key)),
      ), redactLogField));
      entries.push({ message, ts, context, level: record.level === 'warning' ? 'warn' : record.level, file });
    }
  }
  const seen = new Map();
  for (const entry of entries) {
    const teardown = isRestartTeardown(entry.message, entry.ts, boots);
    const signature = createHash('sha256').update(
      `${entry.level}:${teardown ? 'restart:' : ''}` +
      [entry.message, entry.context.fullStderr || entry.context.stderrSnippet || '']
        .join('\n').replace(/[0-9a-f-]{16,}/gi, '#'),
    ).digest('hex').slice(0, 16);
    if (!seen.has(signature)) {
      seen.set(signature, {
        signature, level: entry.level, count: 0, message: entry.message,
        context: entry.context,
        first: entry.ts, last: entry.ts, files: [],
        benign: teardown ? 'restart teardown (a server boot follows within 10 min)'
          : (benignPatterns.find(([pattern]) => pattern.test(entry.message)) || [])[1] || null,
      });
    }
    const finding = seen.get(signature);
    finding.count++;
    if (!finding.files.includes(entry.file)) finding.files.push(entry.file);
    if (entry.ts !== null) {
      finding.first = finding.first === null ? entry.ts : Math.min(finding.first, entry.ts);
      finding.last = finding.last === null ? entry.ts : Math.max(finding.last, entry.ts);
    }
  }
  return [...seen.values()];
}

export function serializeDoctorReport(checks, findings, files) {
  return JSON.stringify({
    generatedAt: new Date().toISOString(),
    checks,
    logs: { files, findings },
  }, redactLogField, 2) + '\n';
}
