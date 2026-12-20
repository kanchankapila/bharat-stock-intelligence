"""Re-run the lost 2026-12-18 evening chain with LOGICAL_TRADING_DATE pinned (AF-20261220-02).
Same recipe as friday-rerun-20261205, plus the signal scan that creates the day's rows, and the ranker last.
Queue reruns are NOT usable for this: on a Sunday they stamp rows with Sunday's date (AF-20261205-02).
The scan still sends its Telegram digest: telegramService reads the token from app_settings before the environment, so
blanking the variables did not mute it on 2026-12-20."""
import os, subprocess, sys, time
from pathlib import Path

import psycopg2
from dotenv import dotenv_values

ROOT = Path('d:/Github/bharat-stock-intelligence')
OUT = ROOT / 'research/out/friday-rerun-20261220'
PY = str(ROOT / 'backend-python/venv/Scripts/python.exe')
DAY, GRID = '2026-12-18', '2026-12-21'
env = {**os.environ, **{k: v for k, v in dotenv_values(ROOT / '.env').items() if v is not None},
       'LOGICAL_TRADING_DATE': DAY, 'PYTHONIOENCODING': 'utf-8', 'PYTHONUNBUFFERED': '1',
       'TELEGRAM_BOT_TOKEN': '', 'TELEGRAM_CHAT_ID': ''}
SCAN = ("import('./src/server/technicalSignalsService.ts').then(m => m.runTechnicalSignalScan({date: '%s'}))"
        ".then(() => process.exit(0), e => { console.error(e); process.exit(1) })" % DAY)

# (script, args, time limit in seconds, stop the chain if it fails)
STEPS = [
    ('scan', [], 2400, True), ('backfill_technical_features.py', ['--full-today'], 900, True),
    ('global_macro', [], 180, False),
    ('extra_features_parser.py', [], 600, False), ('iv_features.py', ['--date', 'today'], 600, False),
    ('relative_strength.py', ['--date', 'today'], 600, False), ('ownership_relative.py', ['--date', 'today'], 300, False),
    ('market_breadth.py', ['--days', '420'], 180, False),
    ('insider_features.py', [], 300, False), ('intraday_features.py', [], 300, False),
    ('avwap_features.py', [], 600, False), ('oi_delta_features.py', [], 300, False),
    ('block_deal_fetcher.py', ['--days', '1'], 300, False), ('earnings_beat_features.py', [], 300, False),
    ('sector_global_corr.py', [], 600, False), ('hv_features.py', [], 600, False),
    ('analyst_revision.py', [], 120, False), ('mc_earnings_fetcher.py', [], 300, False),
    ('expiry_features.py', [], 60, False), ('mc_corporate_calendar_fetcher.py', [], 120, False),
    ('screener_features_fetcher.py', [], 300, False), ('delivery_trend_fetcher.py', [], 300, False),
    ('credit_rating_fetcher.py', [], 180, False), ('bse_event_classifier.py', [], 300, False),
    ('preopen', [], 0, False),
    ('densify_feature_matrix.py', [], 900, True), ('event_triggers.py', [], 600, False),
    ('feature_engineering.py', ['--date', 'today'], 2400, True),
    ('ml_ensemble.py', ['--score', '--label', 'triple_barrier'], 900, True),
    ('ml_calibration.py', [], 600, False), ('breakout_classifier.py', ['--score'], 300, False),
    ('unified_ranker.py', [], 2400, True),
]

conn = psycopg2.connect(env['POSTGRES_URL'], options='-c statement_timeout=300000')
cur = conn.cursor()
for name, sql in (
    ('technical_signals', f"SELECT * FROM technical_signals WHERE date = DATE '{DAY}'"),
    ('feature_store', f"SELECT * FROM feature_store WHERE date = DATE '{DAY}'"),
    ('unified_recommendations', f"SELECT * FROM unified_recommendations WHERE computed_at LIKE '{GRID}%'"),
    ('unified_recommendations_history', f"SELECT * FROM unified_recommendations_history WHERE computed_at::text LIKE '{GRID}%'"),
):
    path = OUT / f'{name}_pre_rerun.csv'
    if path.exists():
        sys.exit(f'{path} exists: refusing to overwrite a rollback file')
    with open(path, 'w', encoding='utf-8', newline='') as f:
        cur.copy_expert(f'COPY ({sql}) TO STDOUT WITH CSV HEADER', f)
    print(f'rollback {name}: {path.stat().st_size:,} bytes', flush=True)
conn.commit()
if '--rollback-only' in sys.argv:
    sys.exit()

failed = []
for i, (script, args, limit, must) in enumerate(STEPS, 1):
    t = time.time()
    if script == 'preopen':
        cur.execute("""UPDATE technical_signals ts SET iep_gap_pct = p.iep_gap_pct,
                       preopen_imbalance = p.preopen_imbalance, preopen_volume = p.total_traded_volume
                       FROM preopen_stock_snapshot p
                       WHERE p.symbol = ts.symbol AND p.snapshot_date::text = %s AND ts.date = %s::date
                         AND ts.iep_gap_pct IS NULL""", (DAY, DAY))
        conn.commit()
        print(f'[{i}] preopen copy: {cur.rowcount} rows', flush=True)
        continue
    argv = {'scan': ['node', str(ROOT / 'node_modules/tsx/dist/cli.mjs'), '-e', SCAN],
            'global_macro': [PY, '-c', "import sys; sys.path.insert(0,'src/server'); import global_macro_fetcher as m; m.fetch_macro()"],
            }.get(script, [PY, str(ROOT / 'src/server' / script), *args])
    log = OUT / f'rerun_{i:02d}_{script.removesuffix(".py")}.log'
    with open(log, 'w', encoding='utf-8') as f:
        try:
            rc = subprocess.run(argv, cwd=ROOT, env=env, stdout=f, stderr=subprocess.STDOUT, timeout=limit).returncode
        except subprocess.TimeoutExpired:
            rc = 'timeout'
    lines = [l for l in log.read_text(encoding='utf-8', errors='replace').splitlines() if l.strip()]
    print(f'[{i}] {script} {" ".join(args)} rc={rc} {time.time() - t:.0f}s {time.strftime("%H:%M")} | '
          f'{lines[-1][:150] if lines else ""}', flush=True)
    if rc != 0:
        failed.append(script)
        if must:
            print('STOP: a step the rest depends on failed', flush=True)
            break
print('DONE', time.strftime('%H:%M:%S'), 'failed:', failed or 'none')
