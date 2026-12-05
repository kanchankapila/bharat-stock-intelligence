"""AF-20261205-04: fill fii_dii_flow.dii_net for 2026-12-03 from the figure the owner pasted (18 Cr, whole crore)
and recompute the three-session DII sums that read it. One transaction; old values saved first."""
import csv, os, sys
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path('d:/Github/bharat-stock-intelligence')
OUT = ROOT / 'research/out/af-20261205-04'
os.environ.update({k: v for k, v in dotenv_values(ROOT / '.env').items() if v is not None})
os.environ['BSI_WRITER_NAME'] = 'dii_1203_fill'
sys.path.insert(0, str(ROOT / 'src/server'))
from db_compat import connect

DII = 18.0
OLD_SUM = -119.36 + 2268.03          # 12-01 + 12-02, what the stored sums hold with 12-03 missing
NEW_SUM = round(OLD_SUM + DII, 2)    # 2166.67

conn = connect()
flow = conn.execute("SELECT date::text AS d, fii_net, dii_net, source FROM fii_dii_flow "
                    "WHERE date::text BETWEEN '2026-12-01' AND '2026-12-04' ORDER BY date").fetchall()
by = {r['d']: r for r in flow}
assert by['2026-12-03']['dii_net'] is None and abs(by['2026-12-03']['fii_net'] + 1096.08) < 0.01
assert abs(by['2026-12-01']['dii_net'] + by['2026-12-02']['dii_net'] - OLD_SUM) < 0.01

TARGETS = [
    ('technical_signals', "date = '2026-12-04' AND abs(dii_3d_net - ?) < 0.01", (OLD_SUM,)),
    ('technical_signals', "date = '2026-12-03' AND abs(dii_3d_net - ?) < 0.01", (OLD_SUM,)),
    ('feature_store', "date = '2026-12-04' AND dii_3d_net IS NULL", ()),
]
saved, counts = [], []
for table, where, params in TARGETS:
    rows = conn.execute(f"SELECT symbol, date::text AS d, dii_3d_net FROM {table} WHERE {where}", params).fetchall()
    counts.append(len(rows))
    saved += [(table, r['symbol'], r['d'], r['dii_3d_net']) for r in rows]
print('rows to update (ts 12-04, ts 12-03, fs 12-04):', counts, '| new sum', NEW_SUM)

if '--apply' in sys.argv:
    path = OUT / 'dii_3d_net_pre_fill.csv'
    if path.exists():
        sys.exit(f'{path} exists: refusing to overwrite a rollback file')
    with open(path, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['table', 'symbol', 'date', 'dii_3d_net'])
        w.writerows(saved)
        w.writerow(['fii_dii_flow', '', '2026-12-03', ''])
    conn.execute("UPDATE fii_dii_flow SET dii_net = ? WHERE date = '2026-12-03' AND dii_net IS NULL", (DII,))
    for (table, where, params), n in zip(TARGETS, counts):
        cur = conn.execute(f"UPDATE {table} SET dii_3d_net = ? WHERE {where}", (NEW_SUM, *params))
        assert cur.rowcount == n, (table, cur.rowcount, n)
    conn.commit()
    print('flow 12-03:', dict(conn.execute("SELECT fii_net, dii_net, source FROM fii_dii_flow WHERE date = '2026-12-03'").fetchone()))
    for table in ('technical_signals', 'feature_store'):
        for r in conn.execute(f"SELECT date::text AS d, round(dii_3d_net::numeric, 2) AS v, count(*) AS n FROM {table} "
                              "WHERE date IN ('2026-12-03', '2026-12-04') GROUP BY 1, 2 ORDER BY 1, 2").fetchall():
            print(table, r['d'], r['v'], r['n'])
conn.close()
