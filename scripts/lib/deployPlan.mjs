// Maps the files a pull changed to the deploy actions that must follow. Pure, so the mapping --
// the part that silently misses a restart -- is unit-tested without pm2, git or a database.

const isTest = (f) => /(^|\/)(__tests__|tests?)\//.test(f) || /\.(test|spec)\.(ts|tsx|mjs|py)$/.test(f)
  || /(^|\/)test_[^/]*\.py$/.test(f) || /(^|\/)conftest\.py$/.test(f);
const isDoc = (f) => /^docs\//.test(f) || /\.md$/.test(f) || /^\.(claude|agents|github)\//.test(f);

export const SERVICES = ['bharat-server', 'ml-api', 'chatbot', 'engine-worker', 'alphaquant-api'];

/**
 * @param {string[]} changed repo-relative paths from `git diff --name-only old new`
 * @param {Record<string,string[]>} [loads] Python files each service imports (src/server/liveVersion.ts). Without it,
 *   every service that can import from src/server is restarted for any change there.
 * @returns {{restart: string[], migrate: boolean, npmInstall: boolean, pipInstall: string[],
 *            build: boolean, ecosystemReload: boolean, reasons: Record<string,string[]>}}
 */
export function planDeploy(changed, loads = {}) {
  const restart = new Set();
  const reasons = {};
  const why = (key, file) => { (reasons[key] ||= []).push(file); };
  const plan = { migrate: false, npmInstall: false, pipInstall: [], build: false, ecosystemReload: false };

  for (const raw of changed) {
    const f = raw.replace(/\\/g, '/');
    if (isDoc(f) && !f.startsWith('.claude/hooks/')) continue;
    if (isTest(f)) continue;

    if (f.startsWith('migrations/')) { plan.migrate = true; why('migrate', f); continue; }
    if (f === 'package.json' || f === 'package-lock.json') {
      plan.npmInstall = true; restart.add('bharat-server'); why('bharat-server', f); continue;
    }
    if (f === 'backend-python/requirements.txt') {
      plan.pipInstall.push('backend-python'); restart.add('alphaquant-api'); why('alphaquant-api', f); continue;
    }
    if (/^requirements[^/]*\.txt$/.test(f)) {
      plan.pipInstall.push('root');
      ['ml-api', 'chatbot', 'engine-worker'].forEach((s) => { restart.add(s); why(s, f); });
      continue;
    }
    if (f === 'ecosystem.config.cjs') { plan.ecosystemReload = true; why('ecosystem', f); continue; }

    if (f.startsWith('backend-python/') && f.endsWith('.py')) { restart.add('alphaquant-api'); why('alphaquant-api', f); continue; }
    if (f.startsWith('src/server/chatbot/') && f.endsWith('.py')) {
      restart.add('chatbot'); why('chatbot', f);
      // chatbot imports shared src/server modules, and they import it back for RAG ingest
      continue;
    }
    // Shared Python modules are imported at process start by every FastAPI service, so a
    // change to any of them is not live until each importer restarts.
    if (f.startsWith('src/server/') && f.endsWith('.py')) {
      ['ml-api', 'chatbot', 'engine-worker', 'alphaquant-api'].forEach((s) => {
        if (loads[s] ? loads[s].includes(f) : !Object.keys(loads).length) { restart.add(s); why(s, f); }
      });
      continue;
    }
    if (f === 'server.ts' || (f.startsWith('src/server/') && /\.(ts|json)$/.test(f))
        || f.startsWith('src/shared/') || f.startsWith('src/data/')) {
      restart.add('bharat-server'); why('bharat-server', f); continue;
    }
    if (f.startsWith('src/') && /\.(tsx?|css|html|svg)$/.test(f)) { plan.build = true; why('build', f); continue; }
    if (f === 'vite.config.ts' || f === 'index.html') { plan.build = true; why('build', f); }
  }

  plan.pipInstall = [...new Set(plan.pipInstall)];
  return { ...plan, restart: SERVICES.filter((s) => restart.has(s)), reasons };
}

export function isNoop(plan) {
  return !plan.restart.length && !plan.migrate && !plan.npmInstall && !plan.pipInstall.length
    && !plan.build && !plan.ecosystemReload;
}

const OPTIONS = ['--pull', '--force', '--dry-run'];
/** Options the deploy script does not know; it must refuse them, because running without a known option deploys. */
export const unknownArgs = (argv) => argv.filter((a) => !OPTIONS.includes(a));
