"""A live model trained on leaked data must not block, or outlive, honest retrains
(AF-20261225-21, AF-20261225-22). Its CV score is inflated, and for the ensemble the realized-edge
reading that protected it grades a column several leaked models wrote, not that model.
"""
import datetime
import os
import pickle
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import confluence_ml_engine as cme
import exit_policy as ep
import ml_ensemble
import model_promotion as mp

BEFORE = "2026-12-11T15:52:00+00:00"
AFTER = "2026-12-28T15:45:00+00:00"
USABLE = {"rank_ic": 0.0475, "hit_auc": 0.5061, "dates": 132, "usable": True}


@pytest.mark.parametrize("trained_at,leaked", [
    (BEFORE, True), (AFTER, False), ("2026-12-11T15:52:00", True), ("2026-12-28T15:45:00", False),
    (datetime.datetime(2026, 12, 8, 20, 7), True),
    (datetime.datetime(2026, 12, 27, 7, 0, tzinfo=datetime.timezone.utc), False),
    (None, True), ("not a date", True),
])
def test_cut_off_reads_every_shape_the_registry_returns(trained_at, leaked):
    assert mp.trained_on_leaked_data("ensemble", trained_at) is leaked


def test_a_model_with_no_recorded_leak_is_never_flagged():
    assert mp.trained_on_leaked_data("cs_ranker", BEFORE) is False


@pytest.mark.parametrize("trained_at,cv,activated", [
    (BEFORE, 0.5327, True),          # the real 2026-12-20 candidate against the real incumbent
    (BEFORE, 0.49, False),           # no better than a coin toss
    (BEFORE, float("nan"), False),
    (AFTER, 0.5327, False),          # an honest incumbent keeps every protection it had
])
def test_ensemble_gate(monkeypatch, tmp_path, trained_at, cv, activated):
    seen = {}
    monkeypatch.setattr(ml_ensemble, "register_model",
                        lambda conn, e, activate=True, model_path=None, notes=None:
                        seen.update(activate=activate, notes=notes) or 1)
    monkeypatch.setattr(ml_ensemble, "save_ensemble", lambda e: None)
    monkeypatch.setattr(ml_ensemble, "ENSEMBLE_PATH", str(tmp_path / "e.pkl"))
    monkeypatch.setattr(ml_ensemble, "CANDIDATE_PATH", str(tmp_path / "e.pkl.candidate"))
    monkeypatch.setattr(ml_ensemble, "rejections_since", lambda *a, **k: 2)
    monkeypatch.setattr(ml_ensemble, "live_edge_verdict", lambda *a: USABLE)
    monkeypatch.setattr(ml_ensemble, "_active_baseline", lambda conn: {
        "id": 437, "cv_auc": 0.54023, "test_auc": 0.51224, "trained_at": trained_at, "label": "triple_barrier"})
    ml_ensemble.promote_or_register(object(), {"cv_auc": cv, "test_auc": 0.536, "label": "triple_barrier"})
    assert seen["activate"] is activated
    if activated:
        assert "LEAKED BASELINE" in seen["notes"]


@pytest.fixture
def registry(pg_db_conn):
    return pg_db_conn   # production schema, no rows


def _active(conn, name, trained_at, auc=0.6564, acc=None):
    conn.execute("INSERT INTO model_registry (model_name, model_version, model_type, trained_at, cv_roc_auc, cv_accuracy, is_active) "
                 "VALUES (?, 'old', 'test', CAST(? AS timestamptz), ?, ?, 1)", (name, trained_at, auc, acc))
    conn.commit()


def _live_row(conn, name):
    rows = conn.execute("SELECT model_version, notes FROM model_registry WHERE model_name = ? AND is_active = 1",
                        (name,)).fetchall()
    assert len(rows) == 1
    return rows[0]


@pytest.mark.parametrize("trained_at,auc,replaced", [
    (BEFORE, 0.559, True), (BEFORE, 0.48, False), (AFTER, 0.559, False)])
