"""Re-run the 12-04 date-anchored steps with LOGICAL_TRADING_DATE pinned. Rollback CSVs are written first."""
import os, subprocess, sys, time
from pathlib import Path

import psycopg2
from dotenv import dotenv_values

ROOT = Path('d:/Github/bharat-stock-intelligence')
OUT = ROOT / 'research/out/friday-rerun-20261205'
PY = str(ROOT / 'backend-python/venv/Scripts/python.exe')
DAY = '2026-12-04'
env = {**os.environ, **{k: v for k, v in dotenv_values(ROOT / '.env').items() if v is not None},
       'LOGICAL_TRADING_DATE': DAY, 'PYTHONIOENCODING': 'utf-8', 'PYTHONUNBUFFERED': '1'}

STEPS = [
    ('extra_features_parser.py', [], 600), ('iv_features.py', ['--date', 'today'], 600),
    ('insider_features.py', [], 300), ('intraday_features.py', [], 300), ('avwap_features.py', [], 600),
    ('oi_delta_features.py', [], 300), ('block_deal_fetcher.py', ['--days', '1'], 300),
    ('earnings_beat_features.py', [], 300), ('sector_global_corr.py', [], 600), ('hv_features.py', [], 600),
    ('analyst_revision.py', [], 120), ('mc_earnings_fetcher.py', [], 300), ('expiry_features.py', [], 60),
    ('mc_corporate_calendar_fetcher.py', [], 120), ('screener_features_fetcher.py', [], 300),
    ('iv_features.py', [], 600), ('credit_rating_fetcher.py', [], 180), ('bse_event_classifier.py', [], 300),
    'preopen',
    ('densify_feature_matrix.py', [], 900), ('feature_engineering.py', ['--date', 'today'], 2400),
    ('ml_ensemble.py', ['--score', '--label', 'triple_barrier'], 900), ('ml_calibration.py', [], 600),
    ('breakout_classifier.py', ['--score'], 300),
]

url = env['POSTGRES_URL']
conn = psycopg2.connect(url, options='-c statement_timeout=300000')
cur = conn.cursor()
for name, sql in (
    ('technical_signals', f"SELECT * FROM technical_signals WHERE date = DATE '{DAY}'"),
    ('feature_store', f"SELECT * FROM feature_store WHERE date = DATE '{DAY}'"),
    ('unified_recommendations', "SELECT * FROM unified_recommendations WHERE computed_at LIKE '2026-12-07%'"),
):
    path = OUT / f'{name}_pre_rerun.csv'
    if path.exists():
        sys.exit(f'{path} exists: refusing to overwrite a rollback file')
    with open(path, 'w', encoding='utf-8', newline='') as f:
        cur.copy_expert(f'COPY ({sql}) TO STDOUT WITH CSV HEADER', f)
    print(f'rollback {name}: {path.stat().st_size:,} bytes', flush=True)
conn.commit()

failed = []
for i, step in enumerate(STEPS, 1):
    t = time.time()
    if step == 'preopen':
        cur.execute("""UPDATE technical_signals ts SET iep_gap_pct = p.iep_gap_pct,
                       preopen_imbalance = p.preopen_imbalance, preopen_volume = p.total_traded_volume
                       FROM preopen_stock_snapshot p
                       WHERE p.symbol = ts.symbol AND p.snapshot_date::text = %s AND ts.date = %s::date
                         AND ts.iep_gap_pct IS NULL""", (DAY, DAY))
        conn.commit()
        print(f'[{i}] preopen copy: {cur.rowcount} rows', flush=True)
        continue
    script, args, limit = step
    log = OUT / f'rerun_{i:02d}_{script[:-3]}.log'
    with open(log, 'w', encoding='utf-8') as f:
        try:
            rc = subprocess.run([PY, str(ROOT / 'src/server' / script), *args], cwd=ROOT, env=env,
                                stdout=f, stderr=subprocess.STDOUT, timeout=limit).returncode
        except subprocess.TimeoutExpired:
            rc = 'timeout'
    lines = [l for l in log.read_text(encoding='utf-8', errors='replace').splitlines() if l.strip()]
    print(f'[{i}] {script} {" ".join(args)} rc={rc} {time.time() - t:.0f}s {time.strftime("%H:%M")} | '
          f'{lines[-1][:150] if lines else ""}', flush=True)
    if rc != 0:
        failed.append(script)
print('DONE', time.strftime('%H:%M:%S'), 'failed:', failed or 'none')
