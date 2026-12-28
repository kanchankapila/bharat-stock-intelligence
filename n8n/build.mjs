/**
 * Writes the importable workflows in n8n/workflows/ from logic.mjs.
 *   node n8n/build.mjs            write the files
 *   node n8n/build.mjs --check    exit 1 when the files are out of date
 * The Telegram chat id is a placeholder: see README.md for installing.
 */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const HOST = 'http://host.docker.internal';
const CHAT = '__TELEGRAM_CHAT_ID__';
const CREDENTIAL = { telegramApi: { id: 'JQ0SU2CeU5QqkSBb', name: 'Telegram account' } };
// Taken from the file's text, not Function.toString(), which a test runner's transform changes.
const source = fs.readFileSync(path.join(HERE, 'logic.mjs'), 'utf8').replace(/\r\n/g, '\n');
const fns = (...names) => names.map((n) => {
  const start = source.indexOf(`export function ${n}(`);
  if (start < 0) throw new Error(`logic.mjs has no function ${n}`);
  return source.slice(start + 'export '.length, source.indexOf('\n}\n', start) + 2);
}).join('\n\n');
// planDeploy with its helpers, so n8n and deploy_on_pull.mjs agree on what a changed file needs.
const deployPlan = fs.readFileSync(path.join(HERE, '../scripts/lib/deployPlan.mjs'), 'utf8').replace(/\r\n/g, '\n').replace(/^export /gm, '');
const trpc = (name, input) => `${HOST}:3000/api/trpc/${name}?input=${encodeURIComponent(JSON.stringify({ json: input }))}`;

const id = (s) => `bsi-${s.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`;
const schedule = (cron) => ({ name: 'Schedule', type: 'n8n-nodes-base.scheduleTrigger', typeVersion: 1.2,
  parameters: { rule: { interval: [{ field: 'cronExpression', expression: cron }] } } });
const code = (name, jsCode) => ({ name, type: 'n8n-nodes-base.code', typeVersion: 2, parameters: { jsCode } });
// A failed request is an answer here, so it must reach the next node instead of stopping the run.
const http = (name, url, timeout) => ({ name, type: 'n8n-nodes-base.httpRequest', typeVersion: 4.2,
  onError: 'continueRegularOutput', alwaysOutputData: true,
  parameters: { url, options: { timeout, response: { response: { fullResponse: true, neverError: true } } } } });
const telegram = () => ({ name: 'Telegram', type: 'n8n-nodes-base.telegram', typeVersion: 1.2, credentials: CREDENTIAL,
  retryOnFail: true, maxTries: 3, waitBetweenTries: 5000,
  parameters: { chatId: CHAT, text: '={{ $json.text }}',
    additionalFields: { appendAttribution: false, parse_mode: 'HTML', disable_web_page_preview: true } } });

function workflow(wfId, name, nodes) {
  const connections = {};
  nodes.forEach((n, i) => {
    if (nodes[i + 1]) connections[n.name] = { main: [[{ node: nodes[i + 1].name, type: 'main', index: 0 }]] };
  });
  return { id: wfId, name, active: false, connections,
    nodes: nodes.map((n, i) => ({ id: id(`${wfId}-${n.name}`), position: [i * 220, 0], ...n })),
    settings: { executionOrder: 'v1', timezone: 'Asia/Kolkata', saveDataSuccessExecution: 'none', saveDataErrorExecution: 'all', executionTimeout: 110 } };
}

const health = workflow('bsiProblemAlerts01', 'Website problem alerts', [
  schedule('*/2 * * * *'),
  http('Site', `${HOST}:3000/api/health`, 15000),
  http('Worker', `${HOST}:8005/health`, 15000),
  http('ML', `${HOST}:8000/health`, 15000),
  http('Scores', `${HOST}:8002/health`, 15000),
  http('News', trpc('getNewsItems', { limit: 1, hours: 3 }), 20000),
  code('Evaluate', `${fns('evaluateHealth')}

const memory = $getWorkflowStaticData('global');
const probe = (name) => $(name).first().json;
const { state, messages } = evaluateHealth(memory.health ?? {}, {
  site: probe('Site'), worker: probe('Worker'), ml: probe('ML'), scores: probe('Scores'), news: probe('News'),
}, Date.now());
memory.health = state;
return messages.map((json) => ({ json }));`),
  telegram(),
  code('Remember', `${fns('applySent')}

const memory = $getWorkflowStaticData('global');
memory.health = applySent(memory.health, $('Evaluate').all().map((i) => i.json), Date.now());
return [];`),
]);

