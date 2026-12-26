// Stop: block completion if code changed this session but no verification command
// actually ran and passed. You are not the verification loop. This is.
//
// This gate used to regex the raw transcript for /pytest/, /vitest/, /tsc --noEmit/.
// That checks whether a command was *mentioned*, not whether it *passed* -- so the
// sentence "I ran pytest" satisfied a hook whose entire purpose is catching exactly
// that claim. It now pairs each tool_use block against its tool_result and requires
// is_error !== true, i.e. a real zero exit.
//
// 2026-08-28: `git diff --name-only HEAD` was the sole source of "changed" -- correct
// for a solo working tree, wrong for this one. recurring-bugs.md's own "Concurrent
// Session Hazards" entry documents multiple sessions editing this repo at once; a
// read-only session was blocked demanding pytest/tsc/vitest for 199 .py/.ts files it
// never touched, because another session's uncommitted work was already dirty in the
// tree before this one's first tool call. Fixed by scoping `changed` to files THIS
// session's own Edit/Write/MultiEdit/NotebookEdit calls actually wrote (paired against
// a non-error tool_result, same pattern as verificationsPassed below) -- not everything
// `git diff` happens to show. A file dirtied only by a concurrent session no longer
// counts; a file this session genuinely edited still requires the same real, passing
// verification it always did.
//
// 2026-12-22 (AF-20261222-17): replaying the gate showed it allowed "done" when the session
// committed first, edited through the shell, created an untracked file, ran the check BEFORE
// the edit, ran one unrelated test file, piped a failing run into `tail` (exit 0), launched it
// in the background, or merely named pytest in a commit message; and any path containing
// "test" was exempt, factor_backtest.py included. So a run now counts only when its output
// shows a pass, it is no older than the last edit, and a full run has passed this session (or
// the files a failed full run listed have since passed). Known gaps: a subagent's edits, and a
// shell write that never names the file (`git apply x.patch`).
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';

const unquoted = cmd => cmd.replace(/"[^"]*"|'[^']*'/g, '""');

