// Replays the hook commands declared in .claude/settings.json through the platform shell --
// exactly how the hook runner executes them -- and asserts the emit/silence boundary.
//
// This is the guard for the bug class that motivated it. The two graphify hooks were inline
// bash one-liners wrapping `python3`, and the SessionStart hook was `bash "$CLAUDE_PROJECT_DIR/
// .../session-start.sh"`. Measured 2026-09-15: every one of them exited 127 with zero output
// from both cmd.exe and WSL bash, so the "query the graph before exploring" rule and the
// session-start environment check were documented everywhere and enforced nowhere. Nothing
// tested them -- the other three hooks had vitest suites, this pair had none. A hook that cannot
// run exits 0 and prints nothing, which is indistinguishable from a hook that passed.
//
// Kept as a vitest suite (not a standalone script) for the same reason verify-gate's tests are:
// the DoD gate runs `npx vitest run`, so this cannot rot into "someone remembers to run it".
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { describe, expect, it } from 'vitest';

const settings = JSON.parse(readFileSync('.claude/settings.json', 'utf8'));

/** Run one hook the way the runner does in exec form: placeholder substituted, no shell, JSON on stdin. */
function replay(hook, payload, cwd = process.cwd()) {
  const root = process.cwd();
  const args = (hook.args ?? []).map((a) => a.replaceAll('${CLAUDE_PROJECT_DIR}', root));
  try {
    const stdout = execFileSync(hook.command, args, {
      input: JSON.stringify(payload),
      encoding: 'utf8',
      cwd,
      env: { ...process.env, CLAUDE_PROJECT_DIR: root, NODE_ENV: '', VITEST: '' },
      stdio: ['pipe', 'pipe', 'pipe'],
    });
    return { status: 0, stdout, stderr: '' };
  } catch (err) {
    return { status: err.status ?? 1, stdout: String(err.stdout ?? ''), stderr: String(err.stderr ?? '') };
  }
}

const preToolUse = (matcher) => settings.hooks.PreToolUse.find((h) => h.matcher === matcher);

describe('settings.json / hook wiring', () => {
  it('declares every hook as a node module at an absolute path, not a shell one-liner', () => {
    const hooks = Object.values(settings.hooks).flatMap((entries) => entries.flatMap((entry) => entry.hooks));
    expect(hooks.length).toBeGreaterThanOrEqual(4);
    for (const { command, args } of hooks) {
      // A shell one-liner here is how both real defects started: `$(...)`/`case`-based command
      // strings hit cmd.exe, WSL bash and POSIX bash with different quoting rules, and the
      // failure is silent. Add a `.mjs` hook and unit-test it instead.
      // Exec form (command + args) involves no shell at all. The path must be absolute: hooks run in
      // the session's CURRENT directory, so a relative one dies after `cd src/server`, .env guard included.
      expect(command).toBe('node');
      expect(args).toHaveLength(1);
      expect(args[0]).toMatch(/^\$\{CLAUDE_PROJECT_DIR\}\/\.claude\/hooks\/[\w.-]+\.mjs$/);
    }
  });

  it('still guards .env when the session has moved to another directory', () => {
    const guard = preToolUse('Edit|Write').hooks.find((h) => JSON.stringify(h).includes('env-guard'));
    const { status, stdout, stderr } = replay(guard, { tool_name: 'Edit', tool_input: { file_path: 'd:/repo/.env' } }, tmpdir());
    expect(status, stderr).toBe(0);
    expect(stdout).toContain('"permissionDecision":"ask"');
  });
});

describe('settings.json / PreToolUse hooks actually fire', () => {
  it('names the rule file when a covered source file is edited', () => {
    const pointer = preToolUse('Edit|Write').hooks.find((h) => JSON.stringify(h).includes('rules-pointer'));
    const { status, stdout, stderr } = replay(pointer, { tool_name: 'Edit', tool_input: { file_path: 'src/server/pcr_fetcher.py' } });
    expect(status, stderr).toBe(0);
    expect(stdout).toContain('data-sources.md');
  });

  // A "query the graph first" reminder on every read and grep used 11% more tokens than no reminder over 16 sessions (2026-12-30).
  it('puts no reminder on reads and searches', () => {
    expect(settings.hooks.PreToolUse.map((h) => h.matcher).filter((m) => m !== 'Edit|Write')).toEqual([]);
  });
});
