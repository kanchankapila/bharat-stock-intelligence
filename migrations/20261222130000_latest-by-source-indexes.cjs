// AF-20261222-46: "newest row for this source" read the whole table: up to 78 s on
// news_sentiment_items and 27 s on proprietary_scores_history.
exports.up = pgm => {
  pgm.noTransaction();
  pgm.sql(`
    CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_nsi_source_fetched
      ON public.news_sentiment_items (source, fetched_at DESC)
  `);
  pgm.sql(`
    CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_psh_source_date
      ON public.proprietary_scores_history (source, date DESC)
  `);
};

exports.down = pgm => {
  pgm.noTransaction();
  pgm.sql('DROP INDEX CONCURRENTLY IF EXISTS public.idx_nsi_source_fetched');
  pgm.sql('DROP INDEX CONCURRENTLY IF EXISTS public.idx_psh_source_date');
};
