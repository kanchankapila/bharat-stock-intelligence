// Negative-controlled tests for verify-gate.mjs, the Stop hook that blocks "done" claims
// when nothing was actually run. Picked up by `npx vitest run` like any other suite, so the
// gate is itself gated -- relying on someone remembering to run it by hand is the exact
// failure mode this hook exists to prevent.
import { afterAll, describe, it, expect } from 'vitest';
import { execFileSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import {
  decide, classify, isNarrow, isTestFile, shellWrites, verificationRuns, verificationsPassed, sessionEditedFiles, filterToSessionEdits,
  affectedTests, unshipped, SHIP_MARK,
} from './verify-gate.mjs';

const line = o => JSON.stringify(o);
const use = (id, command, name = 'Bash') =>
  line({ message: { role: 'assistant', content: [{ type: 'tool_use', id, name, input: { command } }] } });
const GREEN = 'Test Files  3 passed (3)\n     Tests  9 passed (9)\n9 passed in 1.02s';
const result = (id, is_error, content = is_error ? 'boom' : GREEN) =>
  line({ message: { role: 'user', content: [{ type: 'tool_result', tool_use_id: id, is_error, content }] } });
const text = t => line({ message: { role: 'assistant', content: [{ type: 'text', text: t }] } });

const PY = ['src/server/some_fetcher.py'];
const TS = ['src/server/router.ts'];
const RANKER = ['unified_ranker.py'];

describe('verify-gate', () => {
  it('NEGATIVE CONTROL: prose claiming a test ran does not satisfy the gate', () => {
    // The implementation this replaced regexed the transcript for /pytest/ and passed this.
    expect(decide(PY, text('I ran pytest and npx tsc --noEmit, everything passes.')))
      .toMatch(/never ran to a passing exit/);
  });

  it('a real, passing run satisfies it', () => {
    expect(decide(PY, [use('a', 'python -m pytest src/server/tests/ -q'), result('a', false)].join('\n')))
      .toBeNull();
  });

  it('a run that exited non-zero does not', () => {
    expect(decide(PY, [use('b', 'python -m pytest -q'), result('b', true)].join('\n'))).toMatch(/pytest/);
  });

  it('a tool_use with no result yet does not count', () => {
    expect(decide(PY, use('c', 'python -m pytest -q'))).toMatch(/pytest/);
  });

  it('.ts changes need both tsc and vitest, and only the missing one is named', () => {
    const tscOnly = [use('d', 'npx tsc --noEmit'), result('d', false)].join('\n');
    const r = decide(TS, tscOnly);
    expect(r).toMatch(/vitest/);
    expect(r).not.toMatch(/tsc --noEmit/);
    expect(decide(TS, [tscOnly, use('e', 'npx vitest run'), result('e', false)].join('\n'))).toBeNull();
  });

  it('never blocks when no code changed', () => {
    expect(decide([], '')).toBeNull();
  });

  it('skips malformed transcript lines rather than throwing', () => {
    expect(decide(PY, ['not json', '', use('f', 'pytest'), result('f', false)].join('\n'))).toBeNull();
  });

  it('does not count --collect-only as a verification run', () => {
    expect(classify('pytest --collect-only -q')).toBeNull();
    expect(classify('npm run lint')).toBe('tsc');
  });

  it('counts PowerShell but not a non-shell tool whose input merely contains the word', () => {
    expect(verificationsPassed([use('g', 'python -m pytest -q', 'PowerShell'), result('g', false)].join('\n')).has('pytest')).toBe(true);
    expect(verificationsPassed([use('h', 'pytest', 'Read'), result('h', false)].join('\n')).size).toBe(0);
  });

  // NEGATIVE CONTROL for the signal/scoring-surface requirement below: a green pytest
  // run on unified_ranker.py alone -- the exact shape that let two dead factors read as
  // alive for weeks (docs/measurement-history.md) -- must still block without evidence.
  it('NEGATIVE CONTROL: touching unified_ranker.py with only a passing pytest run still blocks', () => {
    const greenPytest = [use('i', 'python -m pytest src/server/tests/ -q'), result('i', false)].join('\n');
    expect(decide(RANKER, greenPytest)).toMatch(/factor_backtest\.py/);
  });

  it('a factor_backtest.py run satisfies the signal-surface requirement', () => {
    const both = [
      use('j', 'python -m pytest src/server/tests/ -q'), result('j', false),
      use('k', 'python src/server/factor_backtest.py --rebalance 21'), result('k', false),
    ].join('\n');
    expect(decide(RANKER, both)).toBeNull();
  });

  it('updating measurement.md/measurement-history.md also satisfies it, via allChanged', () => {
    const greenPytest = [use('l', 'python -m pytest src/server/tests/ -q'), result('l', false)].join('\n');
    const allChanged = [...RANKER, '.claude/rules/measurement.md'];
    expect(decide(RANKER, greenPytest, allChanged)).toBeNull();
    // the doc edit alone, not present in `changed`/`allChanged` at all, does not count
    expect(decide(RANKER, greenPytest, RANKER)).toMatch(/factor_backtest\.py/);
  });

  it('non-signal-surface .py files never trigger the backtest requirement', () => {
    const greenPytest = [use('m', 'python -m pytest src/server/tests/ -q'), result('m', false)].join('\n');
    expect(decide(PY, greenPytest)).toBeNull();
  });
});

// A concurrent session can leave the shared working tree dirty before this session's
// first tool call (recurring-bugs.md's "Concurrent Session Hazards"). `git diff` can't
// tell that apart from this session's own edits; sessionEditedFiles/filterToSessionEdits
// exist so main() can. See the 2026-08-28 comment at the top of verify-gate.mjs.
describe('session-scoped edits (concurrent dirty tree)', () => {
  const editUse = (id, path, name = 'Edit') =>
    line({ message: { role: 'assistant', content: [{ type: 'tool_use', id, name, input: { file_path: path } }] } });

  it('sessionEditedFiles only counts Edit/Write calls whose tool_result is not an error', () => {
    const t = [
      editUse('a', 'D:\\repo\\src\\server\\foo.py'), result('a', false),
      editUse('b', 'D:\\repo\\src\\server\\bar.py'), result('b', true), // failed edit, e.g. old_string mismatch
    ].join('\n');
    const edited = sessionEditedFiles(t);
    expect(edited.has('D:\\repo\\src\\server\\foo.py')).toBe(true);
    expect(edited.has('D:\\repo\\src\\server\\bar.py')).toBe(false);
  });

  it('a non-edit tool_use (e.g. Read, Bash) is never counted as an edit', () => {
    const t = use('c', 'cat src/server/foo.py', 'Bash');
    expect(sessionEditedFiles(t).size).toBe(0);
  });

  it('filterToSessionEdits matches an absolute Windows path against a git-relative posix path', () => {
    const edited = new Set(['D:\\repo\\src\\server\\foo.py']);
    expect(filterToSessionEdits(['src/server/foo.py', 'src/server/other.py'], edited))
      .toEqual(['src/server/foo.py']);
  });

  it('NEGATIVE CONTROL: a file dirty in the working tree but never touched by this session does not match', () => {
    const edited = sessionEditedFiles(''); // this session edited nothing
    expect(filterToSessionEdits(['src/server/some_other_sessions_file.py'], edited)).toEqual([]);
  });

  it('end-to-end: decide() only sees files this session actually edited, not the whole dirty tree', () => {
    // Session read-only reviews the repo, runs no verification -- matches this
    // conversation's own false-positive block before the fix.
    const readOnlyTranscript = use('d', 'ls src/server', 'Bash');
    const edited = sessionEditedFiles(readOnlyTranscript);
    const preexistingDirty = ['src/server/unrelated_a.py', 'src/server/unrelated_b.ts'];
    const sessionTouched = filterToSessionEdits(preexistingDirty, edited);
    const changed = sessionTouched.filter(f => /\.(py|ts|tsx)$/.test(f));
    expect(changed).toEqual([]); // nothing for decide() to demand verification for
  });
});

// AF-20261222-17: each case below passed the gate before 2026-12-22.
describe('a run counts only when it shows a pass, after the last edit, on the whole suite', () => {
  const FULL = 'python -m pytest src/server/__tests__/ src/server/tests/ tests/chatbot/ -q';
  const ONE = 'python -m pytest src/server/tests/test_some_fetcher.py -q';
  const edit = (id, path = '/repo/src/server/some_fetcher.py') =>
    [line({ message: { content: [{ type: 'tool_use', id, name: 'Edit', input: { file_path: path } }] } }), result(id, false, 'ok')].join('\n');
  const run = (id, cmd, out = GREEN, is_error = false) => [use(id, cmd), result(id, is_error, out)].join('\n');
  const verdict = (...parts) => decide(PY, parts.join('\n'));

  it('rejects a run older than the last edit, and accepts a targeted re-run after a full pass', () => {
    expect(verdict(edit('a'), run('b', FULL))).toBeNull();
    expect(verdict(run('a', FULL), edit('b'))).toMatch(/older than the last edit/);
    expect(verdict(edit('a'), run('b', FULL), edit('c'), run('d', ONE))).toBeNull();
  });

  it('rejects a single test file on its own', () => {
    expect(verdict(edit('a'), run('b', ONE))).toMatch(/only part of the suite/);
  });

  it('accepts a red full run once every file it listed has passed, and not before', () => {
    const red = run('b', FULL, 'FAILED src/server/tests/test_x.py::test_a - boom\nFAILED src/server/tests/test_y.py::test_b\n2 failed, 90 passed in 9.1s', true);
    const x = run('c', 'python -m pytest src/server/tests/test_x.py');
    expect(verdict(edit('a'), red, x)).toMatch(/only part of the suite/);
    expect(verdict(edit('a'), red, x, run('d', 'python -m pytest src/server/tests/test_y.py'))).toBeNull();
    expect(verdict(edit('a'), red, run('c', 'python -m pytest --lf'))).toBeNull();
  });

  it('reads the summary, not the exit status, of a run piped into tail', () => {
    expect(verdict(edit('a'), run('b', `${FULL} | tail -3`, '1 failed, 90 passed in 9.1s'))).toMatch(/no passing run/);
    expect(verdict(edit('a'), run('b', `${FULL} | tail -3`, '91 passed, 3 warnings in 9.1s'))).toBeNull();
  });

  it('does not count a command that only names the tool', () => {
    for (const cmd of ['git commit -m "pytest passes"', 'grep -rn pytest docs', 'python -m pytest --help']) {
      expect(verdict(edit('a'), run('b', cmd, 'some output')), cmd).toMatch(/no passing run/);
    }
    expect(classify('git commit -m "npx tsc --noEmit is clean"')).toBeNull();
    expect(classify('python src/server/factor_backtest.py --help')).toBeNull();
  });

  it('takes a background or redirected run from whatever read its output later', () => {
    const launched = run('b', `${FULL} > /tmp/out.log 2>&1`, 'Command running in background with ID: x');
    expect(verdict(edit('a'), launched)).toMatch(/no passing run/);
    expect(verdict(edit('a'), launched, run('c', 'tail -2 /tmp/out.log', '91 passed in 200.4s'))).toBeNull();
    expect(verdict(edit('a'), launched, run('c', 'tail -2 /tmp/out.log', '1 failed, 90 passed in 200.4s'))).toMatch(/no passing run/);
  });

  // AF-20261226-05: transcripts repeat a call under its own id after its result, sometimes with a `cd` added.
  it('counts a call the transcript recorded twice once', () => {
    const launch = `${FULL} > /tmp/out.log 2>&1`;
    const launched = run('b', launch, 'Command running in background with ID: x');
    const repeated = use('b', `cd /repo && ${launch}`);
    const read = out => run('c', 'tail -2 /tmp/out.log', out);
    expect(verificationRuns([launched, repeated, read('91 passed in 200.4s')].join('\n')).map(r => r.ok)).toEqual([true]);
    expect(verdict(edit('a'), launched, repeated, read('91 passed in 200.4s'))).toBeNull();
    expect(verdict(edit('a'), launched, repeated, read('1 failed, 90 passed in 200.4s'))).toMatch(/no passing run/);
  });

  it('does not take a repeated record of an old pass for a run after the edit', () => {
    const passed = run('d', FULL);
    expect(verdict(passed, edit('a'), passed)).toMatch(/older than the last edit/);
  });

  it('reads coloured vitest output and a red tsc piped into head', () => {
    const runs = verificationRuns([
      run('a', 'npx vitest run', '\x1b[2m      Tests \x1b[22m \x1b[1m\x1b[31m1 failed\x1b[39m\x1b[22m | \x1b[32m8 passed\x1b[39m (9)'),
      run('b', 'npx vitest run', '\x1b[2m      Tests \x1b[22m \x1b[1m\x1b[32m9 passed\x1b[39m\x1b[22m (9)'),
      run('c', 'npx tsc --noEmit | head', 'src/a.ts(1,1): error TS2322: no'),
    ].join('\n'));
    expect(runs.map(r => r.ok)).toEqual([false, true, false]);
  });

  it('tells a full run from a partial one', () => {
    expect(['npx vitest run', 'npm test', 'npx vitest run --project unit 2>&1 | tail'].map(c => isNarrow('vitest', c))).toEqual([false, false, false]);
    expect(['npx vitest run src/a.test.ts', 'npx vitest run -t foo', 'npm test -- scripts'].map(c => isNarrow('vitest', c))).toEqual([true, true, true]);
    expect([FULL, `${FULL} | tee out.py`, ONE, 'pytest -k foo'].map(c => isNarrow('pytest', c))).toEqual([false, false, true, true]);
  });

  // 2026-12-25: a script that waited on other suites, then ran vitest, was filed as a passing full pytest run.
  it('reads the runner the shell launches, not a mention of one', () => {
    const wait = [
      "n=$(powershell -NoProfile -Command \"@(ps | ? { \\$_.CommandLine -match 'vitest|pytest' }).Count\")",
      '[ "$n" = 0 ] || exit 4',
      'PGTEST_DB=x npx vitest run > "C:/tmp/vitest.log" 2>&1; rc=$?',
      'echo "vitest exit $rc"; grep -aE "Tests " C:/tmp/vitest.log; exit $rc',
    ].join('\n');
    expect(classify(wait)).toBe('vitest');
    expect(isNarrow('vitest', wait)).toBe(false);
    expect(verdict(edit('a'), run('b', wait, 'started'), run('c', 'gh run view 1 --log', '5297 passed, 317 skipped in 486.29s'))).toMatch(/no passing run/);
    for (const cmd of ['grep -rn pytest docs', 'cat vitest.log', "ps | grep 'vitest|pytest'", 'pip install pytest', 'echo running pytest',
      "cat > t.py <<'EOF'\nimport pytest\npytest\nEOF", '# npx vitest run']) expect(classify(cmd), cmd).toBeNull();
  });

  it('cannot be told a partial run was full by a later mention or a line break', () => {
    expect(['npx vitest run a.test.ts; echo "npx vitest run"', 'npx vitest run \\\n  a.test.ts', 'npx vitest run "a.test.ts"', 'npx vitest run; npx vitest run a.test.ts',
      'npx vitest run --config vitest.terminal.config.ts', 'npx vitest run --config=other.ts']
      .map(c => isNarrow('vitest', c))).toEqual([true, true, true, true, true, true]);
    expect(['python -m pytest a.py; echo "pytest src"', 'python -m pytest \\\n  tests/a.py', 'python -m pytest -k "a or b"', 'python -m pytest -q $(cat files.txt)']
      .map(c => isNarrow('pytest', c))).toEqual([true, true, true, true]);
  });

  it('recognises the ways this repo launches the suites', () => {
    for (const cmd of ['$PY -m pytest src', 'A=1 B=2 timeout 590 backend-python/venv/Scripts/python.exe -m pytest src -q', '& "C:/a b/python.exe" -m pytest src',
      'cd x && (python -m pytest src)', 'out=$(pytest src)', 'if python -m pytest src; then echo ok; fi', 'python scripts/pytest_memory_guard.py']) {
      expect([classify(cmd), isNarrow('pytest', cmd)], cmd).toEqual(['pytest', false]);
    }
    for (const cmd of ['npx --no-install vitest run', 'node node_modules/vitest/vitest.mjs run', "$env:PGTEST_DB='x'; npx vitest run", 'npm run test', 'bash -c "npx vitest run"', 'npx vitest run 2>&1 > vitest.log']) {
      expect([classify(cmd), isNarrow('vitest', cmd)], cmd).toEqual(['vitest', false]);
    }
  });
});

// 2026-12-28, owner: the full suite was run locally 58 times in a week while CI runs the same command on every PR.
describe('pytest: the test files that use the changed module are enough', () => {
  const T = ['src/server/tests/test_some_fetcher.py', 'src/server/__tests__/test_uses_it.py'];
  const edit = (id, path = '/repo/src/server/some_fetcher.py') =>
    [line({ message: { content: [{ type: 'tool_use', id, name: 'Edit', input: { file_path: path } }] } }), result(id, false, 'ok')].join('\n');
  const run = (id, cmd, out = GREEN, is_error = false) => [use(id, cmd), result(id, is_error, out)].join('\n');
  const verdict = (affected, ...parts) => decide(PY, parts.join('\n'), PY, affected);

  it('accepts them in one run or several, by full path or after a cd', () => {
    expect(verdict(T, edit('a'), run('b', `python -m pytest ${T.join(' ')} -q`))).toBeNull();
    expect(verdict(T, edit('a'), run('b', `python -m pytest ${T[0]}`), run('c', 'cd src/server && python -m pytest __tests__/test_uses_it.py'))).toBeNull();
    expect(verdict(T, edit('a'), run('b', 'python -m pytest src/server/__tests__/ src/server/tests/ tests/chatbot/'))).toBeNull();
  });

  it('NEGATIVE CONTROL: rejects an unrelated file, part of a file, a red run and a run before the edit', () => {
    expect(verdict(T, edit('a'), run('b', 'python -m pytest src/server/tests/test_other.py'))).toMatch(/test_some_fetcher\.py/);
    expect(verdict(T, edit('a'), run('b', `python -m pytest ${T.join(' ')} -k one`))).not.toBeNull();
    expect(verdict(T, edit('a'), run('b', `python -m pytest ${T[0]}::test_a ${T[1]}`))).not.toBeNull();
    expect(verdict(T, edit('a'), run('b', `python -m pytest ${T.join(' ')}`, '1 failed, 9 passed in 1.0s', true))).not.toBeNull();
    expect(verdict(T, run('b', `python -m pytest ${T.join(' ')}`), edit('a'))).not.toBeNull();
  });

  it('asks for the missing files only, never for the whole suite', () => {
    const r = verdict(T, edit('a'), run('b', `python -m pytest ${T[0]}`));
    expect(r).toContain(`python -m pytest ${T[1]}`);
    expect(r).not.toContain(T[0]);
    expect(r).not.toContain('tests/chatbot/');
  });

  it('does not demand a run when no test uses the module', () => {
    expect(verdict([], edit('a'))).toBeNull();
  });

  it('finds the tests that import, patch or name a module, and not a mere word', () => {
    const sources = new Map([
      ['a.py', 'from src.server.returns import x'], ['b.py', '    import returns as r'], ['c.py', "with patch('returns.get'):"],
      ['d.py', "p = join(d, 'returns.py')"], ['e.py', 'x = 1  # returns nothing'], ['f.py', 'import returns_v2'], ['g.py', "importlib.import_module('returns')"],
    ]);
    expect(affectedTests('src/server/returns.py', sources)).toEqual(['a.py', 'b.py', 'c.py', 'd.py', 'g.py']);
  });
});

describe('a session ends with its own files pushed, in a pull request', () => {
  const log = (...commits) => commits.map(([sha, ct, ...files]) => `@${sha} ${ct}\n\n${files.join('\n')}`).join('\n');
  const git = (logOut, branches = 'origin/claude/x') => (...a) => (a[0] === 'branch' ? branches : logOut).split('\n').filter(Boolean);
  const at = s => new Map([['docs/a.md', s * 1000]]);

  it('counts a pushed commit made after the write, and not an older one or another file', () => {
    expect(unshipped(at(100), git(log(['s1', 101, 'docs/a.md'])), () => true)).toEqual([]);
    expect(unshipped(at(100), git(log(['s1', 99, 'docs/a.md'])), () => true)).toEqual([{ file: 'docs/a.md', why: 'not pushed' }]);
    expect(unshipped(at(100), git(log(['s1', 101, 'docs/b.md'])), () => true)).toEqual([{ file: 'docs/a.md', why: 'not pushed' }]);
  });

  it('wants a pull request for a branch, since CI does not run without one, but not for main', () => {
    const pushed = log(['s1', 101, 'docs/a.md']);
    expect(unshipped(at(100), git(pushed), () => false)).toEqual([{ file: 'docs/a.md', why: 'pushed to claude/x, which has no pull request' }]);
    expect(unshipped(at(100), git(pushed, 'origin\norigin/main\norigin/claude/x'), () => false)).toEqual([]);
  });
});

describe('which files a session changed', () => {
  const FILES = ['src/server/a.py', 'src/server/b.ts'];

  it('sees shell writes, by full path or after a cd', () => {
    for (const cmd of [
      "sed -i 's/1/2/' src/server/a.py",
      'cd src/server && sed -E -i s/1/2/ a.py',
      "cat > src/server/a.py <<'E'\nx = 1\nE",
      'echo x | tee -a src/server/a.py',
      'cp /tmp/new.py src/server/a.py',
      "python - <<'E'\np='src/server/a.py'\nopen(p, 'w').write('x')\nE",
      "Set-Content -Path src\\server\\a.py -Value x",
    ]) expect(shellWrites(cmd, FILES), cmd).toEqual(['src/server/a.py']);
  });

  it('NEGATIVE CONTROL: reading, copying from, or testing a file is not writing it', () => {
    for (const cmd of [
      'cat src/server/a.py', 'grep -n x src/server/a.py > /tmp/out.txt', 'cp src/server/a.py /tmp/a.bak',
      "sed -n '1,9p' src/server/a.py", 'python -m pytest src/server/a.py 2>&1 | tail', 'git add src/server/a.py',
    ]) expect(shellWrites(cmd, FILES), cmd).toEqual([]);
  });

  // 2026-12-29: a session was told eight times to test and push files that two other sessions had edited. Its own
  // commands only named them: a write call anywhere in a command made every file it mentioned count as written.
  it('NEGATIVE CONTROL: naming a file beside a write to another file is not writing it', () => {
    for (const cmd of [
      "python - <<'E'\np='docs/x.md'\nt=open(p).read()\nt=t.replace('A', 'see src/server/a.py')\nopen(p,'w').write(t)\nE",
      "node -e 'for (const c of calls) if (/unified|a\\.py/.test(c) && /(write_text|writeFileSync|sed -i|open\\([^)]*w)/.test(c)) console.log(c)'; ls src/server/a.py",
      'node -e \'if (["a.py", "b.ts"].some(k => s.includes(k)) && /write|sed -i|open\\(/.test(s)) n++\'',
      "sed -i 's/1/2/' docs/x.md && git log -1 -- src/server/a.py",
      "git diff src/server/a.py; node -e 'fs.writeFileSync(\"docs/x.md\", t)'",
      "Get-Content src/server/a.py | Set-Content docs/x.md",
    ]) expect(shellWrites(cmd, FILES), cmd).toEqual([]);
  });

  it('still sees a write whose target is built from variables, a loop or an argument', () => {
    for (const cmd of [
      "python - <<'E'\nR='D:/repo/'\np='src/server/a.py'\nopen(R+p, 'w').write('x')\nE",
      "python - <<'E'\nfor p in ['docs/x.md', 'src/server/a.py']:\n    open(p, 'w').write('x')\nE",
      "python - <<'E'\nfor p in [\n  'src/server/a.py',\n]:\n    open(p, 'w').write('x')\nE",
      "python - <<'E'\nd='src/server'\nn='a.py'\np=d+'/'+n\nopen(p, 'w').write('x')\nE",
      "python - src/server/a.py <<'E'\nimport sys\np=sys.argv[1]\nopen(p, 'w').write('x')\nE",
      "python - <<'E'\nfrom pathlib import Path\nPath('src/server/a.py').write_text('x')\nE",
      "python - <<'E'\nfrom pathlib import Path\np = Path('src') / 'server/a.py'\np.write_text('x')\nE",
      "node -e 'const p=\"src/server/a.py\";fs.writeFileSync(p, t)'",
      "for f in src/server/a.py docs/x.md; do sed -i s/1/2/ $f; done",
      "grep -l x src/server/a.py | xargs sed -i s/1/2/",
      "sed -i -e 's/a;b|c/d/' \"src/server/a.py\"",
      "bash -c \"sed -i s/1/2/ src/server/a.py\"",
      "perl -pi -e 's/1/2/' src/server/a.py",
      "$p = 'src/server/a.py'; (Get-Content $p) -replace 'x','y' | Set-Content $p",
      "sed -i s/1/2/ docs/x.md; echo done > src/server/a.py",
    ]) expect(shellWrites(cmd, FILES), cmd).toEqual(['src/server/a.py']);
  });

  it('NEGATIVE CONTROL: a target the hook cannot follow counts every file named, never none', () => {
    const files = ['src/server/a.py', 'src/server/b.py'];
    for (const script of [
      "def wr(p,s): open(p,'w').write(s)\np='src/server/b.py'\nwr(p,'x')\nwr('src/server/a.py','y')",
      "for p,o in [('src/server/b.py','x'),\n            ('src/server/a.py','y')]:\n  open(p,'w').write(o)",
      "fs=['src/server/b.py',\n 'src/server/a.py']\nfor p in fs:\n  open(p,'w').write('')",
      "p='src/server/b.py'\nopen(p,'w').write('')\np,o='src/server/a.py','y'\nopen(p,'w').write(o)",
      "t='x.tmp'\nopen(t,'w').write('')\nos.replace(t,'src/server/a.py')",
    ]) expect(shellWrites(`python - <<'E'\n${script}\nE`, files), script).toContain('src/server/a.py');
  });

  it('exempts test files only, not every path containing "test"', () => {
    expect(['src/server/tests/test_a.py', 'src/server/__tests__/a.test.ts', 'src/x.test.tsx', 'src/server/conftest.py'].every(isTestFile)).toBe(true);
    expect(['src/server/factor_backtest.py', 'src/server/forward_test_report.py', 'src/server/backtestRunner.ts'].some(isTestFile)).toBe(false);
  });
});

// An exported GIT_DIR or GIT_WORK_TREE sends these commits to the caller's repository (AF-20270101-02).
const ownRepo = Object.fromEntries(Object.entries(process.env).filter(([k]) => !k.startsWith('GIT_')));

describe('the hook as Claude Code runs it, in a real repository', { timeout: 30_000 }, () => {
  const HOOK = resolve('.claude/hooks/verify-gate.mjs');
  const FILE = 'src/server/factor_backtest.py';

  function gate(act, pick = o => o.decision) {
    const dir = mkdtempSync(join(tmpdir(), 'verify-gate-'));
    const git = (...a) => execFileSync('git', ['-c', 'user.name=t', '-c', 'user.email=t@t', '-c', 'commit.gpgsign=false', ...a], { cwd: dir, stdio: 'pipe', env: ownRepo });
    const put = (f, body) => { mkdirSync(dirname(join(dir, f)), { recursive: true }); writeFileSync(join(dir, f), body); };
    try {
      git('init', '-q');
      put(FILE, '1\n');
      put('src/server/tests/test_factor_backtest.py', 'import factor_backtest\n');
      git('add', '.');
      git('commit', '-qm', 'base', '--date', '2020-01-01T00:00:00Z');
      const start = line({ type: 'user', timestamp: new Date(Date.now() - 60_000).toISOString() });
      const transcript = join(tmpdir(), `${dir.split(/[\\/]/).pop()}.jsonl`);
      writeFileSync(transcript, [start, ...act({ git, put, abs: f => join(dir, f) })].join('\n'));
      const out = execFileSync('node', [HOOK], { input: JSON.stringify({ transcript_path: transcript }), encoding: 'utf8', env: { ...ownRepo, CLAUDE_PROJECT_DIR: dir } });
      rmSync(transcript);
      return out ? pick(JSON.parse(out)) : 'allow';
    } finally { rmSync(dir, { recursive: true, force: true }); }
  }
  const wrote = (id, file_path) => [line({ message: { content: [{ type: 'tool_use', id, name: 'Write', input: { file_path } }] } }), result(id, false, 'ok')];

  it('blocks an untested edit that was already committed', () => {
    expect(gate(({ git, put, abs }) => { put(FILE, '2\n'); git('commit', '-qam', 'x'); return wrote('a', abs(FILE)); })).toBe('block');
  });

  it('blocks an untested new file and an untested shell edit', () => {
    expect(gate(({ put, abs }) => { put('src/server/new.py', '1\n'); put('src/server/tests/test_new.py', 'import new\n'); return wrote('a', abs('src/server/new.py')); })).toBe('block');
    expect(gate(({ put }) => { put(FILE, '2\n'); return [use('a', `sed -i s/1/2/ ${FILE}`), result('a', false, '')]; })).toBe('block');
  });

  it('allows a read-only session in a tree another session left dirty', () => {
    expect(gate(({ put }) => { put(FILE, '2\n'); return [use('a', `cat ${FILE}`), result('a', false, '2')]; })).toBe('allow');
  });

  // `origin` is a bare repository on disk, so gh cannot answer; the gate must not block on that.
  const withOrigin = git => { const o = mkdtempSync(join(tmpdir(), 'verify-gate-o-')); git('init', '-q', '--bare', o); git('remote', 'add', 'origin', o); origins.push(o); };
  const origins = [];
  afterAll(() => origins.forEach(o => rmSync(o, { recursive: true, force: true })));
  const iso = ms => new Date(Date.now() + ms).toISOString();
  const wroteAt = (id, file_path, ms) => [line({ timestamp: iso(ms), message: { content: [{ type: 'tool_use', id, name: 'Write', input: { file_path } }] } }), result(id, false, 'ok')];

  it('blocks an unpushed file, docs included, and allows it once pushed', () => {
    const doc = 'docs/a.md';
    const commit = ({ git, put }) => { withOrigin(git); put(doc, 'x\n'); git('add', '.'); git('commit', '-qm', 'x'); };
    expect(gate(x => { withOrigin(x.git); x.put(doc, 'x\n'); return wroteAt('a', x.abs(doc), -5000); })).toBe('block');
    expect(gate(x => { commit(x); return wroteAt('a', x.abs(doc), -5000); })).toBe('block');
    expect(gate(x => { commit(x); x.git('push', '-q', 'origin', 'HEAD:refs/heads/main'); return wroteAt('a', x.abs(doc), -5000); })).toBe('allow');
    expect(gate(x => { commit(x); x.git('push', '-q', 'origin', 'HEAD:refs/heads/claude/x'); return wroteAt('a', x.abs(doc), -5000); })).toBe('allow');
  });

  it('allows a pushed file that was reverted and restored after the push (a negative control)', () => {
    expect(gate(x => {
      withOrigin(x.git); x.put(FILE, '2\n'); x.git('commit', '-qam', 'x'); x.git('push', '-q', 'origin', 'HEAD:refs/heads/main');
      return [...wroteAt('a', x.abs(FILE), 60_000), use('b', 'python -m pytest src/server/tests/test_factor_backtest.py'), result('b', false),
        use('c', 'python src/server/factor_backtest.py'), result('c', false)];
    })).toBe('allow');
  });

  it('asks once per write, so a session may stop to ask a question or leave a file out', () => {
    const doc = 'docs/a.md';
    const asked = ms => line({ type: 'user', isMeta: true, timestamp: iso(ms), message: { role: 'user', content: `Stop hook feedback:\n${SHIP_MARK}\n  ${doc}   (not pushed)` } });
    expect(gate(x => { withOrigin(x.git); x.put(doc, 'x\n'); return [...wroteAt('a', x.abs(doc), -5000), asked(-4000)]; })).toBe('allow');
    expect(gate(x => { withOrigin(x.git); x.put(doc, 'x\n'); return [asked(-6000), ...wroteAt('a', x.abs(doc), -5000)]; })).toBe('block');
  });

  it('does not ask a session to push a file it never wrote', () => {
    expect(gate(({ git, put }) => { withOrigin(git); put('docs/a.md', 'x\n'); return [use('a', 'cat docs/a.md'), result('a', false, 'x')]; })).toBe('allow');
  });

  it('names the untested code and the unpushed file in one message, and only the tests that matter', () => {
    const r = gate(x => {
      withOrigin(x.git); x.put(FILE, '2\n');
      x.put('src/server/tests/test_fb.py', 'import factor_backtest\n'); x.put('src/server/tests/test_z.py', 'import os\n');
      return wroteAt('a', x.abs(FILE), -5000);
    }, o => o.reason);
    expect(r).toContain('python -m pytest src/server/tests/test_factor_backtest.py src/server/tests/test_fb.py   (');
    expect(r).not.toContain('test_z.py');
    expect(r).toContain(SHIP_MARK);
  });

  it('says so, without blocking, when no test uses the changed module', () => {
    const r = gate(x => { x.put('src/server/new.py', '1\n'); return wroteAt('a', x.abs('src/server/new.py'), -5000); }, o => o);
    expect(r.decision).toBeUndefined();
    expect(r.systemMessage).toMatch(/no test uses src\/server\/new\.py/);
  });

  it('allows a tested, committed change', () => {
    expect(gate(({ git, put, abs }) => {
      put('src/server/new.py', '1\n'); put('src/server/tests/test_new.py', 'import new\n'); git('add', '.'); git('commit', '-qm', 'x');
      return [...wrote('a', abs('src/server/new.py')), use('b', 'python -m pytest src/server/tests/test_new.py'), result('b', false)];
    })).toBe('allow');
  });
});
