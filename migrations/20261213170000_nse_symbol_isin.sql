-- NSE symbol -> ISIN, from the exchange's CM bhavcopy (AF-20261213-08, owner approved 2026-12-13).
-- The backtest survivorship fill admits a bhavcopy-only symbol only when its ISIN says equity (INE...), and not
-- when another symbol sharing the ISIN already holds the history in stock_ohlcv (a renamed company). One row per
-- (symbol, isin): a reused ticker keeps both ISINs. series is the latest seen. Filled by nse_symbol_isin_fetcher.py.
CREATE TABLE IF NOT EXISTS nse_symbol_isin (
  symbol     TEXT NOT NULL,
  isin       TEXT NOT NULL,
  series     TEXT,
  first_seen DATE NOT NULL,
  last_seen  DATE NOT NULL,
  PRIMARY KEY (symbol, isin)
);
CREATE INDEX IF NOT EXISTS idx_nse_symbol_isin_isin ON nse_symbol_isin (isin);
