// PreToolUse(Edit|Write): surface the rule file for the path being edited, and what the data
// dictionary says about every table the new text reads or writes.
// ponytail: substring matching, not a router. Add a line when a rule file earns one.

import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const ROOT = fileURLToPath(new URL('../../', import.meta.url));
const DICTIONARY = `${ROOT}src/server/ontology/dictionary/`;
const MARKER_DIR = `${ROOT}.claude/.session-start`;
const MAX_TABLES = 5;

const clip = (s, n) => (s.length <= n ? s : `${s.slice(0, n - 3).trimEnd()}...`);

/** Dictionary notes for the documented tables in `text`, skipping those in `seen`. */
export function getTableNotes(filePath, text, seen = []) {
  const p = String(filePath ?? '').replace(/\\/g, '/');
  if (!/\.(py|ts|tsx|sql)$/.test(p) || /(^|\/)(tests?|__tests__)\//.test(p)) return { tables: [], text: '' };
  const names = [...String(text ?? '').matchAll(/\b(?:FROM|JOIN|INTO|UPDATE)\s+(?:ONLY\s+)?(?:public\.)?"?([a-z_][a-z0-9_]*)/gi)]
    .map(m => m[1].toLowerCase());
  const tables = [...new Set(names)]
    .filter(t => !seen.includes(t) && existsSync(`${DICTIONARY}${t}.json`))
    .slice(0, MAX_TABLES);
  if (!tables.length) return { tables, text: '' };
  const lines = tables.map(t => {
    const d = JSON.parse(readFileSync(`${DICTIONARY}${t}.json`, 'utf8'));
    const caveats = (d.caveats ?? []).slice(0, 3).map(c => clip(c, 200)).join(' / ');
    return `- ${t} (model input: ${d.training_use}; ${d.status}): ${clip(d.purpose, 180)} Grain: ${clip(d.grain, 120)}` +
      (caveats ? ` Traps: ${caveats}` : '');
  });
  return {
    tables,
    text: `What the tables in this edit hold (data dictionary):\n${lines.join('\n')}\n` +
      'Units and column traps: from src/server run `python -m ontology use "<SQL or file>"`.',
  };
}

export function getRulesForPath(filePath) {
  if (!filePath) return null;
  const p = String(filePath).replace(/\\/g, '/');
  if (!/\.(py|ts|tsx|sql)$/.test(p)) return null;

  const rules = [];
  const add = f => rules.includes(f) || rules.push(f);
  const extras = [];
  const addExtra = f => extras.includes(f) || extras.push(f);

  if (/(rank|scor|signal|conviction|confluence|outcome)/i.test(p)) add('scoring-authority.md');
  if (/(fetcher|_client|screener|stockMapping|dataQualityChecks)/i.test(p)) add('data-sources.md');
  if (/(backtest|factor_|accuracy|performance_tracker|calibrat|_edge)/i.test(p)) add('measurement.md');
  if (/(ml_|_model|model_|classifier|predictor|ensemble|promotion|drift_|dl_engine|ranker|backtest|factor_|_edge|ablation|walkforward|calibrat)/i.test(p)) add('ml-model-bugs.md');
  if (/\.py$/.test(p) || /\.sql$/.test(p)) add('recurring-bugs.md');
  // The reviews are typed-only commands (disable-model-invocation), so name the file to read, not /name.
  // None of them was used in the 30 days to 2026-12-24.
  if (!/(^|\/)(tests?|__tests__)\//.test(p)) {
    if (/(^|\/)migrations\/.*\.sql$/.test(p)) addExtra('migration-safety-review.md');
    if (/src\/server\/(router|routers\/.*)\.ts$/.test(p)) addExtra('trpc-surface-review.md');
    if (/promotion/i.test(p)) addExtra('ml-promotion-gate-review.md');
    if (/(backtest|accuracy)/i.test(p)) addExtra('measurement-integrity-review.md');
  }

  if (!rules.length && !extras.length) return null;
  const parts = [];
  if (rules.length) {
    parts.push(
      `Rules that apply to ${p}: ` +
      rules.map(r => `.claude/rules/${r}`).join(', ') +
      `. Read any you have not already read this session before editing.`
    );
  }
  if (extras.length) {
    parts.push(
      `Before finishing, read and follow ${extras.map(e => `.claude/commands/${e}`).join(', ')} on this change (once per change).`
    );
  }

  return {
    rules,
    extras,
    hookSpecificOutput: {
      hookEventName: 'PreToolUse',
      additionalContext: parts.join(' '),
    },
  };
}

if (process.env.NODE_ENV !== 'test' && !process.env.VITEST) {
  let raw = '';
  process.stdin.on('data', c => (raw += c));
  process.stdin.on('end', () => {
    let payload;
    try { payload = JSON.parse(raw); } catch { process.exit(0); }
    const input = payload.tool_input ?? {};
    const parts = [getRulesForPath(input.file_path)?.hookSpecificOutput.additionalContext];
    // Each table is explained once per session. The notes must never block an edit.
    try {
      const sid = String(payload.session_id ?? '').replace(/[^\w-]/g, '');
      const marker = sid && `${MARKER_DIR}/tables-${sid}.json`;
      const seen = marker && existsSync(marker) ? JSON.parse(readFileSync(marker, 'utf8')) : [];
      const notes = getTableNotes(input.file_path, input.content ?? input.new_string, seen);
      parts.push(notes.text);
      if (marker && notes.tables.length) {
        mkdirSync(MARKER_DIR, { recursive: true });
        writeFileSync(marker, JSON.stringify([...seen, ...notes.tables]));
      }
    } catch { /* keep the rule pointer */ }
    const additionalContext = parts.filter(Boolean).join('\n');
    if (!additionalContext) process.exit(0);
    process.stdout.write(JSON.stringify({ hookSpecificOutput: { hookEventName: 'PreToolUse', additionalContext } }));
  });
}

