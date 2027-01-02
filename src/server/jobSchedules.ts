/**
 * When every scheduled job runs: the only place a job's time is typed (AF-20261231-01).
 *
 * The queues register from this list, and the late alerts in jobRegistry.ts and monitorScripts.ts read the same
 * entry, so moving a job here moves its alert with it. jobSchedules.test.ts fails when a time is typed elsewhere.
 * A step inside a job has no entry: it uses the entry of the job it runs in.
 *
 * Times are UTC (India time is UTC + 5:30). Keep one entry per line: scripts/build_datamap.py reads this file as text.
 */
export const CRON = {
  // ── Market hours ──
  'technical-signals': '*/30 3-10 * * 1-5',
  'intraday-fetcher': '*/15 3-10 * * 1-5',
  'live-screener-collect': '*/15 3-10 * * 1-5',
  'market-regime-refresh': '*/15 3-10 * * 1-5',
  'nse-orderbook-depth': '50 3,5,7 * * 1-5',
  'mover-intraday-capture': '0 4-8 * * 1-5', // 09:30, 10:30, 11:30, 12:30 and 13:30 IST

  // ── Before the open ──
  'closed-day-early-batch': '40 1 * * 1-5',
  'outcome-resolver': '0 2 * * 1-5',
  'intraday-preopen': '20 2 * * 1-5',
  'dl-macro-fetch': '30 2 * * 1-5',
  'agent-morning-alpha': '35 2 * * 1-5',
  'job-digest-morning': '45 2 * * *',
  'morning-brief': '50 2 * * 1-5',
  'research-premarket': '0 3 * * 1-5',
  'preopen-snapshot': '40 3 * * 1-5',

  // ── After the close ──
  'stock-refresh': '30 10 * * 1-5',
  'research-postclose': '45 10 * * 1-5',
  'ohlcv-gap-fill-daily': '50 10 * * 1-5',
  'ohlcv-official-close': '10 11 * * 1-5',
  'dl-regime-update': '15 11 * * 1-5',
  'mover-screener-capture': '20 11 * * 1-5',
  'stuck-signal-resolver': '25 11 * * 1-5',
  'dl-feature-refresh': '30 11 * * 1-5',
  'tl-sector-map': '45 11 * * 1-5',
  'et-marketstats-sync': '30 12 * * 1-5',
  'trendlyne-screener-sync': '40 12 * * 1-5',
  'equisense-sync': '45 12 * * *',
  'mc-screener-sync': '50 12 * * 1-5',
  'etnow-screener-sync': '10 13 * * 1-5',
  'ml-daily-ops': '20 13 * * 1-5',
  'trendlyne-daily-fetch': '45 13 * * 1-5',
  'analyst-estimates-sync': '15 14 * * 1-5',
  'nse-bulk-block': '40 14 * * 1-5',
  'stock-scoring': '0 15 * * 1-5',
  'quant-scoring': '20 15 * * 1-5',
  'index-membership': '35 15 * * 1-5',
  'confluence-outcomes': '40 15 * * 1-5',
  'q2-drift-shadow-arm': '5 16 * * 1-5',
  'quant-eod-sync': '30 16 * * 1-5',
  'screener-performance': '40 16 * * 1-5',
  'unified-ranker': '0 17 * * 1-5',
  'recommendations-digest': '10 17 * * 1-5',
  'job-digest': '20 17 * * *',
  'agent-data-scientist': '15 19 * * 1-5',
  'agent-strategist': '35 19 * * 1-5',
  'agent-auditor': '55 19 * * 1-5',
  'chatbot-reingest': '0 20 * * *',
  'agent-optimizer': '40 20 * * 1-5',
  'data-quality-daily': '30 21 * * *',
  'ontology-refresh': '50 21 * * *',

  // ── Weekly and longer ──
  'trendlyne-midweek': '30 14 * * 2',
  'cmots-quarterly': '0 12 * * 3',
  'ohlcv-gap-fill-weekly': '0 18 * * 4',
  'ml-weekly-data': '0 18 * * 5',
  'trendlyne-ratios-monthly': '30 0 * * 6',
  'nse-sync': '0 2 * * 6',
  'fundamentals-sync': '0 3 * * 6', // early on the closed day, not Sunday
  'tickertape-scorecard': '0 13 * * 6',
  'corporate-actions-ingest': '0 14 * * 6',
  'company-profiles-sync': '15 19 * * 6',
  'ml-weekly-retrain': '0 5 * * 0', // Sunday: Saturday belongs to the ~18h full DL retrain
  'mover-study-weekly': '30 8 * * 0',
  'nse-shareholding-master': '30 19 21-27 1,4,7,10 *',

  // ── All day ──
  'trendlyne-catchup': '*/15 0-15,20-23 * * *', // not 21:30 to 01:29 IST, the busiest hours after the close (AF-20260917-24)
} as const;

const MINUTE = 60 * 1000;
const HOUR = 60 * MINUTE;

/** Jobs that repeat after a fixed gap. The `-hot` ones run half an hour after their hourly twin. */
export const EVERY = {
  'news-sentiment': { every: 15 * MINUTE },
  'nse-announcements': { every: 15 * MINUTE },
  'mc-deals-news': { every: 15 * MINUTE },
  'trendlyne-intraday': { every: 15 * MINUTE },
  'confluence-compute': { every: 30 * MINUTE },
  'bse-announcements': { every: HOUR },
  'bse-announcements-hot': { every: HOUR, offset: 30 * MINUTE },
  'gnews-stocks': { every: HOUR }, // 24 requests a day, 1 a cycle
  'mc-earnings-news': { every: HOUR },
  'mc-earnings-news-hot': { every: HOUR, offset: 30 * MINUTE },
  'gnews-market': { every: 2 * HOUR }, // 24 requests a day, 2 a cycle
  'mc-stock-news': { every: 2 * HOUR },
  'investing-ideas': { every: 3 * HOUR },
  'company-news': { every: 6 * HOUR },
  'gnews-global': { every: 6 * HOUR }, // 4 requests a day, 1 a cycle
};

const MARKET_HOURS_15_MIN = ['45 3 * * 1-5', '*/15 4-9 * * 1-5', '0 10 * * 1-5'];

/**
 * When a late alert may expect a run, for the jobs whose schedule also fires at times they deliberately do nothing.
 * Judged on the full schedule, these would be reported late every evening.
 */
export const LATE_DEADLINES = {
  'market-hours-15-min': MARKET_HOURS_15_MIN,
  // Last expected run 15:15 IST: the 15:30 slot may already find the market shut and then records nothing.
  'regime-pipeline': MARKET_HOURS_15_MIN.slice(0, 2),
  'intraday-fetcher': [...MARKET_HOURS_15_MIN, '30 10 * * 1-5'], // plus the 16:00 IST pass for the closing bars
  'technical-signals': ['0,30 4-9 * * 1-5', '0 10 * * 1-5'],
  // the 06:00 to 07:30 and 17:00 to 23:30 IST window it works in, in half-hour slots
  'confluence-compute': ['30 0 * * *', '0,30 1 * * *', '0 2 * * *', '30 11 * * *', '*/30 12-17 * * *', '0 18 * * *'],
  'news-sentiment': ['*/15 * * * *'], // its fixed 15-minute gap, written as a cron
};
