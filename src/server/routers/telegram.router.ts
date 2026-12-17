import { z } from "zod";
import { router, publicProcedure, adminProcedure } from "../trpc";
import { telegramService } from "../telegramService";
import { dbAll, dbGet, dbRun } from "../dbAsync";
import { invalidateNiftyTraderToken } from "../niftytraderService";
import { ALERTED_PLAN_SQL, HIT_AT_SQL, HIT_KIND_SQL, POSITION_START_SQL, istWindowStart, summarizePlanCohort, type PlanCohortRow } from "../recPlanAlerts";

// Mutations that write global app credentials (bot token, broker session token) require
// adminProcedure — an authenticated user AND uid ∈ ADMIN_UIDS — since these aren't
// per-user resources, they're shared platform config any signed-in user must not overwrite.
export const telegramRouter = router({
  getTelegramSettings: publicProcedure
    .query(async () => {
      try {
        const tokenRow = await dbGet<{ value: string }>("SELECT value FROM app_settings WHERE key = 'telegram_bot_token'");
        const chatRow = await dbGet<{ value: string }>("SELECT value FROM app_settings WHERE key = 'telegram_chat_id'");
        const enabledRow = await dbGet<{ value: string }>("SELECT value FROM app_settings WHERE key = 'telegram_enabled'");

        // Mask token for security in settings UI
        const rawToken = tokenRow?.value || "";
        const maskedToken = rawToken ? `${rawToken.substring(0, 6)}...${rawToken.substring(rawToken.length - 4)}` : "";

        return {
          botToken: maskedToken,
          chatId: chatRow?.value || "",
          enabled: enabledRow ? enabledRow.value === 'true' : true,
          hasToken: !!rawToken,
        };
      } catch (err) {
        console.error(err);
        return { botToken: "", chatId: "", enabled: false, hasToken: false };
      }
    }),

  saveTelegramSettings: adminProcedure
    .input(z.object({
      botToken: z.string(),
      chatId: z.string(),
      enabled: z.boolean(),
    }))
    .mutation(async ({ input }) => {
      try {
        // If masked token is provided back, preserve the original value
        let actualToken = input.botToken;
        if (input.botToken.includes('...')) {
          const tokenRow = await dbGet<{ value: string }>("SELECT value FROM app_settings WHERE key = 'telegram_bot_token'");
          actualToken = tokenRow?.value || "";
        }

        await telegramService.saveSettings(actualToken, input.chatId, input.enabled);
        return { success: true };
      } catch (err: any) {
        console.error(err);
        return { success: false, error: err.message };
      }
    }),

  testTelegramConnection: adminProcedure
    .mutation(async () => {
      try {
        const ok = await telegramService.sendMarkdownMessage(
          `🔔 *BHARAT STOCK INTELLIGENCE* \n\nConnection test successful! You are now subscribed to real-time institutional alerts.`
        );
        return { success: ok };
      } catch (err: any) {
        console.error(err);
        return { success: false, error: err.message };
      }
    }),

  /** Send the stock-recommendation digest immediately, outside its 08:15 IST schedule. */
  sendRecommendationsDigest: adminProcedure
    .mutation(async () => {
      try {
        const { sendRecommendationsDigest } = await import('../telegramRecommendations');
        const res = await sendRecommendationsDigest();
        return { success: res.sent, picks: res.picks };
      } catch (err: any) {
        console.error(err);
        return { success: false, error: err.message };
      }
    }),

  /** Preview the digest text without sending it — useful for checking formatting. */
  previewRecommendationsDigest: adminProcedure
    .query(async () => {
      const { buildRecommendationsDigest, renderDigest } = await import('../telegramRecommendations');
      const data = await buildRecommendationsDigest();
      return { text: renderDigest(data), picks: data.longTerm.length + data.intraday.length };
    }),

  getNiftyTraderToken: publicProcedure
    .query(async () => {
      try {
        const row = await dbGet<{ value: string }>("SELECT value FROM app_settings WHERE key = 'niftytrader_auth_token'");
        const rawToken = row?.value || "";
        const maskedToken = rawToken ? `${rawToken.substring(0, 10)}...${rawToken.substring(rawToken.length - 8)}` : "";
        return {
          token: maskedToken,
          hasToken: !!rawToken,
        };
      } catch (err) {
        console.error(err);
        return { token: "", hasToken: false };
      }
    }),

  saveNiftyTraderToken: adminProcedure
    .input(z.object({
      token: z.string(),
    }))
    .mutation(async ({ input }) => {
      try {
        let actualToken = input.token.trim();
        if (input.token.includes('...')) {
          const row = await dbGet<{ value: string }>("SELECT value FROM app_settings WHERE key = 'niftytrader_auth_token'");
          actualToken = row?.value || "";
        }
        await dbRun(
          `INSERT INTO app_settings (key, value, "updatedAt") VALUES (?, ?, CURRENT_TIMESTAMP)
           ON CONFLICT(key) DO UPDATE SET value = excluded.value, "updatedAt" = excluded."updatedAt"`,
          ['niftytrader_auth_token', actualToken]
        );
        invalidateNiftyTraderToken();
        return { success: true };
      } catch (err: any) {
        console.error(err);
        return { success: false, error: err.message };
      }
    }),

  /**
   * 15-minute stop/target touches of scoring_engine plans, one row per position (AF-20261217-06), + success %.
   * Not sent to Telegram since AF-20261217-05; `dispatches` lists what was sent (published-plan alerts).
   */
  getTelegram15mAlertFeed: publicProcedure
    .input(z.object({
      days: z.number().int().min(0).max(90).default(7),
      outcomeFilter: z.enum(['ALL', 'TARGET', 'STOP', 'TRAIL', 'BOTH']).default('ALL'),
      limit: z.number().int().min(10).max(500).default(200),
    }).optional())
    .query(async ({ input }) => {
      const days = input?.days ?? 7;
      const outcomeFilter = input?.outcomeFilter ?? 'ALL';
      const limit = input?.limit ?? 200;

      // Windows are IST calendar days ("Today" = since 00:00 IST), matching the alert job's session.
      const now = new Date();
      const start = istWindowStart(now, days);
      const windowClause = start
        ? `AND (${HIT_AT_SQL} AT TIME ZONE 'Asia/Kolkata')::date >= ?::date`
        : '';
      const windowParams = start ? [start] : [];

      const summaryRow = await dbGet<{ target_hits: string | number; stop_hits: string | number; trail_hits: string | number; both_hits: string | number }>(
        `SELECT
           COUNT(*) FILTER (WHERE k = 'TARGET') AS target_hits,
           COUNT(*) FILTER (WHERE k = 'STOP') AS stop_hits,
           COUNT(*) FILTER (WHERE k = 'TRAIL') AS trail_hits,
           COUNT(*) FILTER (WHERE k = 'BOTH') AS both_hits
         FROM (SELECT ${HIT_KIND_SQL} AS k FROM recommendation_log r
                WHERE (stop_alerted_at IS NOT NULL OR target_alerted_at IS NOT NULL)
                  AND ${ALERTED_PLAN_SQL}
                  AND ${POSITION_START_SQL}
                  ${windowClause}) x`,
        windowParams,
      );
      const targetHits = Number(summaryRow?.target_hits ?? 0);
      const stopHits = Number(summaryRow?.stop_hits ?? 0);
      const trailHits = Number(summaryRow?.trail_hits ?? 0);
      const bothHits = Number(summaryRow?.both_hits ?? 0);

      // Position cohort: every BUY/STRONG_BUY position opened in the window, including the ones that touched neither
      // level. A plan is watched from the session after its signal_date, so the cohort starts at the last
      // signal_date before the window's first day.
      const cohort = (from: string | null) => dbAll<PlanCohortRow>(
        `SELECT COALESCE(timeframe, source, 'other') AS grp,
                COUNT(*) AS plans,
                COUNT(*) FILTER (WHERE ${HIT_KIND_SQL} = 'TARGET') AS target,
                COUNT(*) FILTER (WHERE ${HIT_KIND_SQL} = 'STOP') AS stop,
                COUNT(*) FILTER (WHERE ${HIT_KIND_SQL} = 'TRAIL') AS trail,
                COUNT(*) FILTER (WHERE ${HIT_KIND_SQL} = 'BOTH') AS both,
                AVG(CASE WHEN entry_price > 0 AND target_1 > entry_price AND stop_loss < entry_price
                         THEN (entry_price - stop_loss) / (target_1 - stop_loss) END) AS avg_break_even,
                COUNT(*) FILTER (WHERE status = 'RESOLVED' AND actual_return_pct IS NOT NULL) AS graded,
                AVG(actual_return_pct) FILTER (WHERE status = 'RESOLVED') AS avg_net_return
           FROM recommendation_log r
          WHERE rec_type IN ('BUY', 'STRONG_BUY')
            AND ${ALERTED_PLAN_SQL}
            AND ${POSITION_START_SQL}
            AND signal_date < (now() AT TIME ZONE 'Asia/Kolkata')::date
            ${from ? `AND signal_date >= (SELECT MAX(signal_date) FROM recommendation_log WHERE signal_date < ?::date)` : ''}
          GROUP BY 1
          ORDER BY 2 DESC`,
        from ? [from] : [],
      ).then(summarizePlanCohort);
      const [timeframes, todayTimeframes] = await Promise.all([cohort(start), cohort(istWindowStart(now, 1))]);

      const filterClause = outcomeFilter === 'ALL' ? '' : `AND ${HIT_KIND_SQL} = '${outcomeFilter}'`;

      const alertRows = await dbAll<{
        id: number;
        symbol: string;
        rec_type: string;
        signal_date: string;
        generated_at: string | null;
        timeframe: string | null;
        source: string | null;
        status: string | null;
        outcome: string | null;
        entry_price: number | null;
        stop_loss: number | null;
        trailing_stop: number | null;
        target_1: number | null;
        actual_exit_price: number | null;
        actual_return_pct: number | null;
        stop_alerted_at: string | null;
        target_alerted_at: string | null;
        stop_alerted_level: number | null;
        hit_kind: 'TARGET' | 'STOP' | 'TRAIL' | 'BOTH';
      }>(
        `SELECT id, symbol, rec_type, signal_date::text AS signal_date, ${HIT_KIND_SQL} AS hit_kind,
                generated_at::text AS generated_at, timeframe, source, status, outcome,
                entry_price, stop_loss, trailing_stop, target_1,
                actual_exit_price, actual_return_pct,
                stop_alerted_at::text AS stop_alerted_at,
                target_alerted_at::text AS target_alerted_at, stop_alerted_level
           FROM recommendation_log r
          WHERE (stop_alerted_at IS NOT NULL OR target_alerted_at IS NOT NULL)
            AND ${ALERTED_PLAN_SQL}
            AND ${POSITION_START_SQL}
            ${windowClause}
            ${filterClause}
          ORDER BY ${HIT_AT_SQL} DESC
          LIMIT ?`,
        [...windowParams, limit],
      );

      const dispatches = await dbAll<{
        id: number;
        sent_at: string;
        ok: boolean;
        text: string;
      }>(
        `SELECT id, sent_at::text AS sent_at, ok, text
           FROM telegram_report_log
          WHERE (text LIKE '%Plan levels touched%' OR text LIKE '%Published plans changed%' OR text LIKE '%Market-Open Actionable Check%')
          ORDER BY sent_at DESC
          LIMIT 25`,
      ).catch(() => []);

      return {
        summary: {
          totalAlerts: targetHits + stopHits + trailHits + bothHits,
          targetHits,
          stopHits,
          trailHits,
          bothHits,
        },
        timeframes,
        todayTimeframes,
        alerts: alertRows.map((r) => {
          const hitKind = r.hit_kind;
          const hitAt = r.target_alerted_at ?? r.stop_alerted_at;
          return {
            id: Number(r.id),
            symbol: r.symbol,
            recType: r.rec_type,
            signalDate: r.signal_date,
            generatedAt: r.generated_at ?? r.signal_date,
            timeframe: r.timeframe,
            source: r.source,
            status: r.status,
            outcome: r.outcome,
            entryPrice: r.entry_price,
            stopLoss: r.stop_loss,
            trailingStop: r.trailing_stop,
            target1: r.target_1,
            actualExitPrice: r.actual_exit_price,
            actualReturnPct: r.actual_return_pct,
            stopAlertedAt: r.stop_alerted_at,
            targetAlertedAt: r.target_alerted_at,
            stopAlertedLevel: r.stop_alerted_level,
            hitKind,
            hitAt,
          };
        }),
        dispatches,
      };
    }),
});
