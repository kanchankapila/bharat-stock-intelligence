# n8n alerts

Four workflows for the n8n container on the production laptop (`http://127.0.0.1:5678`). They read the
website's public read-only routes (the last one also GitHub's public API) and send to Telegram. They hold no database password and write nothing to the site.

| Workflow | Runs | Sends |
|---|---|---|
| Website problem alerts | every 2 minutes | the site (5 min), the database (10 min), or ml-api, alphaquant-api or engine-worker (15 min) stopped answering; no news collected for 3 hours; the site still down after 20 min (says to restart the laptop); the laptop on battery for 10 min in market hours or from 18:30 on weekdays, or at 30% or less at any time; one message on recovery, a reminder every 12 hours |
| News on current picks | every 15 minutes, 06:07 to 23:52 IST | results due within 7 days, a split, bonus or rights issue within 30 days, and major NSE filings, for the stocks in today's published Buy list |
| Indian stock buy-call alerts | every 15 minutes, 06:03 to 23:48 IST | new broker calls the site stored that say buy or state an upside |
| Merged but not live | hourly, 08:20 to 22:20 IST | services that need a restart, a page release that is due, database changes not applied; after 2 hours, then at most every 12 hours |

"Buy-call alerts" keeps the id of the workflow it replaced on 2026-12-28, which read 11 feeds itself. It sends only calls with a
named stock, so lists such as "3 stocks to buy" from no broker are gone, and so are repeats of a call already sent.

"Merged but not live" only tells: it never restarts, pulls or migrates. `getLiveVersion` (`src/server/liveVersion.ts`) reports when
each service started and which files changed on disk since; `planDeploy` (`scripts/lib/deployPlan.mjs`) says which service a file
belongs to. A Python change counts only for the services that import the file. GitHub allows 60 requests an hour without a
login; one run uses at most 7.

NSE publishes most events twice, as a letter and a machine-readable copy; one of
them is sent, the letter if it arrives within 45 minutes. The site's news route returns at most 200 rows per request, so a
filing it rates MEDIUM or LOW can be missed when a list is full of HIGH items (about 1% of filings).

Ten kinds of filing stopped being "major" on 2026-12-28 because they did not visibly move prices, 29% of the filings sent before
(AF-20261228-05; list in `isMajorFiling`). Board meeting notices and monthly business updates stay.

What the site already sends is left to it: late or failed critical jobs (`jobWatchdog.ts`), stop, target and bad-news
alerts (`planGuardAlerts.ts`). Neither can report the site itself being down. n8n runs on the same laptop, so neither
workflow can report the laptop or Docker being off.

The battery reading comes from engine-worker's `/health`, so the power alerts are silent while that service is down.

After the laptop sleeps or restarts, the problem alerts wait 10 minutes for the services to start.

## Change

Edit `logic.mjs` (or `deployPlan.mjs`), run `node n8n/build.mjs`, then `src/server/__tests__/n8nAlerts.test.ts`. Never edit the files in
`workflows/` by hand. Import again as below.

## Install

1. Replace `__TELEGRAM_CHAT_ID__` in a copy outside the repository. Never commit a chat id.
2. `docker cp` the copies into the container, then `n8n import:workflow --input=<file>` for each.
3. `n8n publish:workflow --id=<id>` for each (`bsiProblemAlerts01`, `bsiPickNews01`, `indiaBuyCalls001`, `bsiNotLive01`), then `docker restart n8n`: the command line
   changes the stored state only, and the running n8n reads it at start.

The Telegram credential is referenced by its id in this n8n. On a new install, pick the credential again in each Telegram node.
Importing over an existing workflow may clear what it remembers, so alerts can repeat once.
