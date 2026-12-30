// Guards the Claude-facing config against the two ways it has already rotted here:
//  1. .claude/rules/*.md without `paths:` frontmatter are injected into EVERY session (~77k tokens
//     until 2026-09-26), and a glob typo silently means the rule never loads at all.
//  2. AGENTS.md/CONTEXT.md named files that did not exist (5 phantom fetchers, a GPT-4o agents/openai.yaml)
//     and omitted real skills. Both lists are derived from the tree here, never hand-maintained.
import { describe, it, expect } from 'vitest';
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { execSync } from 'node:child_process';
import { matchesGlob } from 'node:path';

const tracked = execSync('git ls-files', { encoding: 'utf8', maxBuffer: 64e6 }).split('\n').filter(Boolean);
const RULES = readdirSync('.claude/rules').filter(f => f.endsWith('.md'));

function pathsOf(file) {
  const m = readFileSync(`.claude/rules/${file}`, 'utf8').match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n/);
  if (!m || !/^paths:/m.test(m[1])) return null;
  return [...m[1].matchAll(/^\s*-\s*"(.+)"\s*$/gm)].map(x => x[1]);
}

describe('.claude/rules are path-scoped, not always-on', () => {
  it('found the rule files (non-vacuity)', () => expect(RULES.length).toBeGreaterThanOrEqual(5));

  for (const r of RULES) {
    it(`${r} has paths: frontmatter and every glob matches a tracked file`, () => {
      const globs = pathsOf(r);
      expect(globs, `${r} has no paths: frontmatter — it will load into every session`).not.toBeNull();
      expect(globs.length).toBeGreaterThan(0);
      for (const g of globs) {
        expect(tracked.some(f => matchesGlob(f, g)), `${r}: glob matches nothing — ${g}`).toBe(true);
      }
    });
  }
});

// It grew from 32 KB to 250 KB by appended dated entries until nobody could load it (2026-12-21).
it('measurement.md stays a rulebook; the narrative goes to docs/measurement-history.md', () => {
  expect(readFileSync('.claude/rules/measurement.md').length).toBeLessThan(40_000);
});

// One fetcher edit loaded about 209 KB of rule text (2026-12-30). The checklist loads by itself; the narrative is searched.
describe('the split rule files stay short checklists with their history kept', () => {
  const HISTORY = 'docs/rules-history';
  const split = existsSync(HISTORY) ? readdirSync(HISTORY).filter(f => f.endsWith('.md')) : [];
  it('all six split files have a history file', () => {
    expect(split.sort()).toEqual(['bugs-data-layer.md', 'bugs-jobs-runtime.md', 'bugs-monitoring.md', 'bugs-testing-env.md',
      'data-sources.md', 'ml-model-bugs.md']);
  });
  for (const f of RULES.filter(r => r !== 'measurement.md')) {
    it(`${f} is under 27 KB (move the story to ${HISTORY}/, keep the rule)`, () => {
      expect(readFileSync(`.claude/rules/${f}`).length).toBeLessThan(27_000);
    });
  }
  for (const f of split) {
    it(`${f} names its history file and keeps every section heading that history has`, () => {
      const rule = readFileSync(`.claude/rules/${f}`, 'utf8');
      expect(rule).toContain(`${HISTORY}/${f}`);
      const heads = t => [...t.matchAll(/^## (.+?)\r?$/gm)].map(m => m[1]);
      const kept = heads(rule);
      if (f !== 'data-sources.md') expect(heads(readFileSync(`${HISTORY}/${f}`, 'utf8')).filter(h => !kept.includes(h))).toEqual([]);
    });
  }
});

describe('AGENTS.md / CONTEXT.md name only real things, and every real skill/command', () => {
  const docs = { 'AGENTS.md': readFileSync('AGENTS.md', 'utf8'), 'CONTEXT.md': readFileSync('CONTEXT.md', 'utf8') };

  it('every skill and command is listed in AGENTS.md', () => {
    const skills = readdirSync('.claude/skills', { withFileTypes: true }).filter(d => d.isDirectory()).map(d => d.name);
    const commands = readdirSync('.claude/commands').filter(f => f.endsWith('.md')).map(f => f.replace(/\.md$/, ''));
    const agents = readdirSync('.claude/agents').filter(f => f.endsWith('.md')).map(f => f.replace(/\.md$/, ''));
    expect(skills.length + commands.length).toBeGreaterThan(10);
    const missing = [...skills, ...commands, ...agents].filter(n => !docs['AGENTS.md'].includes(`\`${n}\``));
    expect(missing, 'add these to AGENTS.md').toEqual([]);
  });

  it('every inventoried skill has readable, nonempty runtime instructions', () => {
    const section = docs['AGENTS.md'].split('## Skills ')[1]?.split('## Review commands')[0];
    expect(section, 'missing Skills inventory').toBeDefined();
    const declared = [...section.matchAll(/`([a-z][a-z0-9-]+)`/g)].map(m => m[1]);
    expect(declared.length).toBeGreaterThan(10);
    for (const name of declared) {
      const file = `.claude/skills/${name}/SKILL.md`;
      expect(readFileSync(file, 'utf8').trim(), `${name} cannot load empty instructions`).not.toBe('');
    }
  });

  it('test-running skills use the isolated PostgreSQL target and complete pytest scope', () => {
    const skillFiles = readdirSync('.claude/skills', { withFileTypes: true })
      .filter(d => d.isDirectory())
      .map(d => `.claude/skills/${d.name}/SKILL.md`);
    for (const file of skillFiles) {
      const text = readFileSync(file, 'utf8');
      if (!/^[^\n]*-m pytest/m.test(text)) continue;
      expect(text, `${file} must specify the dedicated test DB`).toContain('PGTEST_DB');
      expect(text, `${file} must run the DB preflight`).toContain('test_database_preflight.mjs');
      expect(text, `${file} must use the project Python venv`).toContain('backend-python/venv');
      if (text.includes('src/server/__tests__/')) {
        expect(text, `${file} must include the chatbot tests`).toContain('tests/chatbot/');
      }
    }
  });

  for (const [name, text] of Object.entries(docs)) {
    it(`every file path cited in ${name} exists`, () => {
      const cited = [...text.matchAll(/`([\w.\-/]+\.(?:md|py|ts|tsx|mjs|cjs|json|sql|sh|txt|yaml))`/g)]
        .map(m => m[1])
        .filter(p => p.includes('/') || existsSync(p) || /^[A-Z_]+\.md$/.test(p) || p.includes('.'));
      expect(cited.length).toBeGreaterThan(5);
      // Bare module names (e.g. `unified_ranker.py`) resolve under src/server/.
      const missing = cited.filter(p => !existsSync(p) && !existsSync(`src/server/${p}`) && !existsSync(`.claude/rules/${p}`)
        && !existsSync(`.claude/hooks/${p}`));
      expect(missing, `${name} cites files that do not exist`).toEqual([]);
    });
  }
});

describe('stopping production asks first', () => {
  const { ask } = JSON.parse(readFileSync('.claude/settings.json', 'utf8')).permissions;
  // Three days without data followed a `pm2 stop all` (2026-12-18, AF-20260917-14); only Bash(pm2 ...) was covered.
  for (const shell of ['Bash', 'PowerShell']) {
    for (const verb of ['restart', 'stop', 'delete', 'kill']) {
      for (const cmd of [`pm2 ${verb}`, `npx pm2 ${verb}`]) {
        it(`${shell}: ${cmd}`, () => expect(ask.some(r => r.startsWith(`${shell}(${cmd}`))).toBe(true));
      }
    }
  }
});
