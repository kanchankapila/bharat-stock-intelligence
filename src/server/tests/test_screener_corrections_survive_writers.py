"""Corrected screener directions must survive every later writer (owner request 2026-12-27)."""
import csv
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("apply_overrides", ROOT / "scripts/apply_screener_bias_overrides.py")
A = importlib.util.module_from_spec(spec)
spec.loader.exec_module(A)


def _labels(conn):
    return (conn.execute("SELECT signal_bias FROM screener_catalog WHERE screener_id = 'x'").fetchone()[0],
            conn.execute("SELECT inferred_sentiment FROM screener_master WHERE scan_id = 'x'").fetchone()[0])


def test_a_corrected_label_is_put_back_on_update_upsert_and_reinsert(pg_conn):
    pg_conn.execute("CREATE TABLE screener_catalog (screener_id text, source text, signal_bias text, "
                    "investment_horizon text, PRIMARY KEY (screener_id, source))")
    pg_conn.execute("CREATE TABLE screener_master (scan_id text, source text, inferred_sentiment text, "
                    "inferred_timeframe text, PRIMARY KEY (source, scan_id))")
    for f in ("20261210200000_screener-bias-overrides.sql", "20261210210000_screener-overrides-horizon-master.sql"):
        pg_conn.cursor().execute((ROOT / "migrations" / f).read_text(encoding="utf-8"))
    cat = "INSERT INTO screener_catalog VALUES ('x', 'trendlyne', 'bullish', 'swing')"
    mas = "INSERT INTO screener_master VALUES ('x', 'Trendlyne', 'bullish', 'swing')"
    pg_conn.execute(cat)
    pg_conn.execute(mas)
    A.apply_override(pg_conn, "trendlyne", "x", "bearish", None, "test")
    assert _labels(pg_conn) == ("bearish", "bearish")

    pg_conn.execute("UPDATE screener_catalog SET signal_bias = 'bullish'")
    pg_conn.execute("UPDATE screener_master SET inferred_sentiment = 'bullish'")
    assert _labels(pg_conn) == ("bearish", "bearish")
    pg_conn.execute(mas + " ON CONFLICT (source, scan_id) DO UPDATE SET inferred_sentiment = excluded.inferred_sentiment")
    pg_conn.execute("DELETE FROM screener_catalog")
    pg_conn.execute(cat)
    assert _labels(pg_conn) == ("bearish", "bearish")
    assert pg_conn.execute("SELECT previous_bias FROM screener_bias_overrides").fetchone()[0] == "bullish"


def test_correction_list_is_directional_and_leaves_the_measured_exceptions_alone():
    rows = list(csv.DictReader(open(A.CORRECTIONS, newline="", encoding="utf-8")))
    assert len({(r["source"], r["screener_id"]) for r in rows}) == len(rows) > 50
    assert {r["corrected_bias"] for r in rows} <= {"bullish", "bearish", "neutral"}
    label = {(r["source"], r["screener_id"]): r["corrected_bias"] for r in rows}
    # AF-20261105-03: removing these two red flags was measured harmful; the pledge lists are already right.
    assert not {sid for _, sid in label} & {"8486", "8651", "8643"}
    assert ("etnow", "362") not in label
    # AF-20270102-30: MoneyControl numbers its lists like ETnow, and had taken the ETnow label of the same number.
    assert {i: label["moneycontrol", i] for i in ("177", "178", "362", "412", "423")} == {
        "177": "bearish", "178": "bearish", "362": "bullish", "412": "neutral", "423": "bearish"}


def test_a_changed_correction_updates_its_reason(pg_db_conn):
    A.apply_override(pg_db_conn, "moneycontrol", "412", "bearish", None, "wrong name")
    A.apply_override(pg_db_conn, "moneycontrol", "412", "neutral", None, "right name")
    assert tuple(pg_db_conn.execute("SELECT corrected_bias, reason FROM screener_bias_overrides").fetchone()) == ("neutral", "right name")
