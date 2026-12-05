"""Rescores 12-04 only, through the production score_pending path, on the repaired features. Rollback CSVs first."""
import os, sys
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path('d:/Github/bharat-stock-intelligence')
OUT = ROOT / 'research/out/friday-rerun-20261205'
os.environ.update({k: v for k, v in dotenv_values(ROOT / '.env').items() if v is not None})
os.environ['LOGICAL_TRADING_DATE'] = '2026-12-04'
sys.path.insert(0, str(ROOT / 'src/server'))
import pandas as pd
import psycopg2
import ml_ensemble as m

pg = psycopg2.connect(os.environ['POSTGRES_URL'], options='-c statement_timeout=120000')
cur = pg.cursor()
for name, sql in (
    ('win_probability_pre_rescore', "SELECT symbol, date, win_probability, calibrated_win_probability, "
     "win_probability_scored_at FROM technical_signals WHERE date = DATE '2026-12-04'"),
    ('recommendation_log_pre_rescore', "SELECT id, symbol, signal_date, status, win_probability FROM recommendation_log "
     "WHERE signal_date >= '2026-11-20'"),
    ('unified_recommendations_after_rerun1', "SELECT * FROM unified_recommendations WHERE computed_at LIKE '2026-12-07%'"),
):
    path = OUT / f'{name}.csv'
    if path.exists():
        sys.exit(f'{path} exists: refusing to overwrite a rollback file')
    with open(path, 'w', encoding='utf-8', newline='') as f:
        cur.copy_expert(f'COPY ({sql}) TO STDOUT WITH CSV HEADER', f)
    print(f'rollback {name}: {path.stat().st_size:,} bytes')
cur.execute('SELECT now()')
started = cur.fetchone()[0]

read_df = m.read_df
m.read_df = lambda q, *a, **k: read_df(
    q.replace('WHERE ts.win_probability IS NULL', "WHERE ts.date = DATE '2026-12-04'"), *a, **k)
ensemble = m.load_ensemble()
assert ensemble is not None
# A first scoring finds calibrated NULL, so the propagate step reads the raw value; keep it that way.
cur.execute("UPDATE technical_signals SET calibrated_win_probability = NULL WHERE date = DATE '2026-12-04'")
pg.commit()
conn = m.connect()
print('scored', m.score_pending(conn, ensemble))
conn.close()

cur.execute("SELECT date::text, count(*) FROM technical_signals WHERE win_probability_scored_at >= %s GROUP BY 1", (started,))
print('rows stamped since start, by date:', cur.fetchall())
stored = pd.read_sql("SELECT symbol, win_probability AS stored FROM technical_signals WHERE date = DATE '2026-12-04'", pg)
j = pd.read_csv(OUT / 'win_probability_dryrun.csv').merge(stored, on='symbol', how='outer')
print('rows', len(j), 'differ from dry run by >0.00005:', int(((j['new'] - j['stored']).abs() > 5e-5).sum()),
      'unmatched', int(j[['new', 'stored']].isna().any(axis=1).sum()))
before = pd.read_csv(OUT / 'recommendation_log_pre_rescore.csv')
after = pd.read_sql("SELECT id, status, win_probability FROM recommendation_log WHERE signal_date >= '2026-11-20'", pg)
k = before.merge(after, on='id', suffixes=('_old', '_new'))
flips = k[k['status_old'] != k['status_new']]
print('recommendation_log status changes:', len(flips),
      flips.groupby(['signal_date', 'status_old', 'status_new']).size().to_dict())
print('recommendation_log win_probability changes:',
      int(((k['win_probability_old'] - k['win_probability_new']).abs() > 5e-5).sum()))
