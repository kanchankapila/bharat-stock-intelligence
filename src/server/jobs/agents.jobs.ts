/**
 * Autonomous agent jobs (data-scientist, strategist, auditor, optimizer), migrated out of
 * queues.ts's initQueues() as the second slice of the queues.ts decomposition (see CLAUDE.md
 * architecture review, Phase 3 — the first slice was the screener/scoring jobs in
 * screeners.jobs.ts). Three of the four were already byte-for-byte identical in registration
 * shape; agent-data-scientist's completed handler logs an extra `grade` field from its result,
 * covered by registerRepeatableJob()'s onCompleted hook rather than forcing a special case.
 *
 * Queue/worker instances are still exported from queues.ts under their original names
 * (agentDataScientistQueue, agentStrategistQueue, ...) — agents.router.ts (manual triggers +
 * the "run pipeline" feature) and monitor.router.ts's queue-health dashboard import those
 * exact bindings directly, so this module only owns the *registration logic*.
 */
import { Job } from 'bullmq';
import { runPython } from '../pythonRunner';
import { dbGet, dbAll } from '../dbAsync';
import { registerRepeatableJob } from './registerJob';
import { shouldSkipOnTradingHoliday } from '../marketStatusService';
import { sanitizeMarkdown } from '../telegramService';

export const QUEUE_AGENT_DATA_SCIENTIST = 'agent-data-scientist';
export const QUEUE_AGENT_STRATEGIST     = 'agent-strategist';
export const QUEUE_AGENT_AUDITOR        = 'agent-auditor';
export const QUEUE_AGENT_OPTIMIZER      = 'agent-optimizer';
export const QUEUE_AGENT_MORNING_ALPHA  = 'agent-morning-alpha';

async function processAgentDataScientist(_job: Job): Promise<{ success: boolean; grade?: string }> {
  await runPython('agents/data_scientist_agent.py', [], 10 * 60_000);
  const row = await dbGet<{ quality_grade: string }>(
    'SELECT quality_grade FROM agent_data_scientist_reports ORDER BY created_at DESC LIMIT 1'
  );
  return { success: true, grade: row?.quality_grade };
}

async function processAgentStrategist(_job: Job): Promise<{ success: boolean; skipped?: boolean }> {
  await runPython('agents/strategist_agent.py', [], 15 * 60_000);

  const highPicks = await dbAll<any>(`
    SELECT symbol, timeframe, entry_zone_low, entry_zone_high,
           stop_loss, target_1, target_2, target_3, composite_score, narrative
    FROM agent_strategy_picks
    WHERE run_date = (SELECT MAX(run_date) FROM agent_strategy_picks)
      AND created_at > now() - interval '3 hours' AND conviction = 'HIGH'
    ORDER BY composite_score DESC
  `);

  if (highPicks.length > 0) {
    try {
      const { TelegramNotificationService } = await import('../telegramService');
      const tg = new TelegramNotificationService();
      for (const p of highPicks) {
        const firstSentence = sanitizeMarkdown((p.narrative as string || '').split('.')[0]);
        await tg.sendMarkdownMessage(
          `🎯 *STRATEGY ALERT — ${(p.timeframe as string).toUpperCase()}*\n` +
          `*${sanitizeMarkdown(p.symbol)}* | Entry: ₹${p.entry_zone_low}–${p.entry_zone_high} | SL: ₹${p.stop_loss}\n` +
          `T1: ₹${p.target_1} | T2: ₹${p.target_2} | T3: ₹${p.target_3}\n` +
          `Conviction: HIGH | Score: ${Number(p.composite_score).toFixed(0)}\n` +
          `${firstSentence}.`
        );
      }
    } catch (err: unknown) {
      console.warn('[QUEUE] Strategist Telegram alert failed:', (err as Error).message);
    }
  }
  return { success: true };
}

async function processAgentAuditor(_job: Job): Promise<{ success: boolean; skipped?: boolean }> {
  await runPython('agents/auditor_agent.py', [], 15 * 60_000);
  return { success: true };
}

async function processAgentOptimizer(_job: Job): Promise<{ success: boolean; skipped?: boolean }> {
  await runPython('agents/optimizer_agent.py', [], 20 * 60_000);

  const latest = await dbGet<any>(
    'SELECT weights_changed, full_optimizer_triggered, baseline_win_rate, new_win_rate, narrative ' +
    'FROM agent_optimizer_reports ORDER BY created_at DESC LIMIT 1'
  );

  if (latest && (latest.weights_changed || latest.full_optimizer_triggered)) {
    try {
      const { TelegramNotificationService } = await import('../telegramService');
      const tg = new TelegramNotificationService();
      const firstSentence = sanitizeMarkdown((latest.narrative as string || '').split('.')[0]);
      await tg.sendMarkdownMessage(
        `⚙️ *OPTIMIZER ALERT*\n` +
        `Win rate: ${Number(latest.baseline_win_rate).toFixed(0)}% → ${Number(latest.new_win_rate).toFixed(0)}%\n` +
        `Full optimizer: ${latest.full_optimizer_triggered ? 'YES 🔄' : 'NO'}\n` +
        `${firstSentence}.`
      );
    } catch (err: unknown) {
      console.warn('[QUEUE] Optimizer Telegram alert failed:', (err as Error).message);
    }
  }
  return { success: true };
}