// 2026-12-25: matching a mention filed a script that ran vitest, and named 'vitest|pytest' in a process
// filter, as a passing full pytest run. So find where the shell launches a runner: first word of a
// command, after env assignments and launchers. An unknown launcher is not a run; add it here.
const LAUNCHER = /^(if|then|do|else|while|until|time|exec|env|nohup|cross-env|npx|pnpm|yarn|uv|run|timeout|!|\{|\d+[smh]?|-\S+|[\w:$]+=\S*|\$\{?\w+\}?|(\S*[\\/])?(node|python[\d.]*)(\.exe)?)$/;
const RUNNER = /^(?:\S*[\\/])?(?:(vitest)(?:\.mjs|\.cmd)?|(pytest)(?:\.exe)?|(pytest_memory_guard\.py))$/;

/** Test runners a command really launches: [{ kind, args }]. */
function launches(cmd) {
  const flat = cmd
    .replace(/<<-?\s*(['"]?)(\w+)\1([^\n]*)\n[\s\S]*?(?:\n\s*\2\b|$)/g, '$3\n')
    .replace(/[\\`]\r?\n/g, ' ')
    .replace(/(\b(?:ba|z)?sh|\b(?:powershell|pwsh)(?:\.exe)?)((?:\s+-\w+)*)\s+(["'])([\s\S]*?)\3/g, '$1$2;$4;')
    .replace(/"(?:\\"|[^"])*"|'[^']*'/g, q => q.slice(1, -1).replace(/[\s|;&()<>]/g, '_') || '_')
    .replace(/[\d*&]?>>?\s*&?[^\s;|&)]+/g, ' ');
  return flat.split(/[|;&\n()]/).flatMap(part => {
    const words = part.trim().split(/\s+/);
    const i = words.findIndex(w => !LAUNCHER.test(w));
    if (words[i] === 'npm') {
      const j = words[i + 1] === 'run' ? i + 2 : i + 1;
      return words[j] === 'test' ? [{ kind: 'vitest', args: words.slice(j + 1) }] : [];
    }
    const m = RUNNER.exec(words[i] ?? '');
    if (!m) return [];
    // The memory guard always runs the whole gate; paths passed to it are added, not substituted.
    return [{ kind: m[1] ?? 'pytest', args: m[3] ? [] : words.slice(i + 1) }];
  });
}

/** Which verification a shell command counts as, or null. */
export function classify(cmd) {
  const runs = launches(cmd);
  if (runs.some(r => r.kind === 'pytest' && !r.args.some(x => /^(--collect-only|--co)$/.test(x)))) return 'pytest';
  if (runs.some(r => r.kind === 'vitest')) return 'vitest';
  const bare = unquoted(cmd);
  if (/tsc\s+--noEmit|\bnpm run lint\b/.test(bare)) return 'tsc';
  if (/factor_backtest\.py\b/.test(bare) && !/\s(--help|-h)\b/.test(bare)) return 'backtest';
  return null;
}

/** True when any run in the command selects part of the suite. A directory is still a full run for pytest. */
export function isNarrow(kind, cmd) {
  return launches(cmd).filter(r => r.kind === kind).some(({ args }) => kind === 'pytest'
    ? /\.py\b|::|(^|\s)-(k|m)\b|--lf\b|--last-failed\b|(^|\s)\$/.test(args.join(' '))
    : args.some((x, i) => /^(-t|--testNamePattern|--changed|--config|-c)/.test(x)
      || (x !== 'run' && !x.startsWith('-') && !/^(--project|--reporter|--pool)$/.test(args[i - 1] ?? ''))));
}

// Exit status is not enough: `pytest | tail` exits 0 on a red suite.
const SUMMARY = {
  pytest: { pass: /\b\d+ passed\b.* in [\d.]+/, fail: /\b[1-9]\d* (failed|errors?)\b.* in [\d.]+/ },
  vitest: { pass: /Tests\s+.*\b\d+ passed/, fail: /Test(s| Files)\s+.*\b[1-9]\d* failed/ },
};
const verdict = (kind, out) =>
  SUMMARY[kind].fail.test(out) ? false : SUMMARY[kind].pass.test(out) ? true : null;

// Files whose logic feeds unified_recommendations/quant_scores directly (see
// .claude/rules/scoring-authority.md). A diff here passing tsc/pytest proves the code
// runs, not that its output is any good -- two separate factor_backtest.py benchmark
// bugs (exit-pricing, --rebalance-1) made dead factors look alive for weeks until a
// manual audit caught them (docs/measurement-history.md). recurring-bugs.md class:
// "unmeasured signal/scoring change merged, caught later by a salvage session".
const SIGNAL_SCORING_SURFACE = [
  /(^|[\\/])unified_ranker\.py$/,
  /(^|[\\/])scoring_engine\.py$/,
  /(^|[\\/])factor_backtest\.py$/,
  /(^|[\\/])multi_factor_scorer\.py$/,
  /(^|[\\/])institutional_quant_engine\.py$/,
  /quantScoringService\.ts$/,
];

const MEASUREMENT_DOCS = [
  /\.claude[\\/]rules[\\/]measurement\.md$/,
  /docs[\\/]measurement-history\.md$/,
];

/** Tool calls in order, each with its result: { at, name, input, done, error, out }. */
function toolCalls(transcript) {
  const calls = [];
  const byId = new Map();
  for (const l of transcript.split('\n')) {
    let content;
    try { content = JSON.parse(l)?.message?.content; } catch { continue; }
    if (!Array.isArray(content)) continue;
    for (const b of content) {
      if (b?.type === 'tool_use') {
        if (byId.has(b.id)) continue; // transcripts repeat a call under its own id, after its result
        const c = { at: calls.length, name: b.name, input: b.input ?? {}, done: false, error: false, out: '' };
        calls.push(c);
        byId.set(b.id, c);
      } else if (b?.type === 'tool_result' && byId.has(b.tool_use_id)) {
        const c = byId.get(b.tool_use_id);
        const text = Array.isArray(b.content) ? b.content.map(x => x?.text ?? '').join('\n') : String(b.content ?? '');
        c.done = true;
        c.error = b.is_error === true; // set on a non-zero exit; absent means success
        c.out = text.replace(/\x1b\[[\d;]*m/g, '');
      }
    }
  }
  return calls;
}

const isShell = c => (c.name === 'Bash' || c.name === 'PowerShell') && typeof c.input.command === 'string';

/** Every finished verification run: { kind, at, ok, narrow, cmd, failedFiles }. */
export function verificationRuns(transcript) {
  const calls = toolCalls(transcript);
  const runs = [];
  for (const c of calls) {
    const kind = isShell(c) ? classify(c.input.command) : null;
    if (!kind || !c.done) continue;
    let out = c.out;
    let ok;
    if (!SUMMARY[kind]) {
      ok = !c.error && !c.input.run_in_background && !/error TS\d+/.test(out);
    } else {
      ok = verdict(kind, out);
      // Output sent to a file or a background task: the verdict is in whatever read it later.
      for (let i = c.at + 1; ok === null && !c.error && i < calls.length; i++) {
        if (isShell(calls[i]) && classify(calls[i].input.command) === kind) break;
        out = calls[i].out;
        ok = verdict(kind, out);
      }
      ok = ok === true && !c.error;
    }
    const failedFiles = ok ? [] : [...new Set(
      [...out.matchAll(/(?:FAILED|ERROR|FAIL)\s[^\n]*?([\w.-]+\.(?:py|test\.\w+|spec\.\w+))/g)].map(m => m[1]))];
    runs.push({ kind, at: c.at, ok, narrow: isNarrow(kind, c.input.command), cmd: c.input.command, failedFiles });
  }
  return runs;
}

/** Kinds that passed at least once in this transcript. */
export const verificationsPassed = transcript =>
  new Set(verificationRuns(transcript).filter(r => r.ok).map(r => r.kind));

/** null when `kind` is verified for code last edited at `since`; otherwise why it is not. */
function unverified(kind, runs, since) {
  const mine = runs.filter(r => r.kind === kind);
  const passes = mine.filter(r => r.ok);
  if (!passes.length) return 'no passing run';
  const fresh = passes.filter(r => r.at >= since);
  if (!fresh.length) return 'the passing run is older than the last edit';
  if (passes.some(r => !r.narrow)) return null;
  const full = mine.filter(r => !r.narrow).pop();
  if (full?.failedFiles.length
    && full.failedFiles.every(f => fresh.some(r => r.at > full.at && (r.cmd.includes(f) || /--lf\b|--last-failed\b/.test(r.cmd))))) return null;
  return 'only part of the suite ran';
}

const EDIT_TOOLS = new Set(['Edit', 'Write', 'MultiEdit', 'NotebookEdit']);

/**
 * File paths THIS session wrote with an edit tool. A call whose result is an error did not
 * write (an Edit can fail on an old_string mismatch).
 */
export function sessionEditedFiles(transcript) {
  return new Set(toolCalls(transcript)
    .filter(c => EDIT_TOOLS.has(c.name) && c.done && !c.error)
    .map(c => c.input.file_path ?? c.input.notebook_path)
    .filter(p => typeof p === 'string' && p));
}

const posix = p => String(p).replace(/\\/g, '/').replace(/^\.\//, '');

/** Of `gitFiles`, the ones a shell command writes to by name. Reading a file is not writing it. */
export function shellWrites(cmd, gitFiles) {
  const inPlace = /\b(?:sed|perl)\b[^|;\n]*\s-[a-zA-Z]*i|\.write_text\(|writeFileSync|\bopen\([^)]*,\s*["'][wa]|\bSet-Content\b|\bOut-File\b/.test(cmd);
  const targets = inPlace
    ? cmd.split(/[\s"'`(),;|&<>=]+/)
    : [
      ...[...cmd.matchAll(/(?:>>?|\btee\b(?:\s+-a)?)\s*["']?([^\s"'|;&<>]+)/g)].map(m => m[1]),
      ...[...cmd.matchAll(/(?:^|[;&|\n])\s*(?:cp|mv)\s+[^;&|\n]*?([^\s"';&|]+)["']?\s*(?=$|[;&|\n])/g)].map(m => m[1]),
    ];
  const named = targets.map(posix).filter(t => /\.\w+$/.test(t));
  return gitFiles.filter(f => named.some(t => t === f || t.endsWith(`/${f}`) || f.endsWith(`/${t}`)));
}

/** gitFile -> position of this session's last write to it. Files it never wrote are absent. */
export function lastEdits(transcript, gitFiles) {
  const last = new Map();
  for (const c of toolCalls(transcript)) {
    const wrote = isShell(c) ? shellWrites(c.input.command, gitFiles)
      : EDIT_TOOLS.has(c.name) && c.done && !c.error
        ? filterToSessionEdits(gitFiles, [c.input.file_path ?? c.input.notebook_path ?? '']) : [];
    for (const f of wrote) last.set(f, c.at);
  }
  return last;
}

const isCode = f => /\.(py|ts|tsx)$/.test(f);
/** A test file by location or name, not any path containing "test" (factor_backtest.py is not one). */
export const isTestFile = f => /(^|\/)(tests?|__tests__)\/|(^|\/)(test_[^/]+|conftest)\.py$|\.(test|spec)\.tsx?$/.test(posix(f));

/** editedPath (absolute, possibly Windows-style, from a tool_use) vs. gitRelPath
 * (repo-relative POSIX, from `git diff --name-only`) -- same file? */
function samePath(editedPath, gitRelPath) {
  const e = String(editedPath).replace(/\\/g, '/').toLowerCase();
  const g = String(gitRelPath).replace(/\\/g, '/').toLowerCase().replace(/^\/+/, '');
  return e === g || e.endsWith('/' + g);
}

/** Of the files `git diff` shows as changed, only the ones this session's own edits touched. */
export function filterToSessionEdits(gitFiles, editedPaths) {
  const edited = [...editedPaths];
  return gitFiles.filter(f => edited.some(ep => samePath(ep, f)));
}

/**
 * null = allow completion; string = the reason to block on.
 * `allChanged` defaults to `changed` for callers that don't distinguish (existing
 * tests); pass the unfiltered git diff separately when checking whether a doc-only
 * file (measurement.md) was also touched, since `changed` excludes non-code files.
 */
export function decide(changed, transcript, allChanged = changed) {
  if (!changed.length) return null;
  const runs = verificationRuns(transcript);
  const edits = lastEdits(transcript, allChanged);
  const lastEdit = match => Math.max(-1, ...[...edits].filter(([f]) => match(f)).map(([, at]) => at));
  const isPy = f => f.endsWith('.py');
  const isTs = f => /\.tsx?$/.test(f);
  const isSurface = f => SIGNAL_SCORING_SURFACE.some(re => re.test(f));

  const missing = [];
  const need = (kind, match, command) => {
    const why = unverified(kind, runs, lastEdit(match));
    if (why) missing.push(`${command}   (${why})`);
  };
  if (changed.some(isPy)) need('pytest', isPy, 'python -m pytest src/server/__tests__/ src/server/tests/ tests/chatbot/');
  if (changed.some(isTs)) {
    need('tsc', isTs, 'npx tsc --noEmit');
    need('vitest', isTs, 'npx vitest run');
  }

  if (changed.some(isSurface) && unverified('backtest', runs, lastEdit(isSurface))) {
    const docsUpdated = allChanged.some(f => MEASUREMENT_DOCS.some(re => re.test(f)));
    if (!docsUpdated) {
      missing.push(
        'python src/server/factor_backtest.py (or update .claude/rules/measurement.md / docs/measurement-history.md with the measured result)'
      );
    }
  }
  if (!missing.length) return null;

  return (
    `${changed.length} code file(s) changed but these never ran to a passing exit after the last edit:\n` +
    missing.map(m => `  ${m}`).join('\n') +
    `\n\nRun them and report the real output. After one full run passes, re-running only the tests a ` +
    `later edit affects is enough. Describing a command is not running it -- this gate ` +
    `reads tool results, not prose. If a failure is pre-existing or unrelated, say so explicitly ` +
    `with evidence (e.g. git diff / a run on the unmodified file) rather than waving it through. ` +
    `If verification is genuinely impossible here (no live DB, no network), state that as a ` +
    `limitation instead of claiming the change is verified.`
  );
}

function main() {
  let raw = '';
  process.stdin.on('data', c => (raw += c));
  process.stdin.on('end', () => {
    let inp;
    try { inp = JSON.parse(raw); } catch { process.exit(0); }
    if (inp.stop_hook_active) process.exit(0); // already blocked once; don't loop

    const cwd = process.env.CLAUDE_PROJECT_DIR || process.cwd();
    const git = (...args) => execFileSync('git', args, { cwd, encoding: 'utf8', maxBuffer: 1 << 28, stdio: ['ignore', 'pipe', 'ignore'] })
      .split('\n').filter(Boolean);
    let uncommitted;
    try {
      uncommitted = [...git('diff', '--name-only', 'HEAD'), ...git('ls-files', '--others', '--exclude-standard')];
    } catch { process.exit(0); } // not a repo / git unavailable — don't block

    // Fail loud, not open: an unreadable transcript means we cannot tell whether
    // anything was verified, or even which of the working tree's changes are this
    // session's own. Silently passing here would disable the gate invisibly.
    let transcript;
    try {
      transcript = readFileSync(inp.transcript_path, 'utf8');
    } catch (e) {
      if (!uncommitted.length) process.exit(0);
      process.stdout.write(JSON.stringify({
        decision: 'block',
        reason:
          `The working tree has ${uncommitted.length} changed file(s) and the verify-gate hook ` +
          `could not read the transcript (${e.code ?? e.message}), so it cannot tell which of them ` +
          `this session touched or whether anything was verified. State which files you changed and ` +
          `which verification commands you ran, with their real output.`,
      }));
      process.exit(0);
    }

    // Committing does not verify anything: include what was committed since this session began.
    const started = transcript.match(/"timestamp":"([^"]+)"/)?.[1];
    const committed = started ? git('log', '--all', `--since=${started}`, '--name-only', '--format=') : [];
    const allChanged = [...new Set([...uncommitted, ...committed])];

    // Scope to files THIS session actually wrote -- see the 2026-08-28 comment at the
    // top of this file. Git alone can't distinguish this session's edits from a
    // concurrent session's work in the shared tree.
    const sessionTouched = [...lastEdits(transcript, allChanged).keys()];
    const changed = sessionTouched.filter(f => isCode(f) && !isTestFile(f));
    if (!changed.length) process.exit(0);

    const reason = decide(changed, transcript, sessionTouched);
    if (!reason) process.exit(0);
    process.stdout.write(JSON.stringify({ decision: 'block', reason }));
  });
}

if (process.argv[1]?.endsWith('verify-gate.mjs')) main();
