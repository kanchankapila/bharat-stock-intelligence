// AF-20261225-30: each of these repeats the leading columns of a primary key or unique constraint, or had no
// reader in the code or the live counters. Together about 0.7 GB. CONCURRENTLY, so no page or job waits.
const INDEXES = [
  ['idx_marketsmojo_technical_history_symbol',
    'CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_marketsmojo_technical_history_symbol ON public.marketsmojo_technical_history USING btree (symbol)'],
  ['idx_marketsmojo_financials_history_symbol',
    'CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_marketsmojo_financials_history_symbol ON public.marketsmojo_financials_history USING btree (symbol)'],
  ['idx_tlpb_sym',
    'CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_tlpb_sym ON public.trendlyne_pb_history USING btree (symbol, date DESC)'],
  ['idx_tlpe_sym',
    'CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_tlpe_sym ON public.trendlyne_pe_history USING btree (symbol, date DESC)'],
  ['idx_technical_signal_observations_changed_columns',
    'CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_technical_signal_observations_changed_columns ON public.technical_signal_observations USING gin (changed_columns)'],
  ['idx_market_decision_evidence_relation',
    'CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_market_decision_evidence_relation ON public.market_decision_evidence USING btree (decision_key, relation)'],
  ['uq_unified_signal_outcomes_unified_signal_id_horizon_days',
    'CREATE UNIQUE INDEX CONCURRENTLY IF NOT EXISTS uq_unified_signal_outcomes_unified_signal_id_horizon_days ON public.unified_signal_outcomes USING btree (unified_signal_id, horizon_days)'],
  ['idx_sms_date',
    'CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_sms_date ON public.screener_membership_snapshot USING btree (as_of_date)'],
  ['idx_nuh_date',
    'CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_nuh_date ON public.nse_universe_history USING btree (date)'],
  ['idx_tsig_sym_date',
    'CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_tsig_sym_date ON public.technical_signals USING btree (symbol, date DESC)'],
];

exports.up = pgm => {
  pgm.noTransaction();
  for (const [name] of INDEXES) pgm.sql(`DROP INDEX CONCURRENTLY IF EXISTS public.${name}`);
};

exports.down = pgm => {
  pgm.noTransaction();
  for (const [, create] of INDEXES) pgm.sql(create);
};
