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
//
// 2026-12-28, owner: the full Python suite had run 58 times locally in a week (about 15 minutes each, on a
// machine short of memory) while CI runs the same command on every pull request. So for .py the run must now
// name every test file that uses the changed module, or be a full run; an unrelated file still does not count.
// That is only safe if CI does run, so a session must also end with its own files pushed and in a pull
// request. It is asked once per write, so a session can still stop to ask something. Known gap: a file counts
// as pushed when any pushed commit touched it after the write, so another session's commit of it counts too.
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';

const unquoted = cmd => cmd.replace(/"[^"]*"|'[^']*'/g, '""');

// 2026-12-25: matching a mention filed a script that ran vitest, and named 'vitest|pytest' in a process
// filter, as a passing full pytest run. So find where the shell launches a runner: first word of a
// command, after env assignments and launchers. An unknown launcher is not a run; add it here.
const LAUNCHER = /^(if|then|do|else|while|until|time|exec|env|nohup|cross-env|npx|pnpm|yarn|uv|run|timeout|!|\{|\d+[smh]?|-\S+|[\w:$]+=\S*|\$\{?\w+\}?|(\S*[\\/])?(node|python[\d.]*)(\.exe)?)$/;
const RUNNER = /^(?:\S*[\\/])?(?:(vitest)(?:\.mjs|\.cmd)?|(pytest)(?:\.exe)?|(pytest_memory_guard\.py))$/;

/** The command as the shell splits it: heredoc bodies dropped, each quoted string one word. */
const flatten = cmd => cmd
  .replace(/<<-?\s*(['"]?)(\w+)\1([^\n]*)\n[\s\S]*?(?:\n\s*\2\b|$)/g, '$3\n')
  .replace(/[\\`]\r?\n/g, ' ')
  .replace(/(\b(?:ba|z)?sh|\b(?:powershell|pwsh)(?:\.exe)?)((?:\s+-\w+)*)\s+(["'])([\s\S]*?)\3/g, '$1$2;$4;')
  .replace(/"(?:\\"|[^"])*"|'[^']*'/g, q => q.slice(1, -1).replace(/[\s|;&()<>]/g, '_') || '_');

/** Test runners a command really launches: [{ kind, args }]. */
function launches(cmd) {
  const flat = flatten(cmd).replace(/[\d*&]?>>?\s*&?[^\s;|&)]+/g, ' ');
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
let parsed = {};
function toolCalls(transcript) {
  if (parsed.transcript === transcript) return parsed.calls;
  const calls = [];
  const byId = new Map();
  for (const l of transcript.split('\n')) {
    let content, ts;
    try { const o = JSON.parse(l); content = o?.message?.content; ts = Date.parse(o?.timestamp); } catch { continue; }
    if (!Array.isArray(content)) continue;
    for (const b of content) {
      if (b?.type === 'tool_use') {
        if (byId.has(b.id)) continue; // transcripts repeat a call under its own id, after its result
        const c = { at: calls.length, ts, name: b.name, input: b.input ?? {}, done: false, error: false, out: '' };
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
  parsed = { transcript, calls };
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

/** Of `affected`, the test files no passing run at or after `since` ran whole. */
function untested(affected, runs, since) {
  const ran = runs.filter(r => r.kind === 'pytest' && r.ok && r.at >= since);
  if (ran.some(r => !r.narrow)) return [];
  const whole = ran.flatMap(r => launches(r.cmd))
    .filter(({ args }) => !args.some(a => /^(-k|-m|--lf|--last-failed|--deselect|--ignore)/.test(a)))
    .flatMap(({ args }) => args.map(posix));
  return affected.filter(f => !whole.some(a => /\.py$/.test(a) && (a === f || f.endsWith(`/${a}`) || a.endsWith(`/${f}`))));
}

const TEST_ROOTS = ['src/server/__tests__', 'src/server/tests', 'tests/chatbot'];

/** Test file -> source, for the roots CI runs. */
function testSources(cwd) {
  const out = new Map();
  for (const root of TEST_ROOTS) {
    let names;
    try { names = readdirSync(join(cwd, root), { recursive: true }); } catch { continue; }
    for (const n of names.map(posix)) {
      if (/(^|\/)test_[^/]+\.py$/.test(n)) out.set(`${root}/${n}`, readFileSync(join(cwd, root, n), 'utf8'));
    }
  }
  return out;
}

/** Test files that import the module, name its file, or name it in a string (patch, import_module). */
export function affectedTests(file, sources) {
  const m = posix(file).split('/').pop().replace(/\.py$/, '').replace(/\W/g, '\\$&');
  const uses = new RegExp(`^\\s*(?:from|import)\\s[^\\n]*\\b${m}\\b|\\b${m}\\.py\\b|["'](?:[\\w.]+\\.)?${m}(?:\\.[\\w.]+)?["']`, 'm');
  return [...sources].filter(([, src]) => uses.test(src)).map(([f]) => f);
}

/** null when `kind` is verified for code last edited at `since`; otherwise why it is not. */
function unverified(kind, runs, since, affected = null) {
  const mine = runs.filter(r => r.kind === kind);
  const passes = mine.filter(r => r.ok);
  if (affected && !untested(affected, runs, since).length) return null;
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

/** A list or call left open at the end of its line: the rest of its values are on the next ones. */
const spansLines = s => {
  const bare = s.replace(/(["'])(?:\\.|(?!\1).)*\1/g, '');
  return (bare.match(/[[({]/g) ?? []).length > (bare.match(/[\])}]/g) ?? []).length;
};

/** Strings an expression can hold, following variables set in the same command. Null when any part cannot be traced. */
function literals(expr, cmd, seen = []) {
  const out = [];
  const rest = expr.replace(/\b[rb](?=["'])/g, '')
    .replace(/(["'])((?:\\.|(?!\1)[^\\\n])*)\1/g, (_, q, s) => { out.push(s); return ' '; });
  if (/["'`]/.test(rest)) return null;
  for (const [id] of rest.matchAll(/[A-Za-z_]\w*/g)) {
    if (/^(Path|pathlib|str)$/.test(id)) continue;
    // A function's parameter, or one name in a tuple assignment: its value is set somewhere this does not follow.
    if (new RegExp(`\\b(?:def|function|lambda)\\b[^\\n:{]*\\b${id}\\b|\\b${id}\\s*(?:,[\\w\\s,]*)?=>|\\b${id}\\b\\s*,[\\w\\s,]*=(?!=)|,\\s*${id}\\s*=\\s*[^\\n=]*,`).test(cmd)) return null;
    const values = [
      ...cmd.matchAll(new RegExp(`(?<![\\w.])${id}\\s*=(?!=)\\s*([^\\n;]*)`, 'g')),
      ...cmd.matchAll(new RegExp(`\\bfor\\s*\\(?[^\\n:;=]*?\\b${id}\\b[^\\n:;=]*?\\s(?:in|of)\\s+([^\\n]*)`, 'g')),
    ].map(m => seen.includes(id) || spansLines(m[1]) ? null : literals(m[1], cmd, [...seen, id]));
    if (!values.length || values.includes(null)) return null;
    out.push(...values.flat());
  }
  return out.length ? out : null;
}

/** Paths a command writes in place (sed -i, a script's open/write_text/writeFileSync, Set-Content). Null: cannot tell which. */
function inPlaceTargets(cmd) {
  const found = [];
  const shellDocs = [...cmd.matchAll(/\b(?:ba|z)?sh\b[^\n]*<<-?\s*(['"]?)(\w+)\1[^\n]*\n([\s\S]*?)\n\s*\2\b/g)].map(m => m[3]);
  for (const part of [cmd, ...shellDocs].flatMap(c => flatten(c).split(/[|;&\n()]/))) {
    const words = part.trim().split(/\s+/);
    const i = words.findIndex(w => /^(?:\S*[\\/])?(?:sed|perl)$|^(?:Set-Content|Out-File)$/i.test(w));
    const args = words.slice(i + 1);
    if (i < 0 || (/(sed|perl)$/.test(words[i]) && !args.some(w => /^(-[a-zA-Z]*i|--in-place)/.test(w)))) continue;
    if (words.slice(0, i).some(w => /^(xargs|-exec)$/.test(w)) || args.some(w => /\$[\w{(]/.test(w))) return null;
    found.push(...args);
  }
  const exprs = [
    ...[...cmd.matchAll(/\bwriteFileSync\(\s*([^,]*)/g)].map(m => m[1]),
    ...[...cmd.matchAll(/\.write_text\(/g)].map(m => /((?:[\w.]+)?\([^()]*\)|[\w.]+)$/.exec(cmd.slice(0, m.index))?.[1]),
    ...[...cmd.matchAll(/\bopen\(/g)].flatMap(m => {
      const call = cmd.slice(m.index);
      const target = /^open\(((?:[^()]|\([^()]*\))*?),\s*(?:mode\s*=\s*)?["'][wa]/.exec(call);
      return target ? [target[1]] : /^open\([^)]*,\s*["'][wa]/.test(call) ? [undefined] : [];
    }),
  ];
  // Written under one name, then moved to another.
  if (exprs.length && /\bos\.(?:replace|rename)\(|\bshutil\.|\b(?:rename|copyFile)Sync\(/.test(cmd)) return null;
  for (const e of exprs) {
    const paths = e === undefined ? null : literals(e, cmd);
    if (!paths) return null;
    found.push(...paths);
  }
  return found;
}

/**
 * Of `gitFiles`, the ones a shell command writes to by name. Reading or naming a file is not writing it.
 * When a write's target cannot be traced (an argument, a file list), every file the command names counts.
 */
export function shellWrites(cmd, gitFiles) {
  const targets = [
    ...inPlaceTargets(cmd) ?? cmd.split(/[\s"'`(),;|&<>=]+/),
    ...[...cmd.matchAll(/(?:>>?|\btee\b(?:\s+-a)?)\s*["']?([^\s"'|;&<>]+)/g)].map(m => m[1]),
    ...[...cmd.matchAll(/(?:^|[;&|\n])\s*(?:cp|mv)\s+[^;&|\n]*?([^\s"';&|]+)["']?\s*(?=$|[;&|\n])/g)].map(m => m[1]),
  ];
  const named = targets.map(posix).filter(t => /\.\w+$/.test(t));
  return gitFiles.filter(f => named.some(t => t === f || t.endsWith(`/${f}`) || f.endsWith(`/${t}`)));
}

/** gitFile -> position (or `pick`) of this session's last write to it. Files it never wrote are absent. */
export function lastEdits(transcript, gitFiles, pick = c => c.at) {
  const last = new Map();
  for (const c of toolCalls(transcript)) {
    const wrote = isShell(c) ? shellWrites(c.input.command, gitFiles)
      : EDIT_TOOLS.has(c.name) && c.done && !c.error
        ? filterToSessionEdits(gitFiles, [c.input.file_path ?? c.input.notebook_path ?? '']) : [];
    for (const f of wrote) last.set(f, pick(c));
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
 * `affected`: the test files that use the changed modules; null means unknown, so a full run is needed.
 */
export function decide(changed, transcript, allChanged = changed, affected = null) {
  if (!changed.length) return null;
  const runs = verificationRuns(transcript);
  const edits = lastEdits(transcript, allChanged);
  const lastEdit = match => Math.max(-1, ...[...edits].filter(([f]) => match(f)).map(([, at]) => at));
  const isPy = f => f.endsWith('.py');
  const isTs = f => /\.tsx?$/.test(f);
  const isSurface = f => SIGNAL_SCORING_SURFACE.some(re => re.test(f));

  const missing = [];
  const need = (kind, match, command, tests) => {
    const why = unverified(kind, runs, lastEdit(match), tests);
    if (why) missing.push(`${command}   (${why})`);
  };
  if (changed.some(isPy)) {
    const targets = affected ? untested(affected, runs, lastEdit(isPy)).join(' ') : 'src/server/__tests__/ src/server/tests/ tests/chatbot/';
    need('pytest', isPy, `python -m pytest ${targets}`, affected);
  }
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
    `\n\nRun them and report the real output (set PGTEST_DB first). For .py the files named above are ` +
    `enough: CI runs the full suite on the pull request. Describing a command is not running it -- this gate ` +
    `reads tool results, not prose. If a failure is pre-existing or unrelated, say so explicitly ` +
    `with evidence (e.g. git diff / a run on the unmodified file) rather than waving it through. ` +
    `If verification is genuinely impossible here (no live DB, no network), state that as a ` +
    `limitation instead of claiming the change is verified.`
  );
}

export const SHIP_MARK = 'These files you wrote are not in a pull request or on main yet:';

/**
 * file -> origin branches that hold its current content. A commit date alone is not enough: reverting a fix to
 * prove its test fails, then restoring it, leaves the last write later than the commit that shipped it.
 */
function branchesHolding(files, cwd) {
  const git = (args, input) => execFileSync('git', args, { cwd, input, encoding: 'utf8', maxBuffer: 1 << 28, stdio: ['pipe', 'pipe', 'ignore'] }).split('\n').filter(Boolean);
  const here = files.filter(f => existsSync(join(cwd, f)));
  const refs = git(['for-each-ref', '--format=%(refname)', 'refs/remotes/origin']);
  const held = new Map(files.map(f => [f, here.includes(f) ? [] : ['main']])); // a deleted scratch file has nothing to push
  if (!here.length || !refs.length) return held;
  const blobs = git(['hash-object', '--stdin-paths'], here.join('\n'));
  const found = git(['cat-file', '--batch-check=%(objectname)'], refs.flatMap(r => here.map(f => `${r}:${f}`)).join('\n'));
  refs.forEach((r, i) => here.forEach((f, j) => {
    if (found[i * here.length + j] === blobs[j]) held.get(f).push(r.replace('refs/remotes/origin/', ''));
  }));
  return held;
}

/** Of this session's writes (file -> ms), the ones neither held by a pushed branch nor in a commit pushed since. */
export function unshipped(edits, git, hasPr, held = new Map()) {
  if (!edits.size) return [];
  const inPr = names => names.includes('main') || names.some(hasPr);
  const since = Math.floor(Math.min(...edits.values()) / 1000);
  const commits = [];
  for (const l of git('log', '--remotes=origin', '--full-history', `--since=${since}`, '--name-only', '--format=@%H %ct')) {
    const head = /^@(\w+) (\d+)$/.exec(l);
    if (head) commits.push({ sha: head[1], ct: Number(head[2]), files: new Set() });
    else commits.at(-1)?.files.add(l);
  }
  const noPr = new Map();
  const prMissing = sha => {
    if (!noPr.has(sha)) {
      const branches = git('branch', '-r', '--contains', sha, '--format=%(refname:short)');
      const names = branches.map(b => b.replace(/^origin\//, ''));
      noPr.set(sha, inPr(names) ? null : names[0]);
    }
    return noPr.get(sha);
  };
  return [...edits].flatMap(([file, ms]) => {
    if (held.get(file)?.length && inPr(held.get(file))) return [];
    const mine = commits.filter(c => c.ct >= Math.floor(ms / 1000) && c.files.has(file));
    if (!mine.length) return [{ file, why: 'not pushed' }];
    const branch = prMissing(mine[0].sha);
    return branch ? [{ file, why: `pushed to ${branch}, which has no pull request` }] : [];
  });
}

/** When the ship question was last put to this session for each file, from the hook feedback in the transcript. */
function shipAsked(transcript) {
  const asked = [];
  for (const l of transcript.split('\n')) {
    if (!l.includes('Stop hook feedback:') || !l.includes(SHIP_MARK)) continue;
    let o;
    try { o = JSON.parse(l); } catch { continue; }
    if (o.type === 'user' && o.isMeta) asked.push({ ms: Date.parse(o.timestamp), text: JSON.stringify(o.message) });
  }
  return (file, ms) => asked.some(a => a.ms >= ms && a.text.includes(`  ${file}   (`));
}

function shipReason(transcript, touched, git, cwd) {
  if (!git('remote').includes('origin')) return null;
  const started = Date.parse(transcript.match(/"timestamp":"([^"]+)"/)?.[1]) || 0;
  const asked = shipAsked(transcript);
  const edits = new Map([...lastEdits(transcript, touched, c => c.ts || started)].filter(([f, ms]) => !asked(f, ms)));
  let heads;
  const hasPr = branch => {
    try {
      heads ??= new Set(JSON.parse(execFileSync('gh', ['pr', 'list', '--state', 'all', '--limit', '300', '--json', 'headRefName'],
        { cwd, encoding: 'utf8', timeout: 8000, stdio: ['ignore', 'pipe', 'ignore'] })).map(p => p.headRefName));
    } catch { heads = { has: () => true }; } // gh missing, offline or refused: not evidence of a missing pull request
    return heads.has(branch);
  };
  const left = unshipped(edits, git, hasPr, branchesHolding([...edits.keys()], cwd));
  if (!left.length) return null;
  return `${SHIP_MARK}\n${left.map(({ file, why }) => `  ${file}   (${why})`).join('\n')}\n\n` +
    `If the work is finished: commit your own hunks by explicit path, push a branch and open a pull request ` +
    `(the ship-to-main skill). Do not merge or restart anything unless the owner asked. If you are stopping to ask ` +
    `the owner something, the owner said not to commit, or a file should stay out (this repository is public), ` +
    `say that in one line and stop. This is asked once per write.`;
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
    if (!sessionTouched.length) process.exit(0);
    const changed = sessionTouched.filter(f => isCode(f) && !isTestFile(f));

    const py = changed.filter(f => f.endsWith('.py'));
    const sources = py.length ? testSources(cwd) : new Map();
    const tests = new Map(py.map(f => [f, affectedTests(f, sources)]));
    const affected = [...new Set([...tests.values()].flat())];
    const none = py.filter(f => f.startsWith('src/') && !tests.get(f).length);

    const reason = [decide(changed, transcript, sessionTouched, affected), shipReason(transcript, sessionTouched, git, cwd)]
      .filter(Boolean).join('\n\n');
    const out = {
      ...(reason && { decision: 'block', reason }),
      ...(none.length && { systemMessage: `verify-gate: no test uses ${none.join(', ')}. Nothing checks it, here or in CI.` }),
    };
    if (Object.keys(out).length) process.stdout.write(JSON.stringify(out));
  });
}

if (process.argv[1]?.endsWith('verify-gate.mjs')) main();
