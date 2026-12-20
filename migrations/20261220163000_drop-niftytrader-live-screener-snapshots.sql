-- Up Migration
-- AF-20261023-01: writer retired 2026-12-17, no reader. Owner approved the drop on 2026-12-20 after a
-- verified dump of 29,782,670 rows. Refuses if the table holds anything other than what was dumped.
DO $$
DECLARE n bigint;
BEGIN
  IF to_regclass('public.niftytrader_live_screener_snapshots') IS NOT NULL THEN
    EXECUTE 'SELECT count(*) FROM public.niftytrader_live_screener_snapshots' INTO n;
    IF n NOT IN (0, 29782670) THEN RAISE EXCEPTION 'table has % rows, not the 29782670 in the dump; refusing to drop', n; END IF;
  END IF;
END $$;
DROP TABLE IF EXISTS niftytrader_live_screener_snapshots;

-- Down Migration
SELECT 1; -- restore with pg_restore from the dump
