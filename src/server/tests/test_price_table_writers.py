"""AF-20261224-92: one way in. A new program that writes daily or 15-minute prices must be added here on purpose, with the
step that checks its rows against the exchange. Most price faults of 2026-11 and 2026-12 came from one more unchecked writer."""
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
WRITE = re.compile(r"(?:INSERT\s+INTO|UPDATE|DELETE\s+FROM|MERGE\s+INTO)\s+(?:public\.)?\"?(stock_ohlcv|intraday_ohlcv)\b", re.I)

ALLOWED = {
    # stock_ohlcv: every row is corrected by reconcile_stock_ohlcv_from_bhavcopy.py each evening
    "src/server/liveStockData.ts", "src/server/backfill_ohlcv.py", "src/server/mc_ohlcv_backfill.py",
    "src/server/screener_ohlcv_backfill.py", "src/server/reconcile_stock_ohlcv_from_bhavcopy.py",
    "src/server/ohlcv_quality.py", "src/server/data_integrity_repair.py",
    # index and commodity series: no exchange equity row exists for them
    "src/server/global_macro_fetcher.py", "src/server/mc_index_ohlc_fetcher.py",
    # intraday_ohlcv: provisional capture, then the check
    "src/server/intraday_fetcher.py", "src/server/intraday_day_check.py",
    # the keyed-write helper only quotes an example statement
    "src/server/hypertable_safe_write.py",
}


def _writers():
    files = subprocess.run(["git", "ls-files", "src", "scripts", "backend-python"], cwd=REPO, capture_output=True,
                           text=True, check=True).stdout.splitlines()
    found = {}
    for f in files:
        if not f.endswith((".py", ".ts", ".tsx", ".mjs", ".cjs", ".js")) or "test" in f.lower() or f.startswith("scripts/repair/"):
            continue        # repairs are one-off, backup-gated and run by hand
        path = REPO / f
        if path.exists() and (hit := WRITE.search(path.read_text(encoding="utf-8", errors="ignore"))):
            found[f] = hit.group(1)
    return found


def test_only_known_programs_write_prices():
    assert {f: t for f, t in _writers().items() if f not in ALLOWED} == {}


def test_the_list_names_no_program_that_stopped_writing():
    assert ALLOWED - set(_writers()) == set()
