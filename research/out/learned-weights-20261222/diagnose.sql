-- AF-20261221-14 step 1: does the scan read any weight at all? Run: python scripts/sql.py -f diagnose.sql --limit 0
SELECT 'live table, rows the scan can read' AS what, regime || ' / ' || sector AS k, count(*) AS n,
       round(avg(weight)::numeric, 3)::text AS a, count(*) FILTER (WHERE weight <= 0.3)::text AS b, max(last_updated)::text AS c
FROM signal_type_weights WHERE sector IN ('ALL', 'Unknown') GROUP BY 1, 2
UNION ALL
SELECT 'live table, every row', regime, count(*), round(avg(weight)::numeric, 3)::text,
       count(*) FILTER (WHERE weight <= 0.3)::text, max(last_updated)::text
FROM signal_type_weights GROUP BY 1, 2
UNION ALL
SELECT 'stocks with no real sector', coalesce(status, '-') || ' / ' || coalesce(nullif(sector, ''), 'NULL'), count(*), NULL, NULL, NULL
FROM nse_stocks WHERE sector IS NULL OR sector IN ('', 'ALL', 'Unknown', 'OTHER') GROUP BY 1, 2
UNION ALL
SELECT 'stored pattern scores, last 15 sessions', date::text, count(*), min(signal_score)::text, max(signal_score)::text, max(nifty_regime)
FROM technical_signals WHERE date > current_date - 21 AND signals_json IS NOT NULL AND signals_json <> '[]' GROUP BY 1, 2
ORDER BY 1, 2;
