"""Second pass for 12-04: Friday's global benchmarks, sector correlation, carry-forward of slow ratio
columns, then feature build and scoring again. Run after rerun_1204.py (its rollback CSVs cover this)."""
import os, subprocess, sys, time
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path('d:/Github/bharat-stock-intelligence')
OUT = ROOT / 'research/out/friday-rerun-20261205'
PY = str(ROOT / 'backend-python/venv/Scripts/python.exe')
DAY = '2026-12-04'
os.environ.update({k: v for k, v in dotenv_values(ROOT / '.env').items() if v is not None})
os.environ.update(LOGICAL_TRADING_DATE=DAY, PYTHONIOENCODING='utf-8', PYTHONUNBUFFERED='1')
sys.path.insert(0, str(ROOT / 'src/server'))

# Reported values that stay true until the next report. Countdowns, ages, daily events and news are left out.
SLOW = """np_growth_yoy_q np_margin rev_growth_yoy_q roce_annual roe_annual ebitda_margin promoter_pct fii_pct
promoter_chg_qoq fii_chg_qoq mf_holding_pct mf_chg_vs_prev mf_pct mf_chg_qoq last_dividend_amt div_yield_ttm
dvm_momentum dvm_valuation dvm_durability eps_ttm eps_growth_qoq eps_growth_yoy eps_acceleration pe_ttm
pe_pct_rank_252d pe_vs_median_1yr pb_pct_rank_252d""".split()


def run(label, argv, limit):
    t = time.time()
    log = OUT / f'rerun2_{label}.log'
    with open(log, 'w', encoding='utf-8') as f:
        rc = subprocess.run([PY, *argv], cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, timeout=limit).returncode
    lines = [l for l in log.read_text(encoding='utf-8', errors='replace').splitlines() if l.strip()]
    print(f'{label} rc={rc} {time.time() - t:.0f}s | {lines[-1][:150] if lines else ""}', flush=True)
    if rc != 0:
        sys.exit(f'{label} failed; see {log}')


def carry_forward():
    import pandas as pd
    import densify_feature_matrix as d
    from db_compat import connect, executemany_batched

    cols = [c for c in SLOW if c not in d.NEVER_FILL]
    conn = connect()
    dates = [x for x in d.trading_dates(conn, '2026-05-16') if x <= DAY]
    assert dates[-1] == DAY, dates[-3:]
    quoted = ', '.join(f'"{c}"' for c in cols)
    in_list = ','.join(f"'{x}'" for x in dates)
    rows = conn.execute(f'SELECT symbol, date::text AS date, {quoted} FROM technical_signals '
                        f'WHERE date::text IN ({in_list}) ORDER BY symbol, date').fetchall()
    df = pd.DataFrame([dict(r) for r in rows])
    for c in cols:
        df[c] = pd.to_numeric(df[c], errors='coerce')
    df = df.sort_values(['symbol', 'date'])
    filled, _ = d.ffill_and_ages(df, cols)
    today = df['date'] == DAY
    gained = (filled[today].notna() & df.loc[today, cols].isna()).any(axis=1)
    params = [tuple(None if pd.isna(v) else float(v) for v in filled.loc[i, cols]) + (df.at[i, 'symbol'], DAY)
              for i in gained[gained].index]
    sets = ', '.join(f'"{c}" = COALESCE("{c}", ?)' for c in cols)
    executemany_batched(conn, f'UPDATE technical_signals SET {sets} WHERE symbol = ? AND date::text = ?', params)
    conn.commit()
    conn.close()
    print(f'carry_forward: {len(cols)} columns, {len(params)} rows of {int(today.sum())}', flush=True)
    assert excluded_none(cols)


def excluded_none(cols):
    print('excluded as NEVER_FILL:', sorted(set(SLOW) - set(cols)) or 'none')
    return True


run('global_macro', ['-c', "import sys; sys.path.insert(0,'src/server'); import global_macro_fetcher as m; m.fetch_macro()"], 180)
run('sector_global_corr', ['src/server/sector_global_corr.py'], 600)
carry_forward()
run('feature_engineering', ['src/server/feature_engineering.py', '--date', 'today'], 2400)
run('ml_ensemble_score', ['src/server/ml_ensemble.py', '--score', '--label', 'triple_barrier'], 900)
run('ml_calibration', ['src/server/ml_calibration.py'], 600)
run('breakout_score', ['src/server/breakout_classifier.py', '--score'], 300)
print('DONE', time.strftime('%H:%M:%S'))