const CATEGORIES = ['GENERAL', 'EARNINGS', 'ORDER_WIN', 'BUYBACK', 'POLICY', 'SECTOR', 'IPO'];
const picks = workflow('bsiPickNews01', 'News on current picks', [
  schedule('7,22,37,52 6-23 * * *'),
  http('Picks', trpc('getBuyRecommendations', { conviction: 'TOP', horizon: 'ALL', limit: 60 }), 45000),
  code('Requests', `${fns('newsHours')}

const picks = $('Picks').first().json.body?.result?.data?.json?.picks;
// The website is down or has no picks: the problem alerts cover the first, the second needs no message.
if (!picks?.length) return [];
const url = (name, input) => '${HOST}:3000/api/trpc/' + name + '?input=' + encodeURIComponent(JSON.stringify({ json: input }));
const hours = newsHours($getWorkflowStaticData('global').picks?.lastRun, Date.now());
return [
  url('getEarningsFlags', { symbols: picks.map((p) => p.symbol) }),
  url('getCorporateActionsCalendar', { daysBack: 0, daysForward: 30 }),
  // The route returns at most 200 rows, HIGH impact first, so one request per category hides the routine-looking filings.
  ...${JSON.stringify(CATEGORIES)}.flatMap((category) => ['BULLISH', 'BEARISH', 'NEUTRAL']
    .map((sentiment) => url('getNewsItems', { category, sentiment, hours, limit: 200, sourceType: 'INDIAN' }))),
].map((u) => ({ json: { url: u } }));`),
  http('Data', '={{ $json.url }}', 20000),
  code('Evaluate', `${fns('filingSubject', 'filingKind', 'isMajorFiling', 'evaluatePickNews', 'newsCut')}

const memory = $getWorkflowStaticData('global');
const answers = $('Data').all().map((i) => i.json.body?.result?.data?.json);
const broken = answers.findIndex((a) => a == null);
// Nothing is remembered on a failed read, so the next run looks at the same period again.
if (broken >= 0) throw new Error('The website did not answer request ' + (broken + 1) + ' of ' + answers.length);
const [flags, actions, ...news] = answers;
const now = Date.now();
const lastRun = memory.picks?.lastRun;
const { state, messages } = evaluatePickNews(memory.picks ?? {}, {
  picks: $('Picks').first().json.body.result.data.json.picks, flags, actions, news,
  cut: news.some((rows) => newsCut(rows, lastRun)),
}, now);
memory.picks = state;
return messages.map((json) => ({ json }));`),
  telegram(),
  code('Remember', `const memory = $getWorkflowStaticData('global');
const now = Date.now();
const seen = { ...memory.picks.seen };
for (const item of $('Evaluate').all()) for (const key of item.json.keys) seen[key] = now;
memory.picks = { ...memory.picks, seen };
return [];`),
]);

// Keeps the id of the workflow it replaced (2026-12-28), which read 11 feeds every 5 minutes with its own parser.
// The site stores new calls on the quarter hour.
const buyCalls = workflow('indiaBuyCalls001', 'Indian stock buy-call alerts', [
  schedule('3,18,33,48 6-23 * * *'),
  http('Calls', trpc('getNewsBrokerCalls', { hours: 72 }), 20000),
  code('Evaluate', `${fns('evaluateBrokerCalls')}

const memory = $getWorkflowStaticData('global');
const rows = $('Calls').first().json.body?.result?.data?.json;
if (!Array.isArray(rows)) throw new Error('The website did not answer with the broker calls');
const { state, messages } = evaluateBrokerCalls(memory.calls ?? {}, rows, Date.now());
memory.calls = state;
return messages.map((json) => ({ json }));`),
  telegram(),
  code('Remember', `const memory = $getWorkflowStaticData('global');
const now = Date.now();
const seen = { ...memory.calls.seen };
for (const item of $('Evaluate').all()) for (const key of item.json.keys) seen[key] = now;
memory.calls = { ...memory.calls, seen };
return [];`),
]);

const notLive = workflow('bsiNotLive01', 'Merged but not live', [
  schedule('20 8-22 * * *'),
  http('Live', `${HOST}:3000/api/trpc/getLiveVersion`, 30000),
  code('Requests', `const live = $('Live').first().json.body?.result?.data?.json;
// The website is down: the problem alerts cover that.
if (!live) return [];
const commits = [...new Set([live.checkout, live.web?.commit, ...live.services.map((s) => s.commit)].filter(Boolean))];
return commits.map((commit) => ({ json: { commit, url: 'https://api.github.com/repos/kanchankapila/bharat-stock-intelligence/compare/' + commit + '...main' } }));`),
  http('Compare', '={{ $json.url }}', 20000),
  code('Evaluate', `${deployPlan}
${fns('evaluateNotLive')}

const memory = $getWorkflowStaticData('global');
const answers = $('Compare').all().map((i) => i.json);
const compares = Object.fromEntries($('Requests').all().map((i, n) => [i.json.commit, answers[n]]));
const { state, messages } = evaluateNotLive(memory.live ?? {}, $('Live').first().json.body.result.data.json, compares, Date.now(), planDeploy);
memory.live = state;
return messages.map((json) => ({ json }));`),
  telegram(),
  code('Remember', `const memory = $getWorkflowStaticData('global');
memory.live = { ...memory.live, lastSent: Date.now() };
return [];`),
]);

export const WORKFLOWS = { 'problem-alerts.json': health, 'pick-news.json': picks, 'buy-calls.json': buyCalls, 'not-live.json': notLive };

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  let stale = false;
  for (const [file, wf] of Object.entries(WORKFLOWS)) {
    const target = path.join(HERE, 'workflows', file);
    const text = `${JSON.stringify(wf, null, 2)}\n`;
    if (process.argv.includes('--check')) {
      if (!fs.existsSync(target) || fs.readFileSync(target, 'utf8').replace(/\r\n/g, '\n') !== text) { stale = true; console.error(`${file} is out of date: run node n8n/build.mjs`); }
    } else { fs.writeFileSync(target, text); console.log(`wrote ${file}`); }
  }
  if (stale) process.exit(1);
}
