# moves market-session rows written by Saturday's ml-daily-ops run to Friday; --apply writes, one transaction
import csv, sys, psycopg2
from dotenv import dotenv_values
OUT = 'research/out/friday-rerun-20261205'
TABLES = ['mc_pricefeed_daily', 'nt_index_oi_eod', 'nt_index_change_oi', 'index_max_pain', 'mc_pattern_signals',
          'trendlyne_pe_history', 'trendlyne_pb_history', 'screener_sector_rotation', 'stock_event_triggers',
          'proprietary_scores_history']
apply = '--apply' in sys.argv
c = psycopg2.connect(dotenv_values('.env')['POSTGRES_URL'], options='-c statement_timeout=90000 -c lock_timeout=10000')
cur = c.cursor()
for t in TABLES:
    extra = " and source = 'moneycontrol'" if t == 'proprietary_scores_history' else ''
    cur.execute(f"select (select count(*) from {t} where date::text='2026-12-05'{extra}), (select count(*) from {t} where date::text='2026-12-04'{extra})")
    n5, n4 = cur.fetchone()
    print(t, 'to move', n5, '| already on 12-04', n4)
    assert n4 == 0, t
    if apply and n5:
        cur.execute(f"select * from {t} where date::text='2026-12-05'{extra}")
        cols, rows = [d[0] for d in cur.description], cur.fetchall()
        with open(f'{OUT}/{t}_pre_redate.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f); w.writerow(cols); w.writerows(rows)
        cur.execute(f"update {t} set date = '2026-12-04' where date::text='2026-12-05'{extra}")
        assert cur.rowcount == len(rows) == n5, (t, cur.rowcount)
if apply:
    c.commit()
    for t in TABLES:
        cur.execute(f"select count(*) filter (where date::text='2026-12-04'), count(*) filter (where date::text='2026-12-05') from {t} where date::text in ('2026-12-04','2026-12-05')")
        print('after', t, '12-04, 12-05 =', cur.fetchone())
c.close()
