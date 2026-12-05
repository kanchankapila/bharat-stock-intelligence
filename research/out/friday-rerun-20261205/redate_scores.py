# re-dates the Saturday run of quant-eod-sync to Friday's session; --apply writes
import csv, sys, psycopg2
from dotenv import dotenv_values
WHERE = "date = DATE '2026-12-05' AND source IN ('niftytrader','trendlyne') AND updated_at >= TIMESTAMPTZ '2026-12-05 15:00+05:30'"
c = psycopg2.connect(dotenv_values('.env')['POSTGRES_URL'], options='-c statement_timeout=60000')
cur = c.cursor()
cur.execute("""select a.source, count(*) paired, count(*) filter (where a.score_value is distinct from b.score_value) changed
 from proprietary_scores_history a join proprietary_scores_history b on b.symbol=a.symbol and b.source=a.source and b.score_type=a.score_type and b.date=DATE '2026-12-03'
 where a.date=DATE '2026-12-05' group by 1""")
print('vs Thursday (source, paired, changed):', cur.fetchall())
cur.execute(f"select * from proprietary_scores_history where {WHERE}")
cols, rows = [d[0] for d in cur.description], cur.fetchall()
cur.execute("select count(*) from proprietary_scores_history where date = DATE '2026-12-04' and source in ('niftytrader','trendlyne')")
existing = cur.fetchone()[0]
print('to re-date:', len(rows), '| already on 12-04:', existing)
if '--apply' in sys.argv:
    assert existing == 0 and len(rows) == 9024
    with open('research/out/friday-rerun-20261205/proprietary_scores_pre_redate.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(cols); w.writerows(rows)
    cur.execute(f"update proprietary_scores_history set date = DATE '2026-12-04' where {WHERE}")
    assert cur.rowcount == len(rows), cur.rowcount
    c.commit()
    cur.execute("select date::text, count(*), min(updated_at)::text from proprietary_scores_history where date >= DATE '2026-12-04' and source in ('niftytrader','trendlyne') group by 1")
    print('after:', cur.fetchall())
c.close()
