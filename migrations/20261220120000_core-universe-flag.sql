-- AF-20261220-01: the served stock universe (median traded value >= Rs 5 cr/day, not under ASM/GSM surveillance).
-- A flag beside status, not a status change: nse_equity_master_fetcher sets status='ACTIVE' on every sync, and
-- history, breadth and the frozen forward tests still need the full list. Maintained by src/server/core_universe.py.
SET LOCAL lock_timeout = '5s';
ALTER TABLE nse_stocks ADD COLUMN IF NOT EXISTS core_universe BOOLEAN NOT NULL DEFAULT false;