def test_confluence_gate(registry, monkeypatch, tmp_path, trained_at, auc, replaced):
    rng = np.random.default_rng(0)
    X = rng.uniform(0, 100, size=(80, len(cme.FEATURE_COLS))).astype(np.float32)
    dates = np.array(sorted(f"2026-01-{i % 8 + 1:02d}" for i in range(80)))
    monkeypatch.setattr(cme, "build_training_data", lambda conn: (X, np.arange(80) % 2, dates, 80))
    monkeypatch.setattr(cme, "cross_val_score", lambda *a, **k: np.array([auc]))
    monkeypatch.setattr(cme, "MODEL_DIR", str(tmp_path))
    monkeypatch.setattr(cme, "MODEL_PATH", str(tmp_path / "m.pkl"))
    monkeypatch.setattr(cme, "CANDIDATE_PATH", str(tmp_path / "m.pkl.candidate"))
    _active(registry, "confluence_ml", trained_at)
    assert cme.train(registry) is True
    assert os.path.exists(cme.MODEL_PATH) is replaced
    row = _live_row(registry, "confluence_ml")
    assert ("LEAKED BASELINE" in (row["notes"] or "")) is replaced
    # The new live model was trained after the fix, so the guard below stops blanking by itself.
    assert cme.active_model_is_leaked(registry) is (trained_at == BEFORE and not replaced)


@pytest.mark.parametrize("trained_at,mfe,replaced", [
    (BEFORE, 1.9897, True), (BEFORE, float("nan"), False), (AFTER, 1.9897, False)])
def test_exit_gate(registry, monkeypatch, tmp_path, trained_at, mfe, replaced):
    monkeypatch.setattr(ep, "MODELS_DIR", str(tmp_path))
    monkeypatch.setattr(ep, "EXIT_MODEL_PATH", str(tmp_path / "x.pkl"))
    monkeypatch.setattr(ep, "EXIT_CANDIDATE_PATH", str(tmp_path / "x.pkl.candidate"))
    _active(registry, "exit_policy", trained_at, 1.585, 1.287)
    ep._register_exit_model(registry, {
        "mfe_model": None, "mae_model": None, "feature_names": ["a"], "n_samples": 1000,
        "metrics": {"mfe_holdout_mae": mfe, "mae_holdout_mae": 1.53}, "trained_at": "2026-12-27T06:00:00"})
    assert os.path.exists(ep.EXIT_MODEL_PATH) is replaced
    assert ("LEAKED BASELINE" in (_live_row(registry, "exit_policy")["notes"] or "")) is replaced


class _Fixed:
    def predict_proba(self, X):
        return np.tile([0.3, 0.7], (len(X), 1))


@pytest.mark.parametrize("trained_at,shown", [(BEFORE, None), (AFTER, 0.7)])
def test_a_leaked_breakout_model_shows_a_blank_not_a_probability(registry, monkeypatch, tmp_path, trained_at, shown):
    for day, p in (("2026-12-24", 0.6), ("2026-12-25", 0.8)):
        registry.execute("INSERT INTO confluence_signals (symbol, computed_at, confluence_score, conviction_level, ml_breakout_probability) "
                         "VALUES ('TCS', CAST(? AS timestamptz), 50, 'WATCH', ?)", (f"{day}T18:00:00+00:00", p))
    _active(registry, "confluence_ml", trained_at)
    path = tmp_path / "m.pkl"
    path.write_bytes(pickle.dumps(_Fixed()))
    monkeypatch.setattr(cme, "MODEL_PATH", str(path))
    cme.update_probabilities(registry)
    got = [r[0] for r in registry.execute(
        "SELECT ml_breakout_probability FROM confluence_signals ORDER BY computed_at").fetchall()]
    assert got == [0.6, shown]   # only the batch the page reads is touched
