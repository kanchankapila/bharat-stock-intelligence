// AF-20261203-17: screener_history_log carries `source` but its PK was (symbol, screener_id,
// entry_date). Same shape as 20261121120000 for screener_appearances. `source` goes last so the
// existing symbol-led prefix keeps serving symbol lookups.
exports.up = pgm => {
  pgm.noTransaction();
  pgm.sql(`
    CREATE UNIQUE INDEX CONCURRENTLY IF NOT EXISTS screener_history_log_source_pk_idx
      ON public.screener_history_log (symbol, screener_id, entry_date, source)
  `);
  pgm.sql("SET lock_timeout = '10s'");
  pgm.sql("SET statement_timeout = '15min'");
  pgm.sql(`
    DO $$
    DECLARE
      current_pk text[];
    BEGIN
      SELECT array_agg(a.attname::text ORDER BY key_column.ordinality)
        INTO current_pk
        FROM pg_constraint c
        CROSS JOIN LATERAL unnest(c.conkey) WITH ORDINALITY AS key_column(attnum, ordinality)
        JOIN pg_attribute a
          ON a.attrelid = c.conrelid
         AND a.attnum = key_column.attnum
       WHERE c.conrelid = 'public.screener_history_log'::regclass
         AND c.contype = 'p';

      IF current_pk = ARRAY['symbol', 'screener_id', 'entry_date', 'source']::text[] THEN
        DROP INDEX IF EXISTS public.screener_history_log_source_pk_idx;
      ELSIF current_pk = ARRAY['symbol', 'screener_id', 'entry_date']::text[] THEN
        ALTER TABLE public.screener_history_log
          DROP CONSTRAINT screener_history_log_pkey,
          ADD CONSTRAINT screener_history_log_pkey
            PRIMARY KEY USING INDEX screener_history_log_source_pk_idx;
      ELSE
        RAISE EXCEPTION 'Unexpected screener_history_log primary key: %', current_pk;
      END IF;
    END
    $$
  `);
  pgm.sql('RESET statement_timeout');
  pgm.sql('RESET lock_timeout');
};

exports.down = false;
