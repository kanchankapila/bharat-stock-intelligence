"""
The dictionary has to reach the place where data is USED, not only the agent that asks about it.
On 2026-12-25 two trainers joined a table that holds only today's values onto past labelled rows
(quant_scores in confluence_ml_engine.py, mc_sector_earnings in ml_ensemble.py). Both entries
already said "current snapshot only", and nothing read them.
"""
import subprocess
import sys
from pathlib import Path

import pytest

SERVER_DIR = Path(__file__).resolve().parents[1]
REPO = SERVER_DIR.parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from ontology import usage
from ontology.cli import main as cli_main


def test_tables_in_finds_only_documented_tables_in_sql_position():
    sql = "SELECT 1 FROM public.quant_scores qs JOIN signal_outcomes so ON true -- from the top"
    assert usage.tables_in(sql) == ["quant_scores", "signal_outcomes"]


@pytest.mark.parametrize("table,expected", [
    ("quant_scores", True), ("stock_fundamentals", True), ("mc_sector_earnings", True),
    ("stock_scores", True),
    ("quant_scores_history", False), ("stock_ohlcv", False), ("technical_signals", False),
    ("signal_outcomes", False), ("live_screener_outcomes", False), ("fundamentals_history", False),
])
def test_current_only_is_derived_from_the_entry(table, expected):
    assert usage.is_current_only(table) is expected


def test_note_carries_meaning_unit_and_trap_of_the_columns_the_query_names():
    note = usage.notes("SELECT symbol, return_on_equity FROM stock_fundamentals")
    assert "stock_fundamentals" in note
    assert "TODAY'S VALUES ONLY" in note
    assert "return_on_equity" in note
    assert "debt_to_equity" not in note.split("columns:")[-1]


def test_note_warns_on_a_look_ahead_join_and_on_labels():
    note = usage.notes("SELECT * FROM signal_outcomes so JOIN quant_scores qs ON qs.symbol = so.symbol")
    assert "LOOK-AHEAD" in note
    assert "LABELS" in note


def test_notes_are_bounded_and_empty_for_unknown_tables():
    many = " ".join(f"FROM {t}" for t in sorted(usage.shipped())[:60])
    assert len(usage.notes(many, max_chars=2000)) <= 2000
    assert usage.notes("SELECT 1 FROM no_such_table") == ""


def test_cli_use_explains_a_query(capsys):
    assert cli_main(["use", "SELECT rank_composite FROM quant_scores"]) == 0
    assert "TODAY'S VALUES ONLY" in capsys.readouterr().out


# (file, current-only table) -> why today's value is right there. A new pair needs a reason or a fix.
REVIEWED = {
    ("src/server/strategy_optimizer.py", "trendlyne_screener_stocks"): "bounded by first_seen/last_seen",
    ("src/server/ml_ensemble.py", "nse_stocks"): "sector lookup; no sector history is stored",
    ("src/server/ml_ensemble.py", "mc_sector_earnings"): "joined only when fetched on or before the row's date",
    ("src/server/performance_tracker.py", "nse_stocks"): "sector label for a report",
    ("src/server/routers/scoring.router.ts", "quant_scores"): "filters today's list, grades nothing",
    ("src/server/routers/scoring.router.ts", "nse_stocks"): "name and sector for display",
    ("scripts/verify_best_picks_sql.py", "quant_scores"): "checks the scoring.router.ts query",
    ("scripts/verify_best_picks_sql.py", "nse_stocks"): "checks the scoring.router.ts query",
}


def _look_ahead_pairs():
    files = subprocess.run(["git", "ls-files", "src/server", "scripts"], cwd=REPO,
                           capture_output=True, text=True, check=True).stdout.split()
    scanned, pairs = 0, {}
    for f in files:
        if not usage.is_production_source(f) or not (REPO / f).exists():
            continue
        scanned += 1
        for line, sql in usage.sql_strings(f, (REPO / f).read_text(encoding="utf-8-sig")):
            for t in usage.look_ahead_tables(sql):
                pairs.setdefault((f, t), line)
    return scanned, pairs


def test_no_unreviewed_join_of_todays_values_onto_past_labels():
    scanned, pairs = _look_ahead_pairs()
    assert scanned > 500  # an empty scan must not read as clean
    new = {k: v for k, v in pairs.items() if k not in REVIEWED}
    assert not new, (
        f"today's values joined onto past labelled rows (file, table -> line): {new}. "
        "Use the table's *_history as of the row's date, or add a reviewed reason.")


def test_reviewed_list_holds_no_dead_entries():
    _, pairs = _look_ahead_pairs()
    assert set(REVIEWED) <= set(pairs)


def test_sector_earnings_reach_training_rows_only_when_already_fetched():
    """The reason in REVIEWED is checked, not trusted: every join in a training query is dated."""
    src = (SERVER_DIR / "ml_ensemble.py").read_text(encoding="utf-8")
    dated = src.count("AND LEFT(mse.fetched_at, 10) <= ")
    training = sum("JOIN mc_sector_earnings" in s and "signal_outcomes" in s
                   for _, s in usage.sql_strings("ml_ensemble.py", src))
    assert training >= 2
    assert dated == training + 1  # + full_feature_train_sql(), whose label table comes from its caller


@pytest.mark.parametrize("module,name", [
    ("confluence_ml_engine", "FEATURE_COLS"),
    ("breakout_classifier", "FEATURE_COLS"),
    ("movement_predictor", "OHLCV_FEATURE_COLS"),
    ("movement_predictor", "ENRICH_FEATURE_COLS"),
])
def test_trainer_feature_lists_hold_no_forbidden_input(module, name):
    from semantic_contracts import validate_feature_inputs
    validate_feature_inputs(getattr(pytest.importorskip(module), name))


def test_yahoo_debt_to_equity_is_documented_as_percent_in_every_table_that_copies_it():
    """TCS reads 9.83 (0.10x). Two entries said "ratio", the mistake AF-20261221-19 fixed on pages."""
    for table in ("stock_fundamentals", "feature_store", "fundamentals_history",
                  "historical_fundamentals", "quant_scores", "quant_scores_history"):
        unit = usage.shipped()[table]["columns"]["debt_to_equity"]["unit"]
        assert "%" in unit or "percent" in unit, table
