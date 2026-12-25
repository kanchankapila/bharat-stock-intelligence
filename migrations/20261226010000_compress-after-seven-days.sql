-- Up Migration
--
-- AF-20261225-60: a finished week of confluence_signals shrinks from about 1.4 GB to 0.05 GB when compressed, and one of
-- intraday_ohlcv from 98 MB to 13 MB, but both stayed uncompressed for 30 days. Tried on eight live weeks on 2026-12-26:
-- same row counts, and the ranking's 30-day read gave the same answer in 1.9 s (4.7 s before).
SELECT remove_compression_policy('confluence_signals', if_exists => TRUE);
SELECT add_compression_policy('confluence_signals', INTERVAL '7 days', if_not_exists => TRUE);
SELECT remove_compression_policy('intraday_ohlcv', if_exists => TRUE);
SELECT add_compression_policy('intraday_ohlcv', INTERVAL '7 days', if_not_exists => TRUE);

-- Down Migration
SELECT remove_compression_policy('confluence_signals', if_exists => TRUE);
SELECT add_compression_policy('confluence_signals', INTERVAL '30 days', if_not_exists => TRUE);
SELECT remove_compression_policy('intraday_ohlcv', if_exists => TRUE);
SELECT add_compression_policy('intraday_ohlcv', INTERVAL '30 days', if_not_exists => TRUE);