async function processAgentMorningAlpha(job: Job): Promise<{ success?: boolean; skipped?: boolean }> {
  // A late catch-up must not present pre-open news once the session is about to start: the script may
  // take 15 minutes, so nothing starts after 09:00 IST.
  const ist = new Date(Date.now() + 5.5 * 3600_000);
  if (ist.getUTCHours() >= 9 || await shouldSkipOnTradingHoliday(job)) return { skipped: true };

  await runPython('agents/morning_alpha_agent.py', [], 15 * 60_000);

  const report = await dbGet<{ picks_json: string; market_context: string | null }>(
    `SELECT picks_json, market_context FROM agent_morning_alpha_reports
     WHERE created_at > now() - interval '1 hour' ORDER BY created_at DESC LIMIT 1`
  );
  if (!report) throw new Error('morning alpha: the script stored no report');

  const names = JSON.parse(report.picks_json) as any[];
  const lines = names.map((n) =>
    `• *${sanitizeMarkdown(n.symbol)}* ₹${n.close} | Ranker: ${n.ranker_call ?? 'not ranked'}\n` +
    `  ${n.articles} headline(s) | ROE ${n.roe_pct}% | PE ${n.pe ?? 'n/a'}` +
    (n.headline ? `\n  ${sanitizeMarkdown(n.headline).slice(0, 160)}` : ''));
  const text = [
    `🌅 *MORNING ALPHA — ${ist.toISOString().slice(0, 10)}*`,
    names.length
      ? `Good news since the ${names[0].close_date} close. A reading list, not a buy list: news tone has shown no next-day edge in our tests.`
      : 'No liquid stock had clearly positive news since the last close.',
    ...lines,
    ...(report.market_context ? [`*News summary (AI-written):* ${sanitizeMarkdown(report.market_context)}`] : []),
  ].join('\n\n');

  const { TelegramNotificationService } = await import('../telegramService');
  if (!await new TelegramNotificationService().sendMarkdownMessage(text)) {
    throw new Error('morning alpha: Telegram did not accept the message');
  }
  return { success: true };
}

export async function registerAgentJobs(connection: any) {
  const dataScientist = await registerRepeatableJob({
    connection,
    queueName: QUEUE_AGENT_DATA_SCIENTIST,
    jobName: 'agent-ds-daily',
    // 00:45 IST Tue-Sat (UTC Mon-Fri 19:15): after the evening chain and the 23:15 pg_dump, with the
    // LLM running on the local LM Studio model (AF-20261217-11). The four agents run in dependency
    // order: data-scientist -> strategist -> auditor -> optimizer. UTC cron, so '1-5' is Mon-Fri evening.
    repeat: { pattern: '15 19 * * 1-5' },
    jobId: 'agent-ds-daily',
    removeOnComplete: 3,
    removeOnFail: 3,
    processor: processAgentDataScientist,
    monitorName: 'agent-data-scientist',
    concurrency: 1,
    lockDuration: 10 * 60_000,
    // Preserves the original handler's extra `[QUEUE] agent-ds done, grade= X` log line
    // (distinct text from the standard `[QUEUE] agent-data-scientist completed` line above it).
    onCompleted: (r: any) => console.log('[QUEUE] agent-ds done, grade=', r?.grade),
  });

  const strategist = await registerRepeatableJob({
    connection,
    queueName: QUEUE_AGENT_STRATEGIST,
    jobName: 'agent-strat-daily',
    // 01:05 IST, 20 min after the data-scientist (its quality gate) and before the auditor. Picks are
    // for the next session; run_date is the close it was built from (logical trading date).
    repeat: { pattern: '35 19 * * 1-5' },
    jobId: 'agent-strat-daily',
    removeOnComplete: 3,
    removeOnFail: 3,
    processor: processAgentStrategist,
    monitorName: 'agent-strategist',
    concurrency: 1,
    lockDuration: 15 * 60_000,
  });

  const auditor = await registerRepeatableJob({
    connection,
    queueName: QUEUE_AGENT_AUDITOR,
    jobName: 'agent-audit-daily',
    // 01:25 IST, after the strategist; audits the previous run's picks against the close.
    repeat: { pattern: '55 19 * * 1-5' },
    jobId: 'agent-audit-daily',
    removeOnComplete: 3,
    removeOnFail: 3,
    processor: processAgentAuditor,
    monitorName: 'agent-auditor',
    concurrency: 1,
    lockDuration: 15 * 60_000,
  });

  const optimizer = await registerRepeatableJob({
    connection,
    queueName: QUEUE_AGENT_OPTIMIZER,
    jobName: 'agent-optim-daily',
    // 02:10 IST, after the auditor (it reads the audit reports) and the 01:30 chatbot re-ingest.
    repeat: { pattern: '40 20 * * 1-5' },
    jobId: 'agent-optim-daily',
    removeOnComplete: 3,
    removeOnFail: 3,
    processor: processAgentOptimizer,
    monitorName: 'agent-optimizer',
    concurrency: 1,
    // Matches processAgentOptimizer's own 40-min runPython budget (see that function's
    // comment) -- a lock shorter than the actual processing time lets BullMQ consider the
    // job stalled and reassign it while it is still legitimately running.
    lockDuration: 40 * 60_000,
  });

  const morningAlpha = await registerRepeatableJob({
    connection,
    queueName: QUEUE_AGENT_MORNING_ALPHA,
    jobName: 'agent-morning-alpha-daily',
    // 08:05 IST Mon-Fri (UTC cron): after dl-macro-fetch at 08:00, before the 08:20 morning brief.
    repeat: { pattern: '35 2 * * 1-5' },
    jobId: 'agent-morning-alpha-daily',
    removeOnComplete: 3,
    removeOnFail: 3,
    processor: processAgentMorningAlpha,
    monitorName: 'agent-morning-alpha',
    concurrency: 1,
    lockDuration: 20 * 60_000,
  });

  return { dataScientist, strategist, auditor, optimizer, morningAlpha };
}
