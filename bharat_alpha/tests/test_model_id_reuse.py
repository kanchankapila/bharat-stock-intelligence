"""AF-20261204-02: a retrain on an already-registered label window (after a data repair) reused the id: it
overwrote the served .joblib, `INSERT ... ON CONFLICT DO NOTHING` kept the old report, and `decide()` on a
champion returned the stored verdict, so the served file was a bundle that never went through the gate."""
import inspect

from psycopg.types.json import Jsonb


def _register(conn, model_id, status='champion'):
    with conn.cursor() as cur:
        cur.execute("""INSERT INTO alpha.model(model_id, horizon, feature_set, label, params, train_start, train_end,
                                               cv_report, status, artifact_path)
                       VALUES (%s, 5, 'f', 'l', %s, '2026-01-01', '2026-11-23', %s, %s, 'x')""",
                    (model_id, Jsonb({}), Jsonb({}), status))
    conn.commit()


def test_a_registered_id_is_never_reused(conn):
    from bharat_alpha.modeling.train import unused_model_id
    mid = "h5-20261123-84006515cb-7c2295e5"
    assert unused_model_id(conn, mid) == mid
    _register(conn, mid)
    assert unused_model_id(conn, mid) == mid + "-r2"
    _register(conn, mid + "-r2", "candidate")
    assert unused_model_id(conn, mid) == mid + "-r3"


def test_both_trainers_pick_the_id_before_writing_the_artifact():
    from bharat_alpha.modeling import train
    from bharat_alpha.session import model
    for fn in (train.train_model, model.train_session_model):
        src = inspect.getsource(fn)
        assert "unused_model_id(" in src, fn.__qualname__
        assert src.index("unused_model_id(") < src.index("dump_bundle("), fn.__qualname__


def test_a_model_built_on_other_feature_definitions_never_serves(conn):
    """AF-20261229-09: a corrected feature changes what the inputs mean, so the old champion must stop scoring."""
    from bharat_alpha.features import FEATURE_SET_VERSION
    from bharat_alpha.modeling.registry import serving_model
    _register(conn, "old-champion")                                     # feature_set 'f'
    assert serving_model(conn, 5) == (None, "unvalidated")
    _register(conn, "new", "rejected")
    with conn.cursor() as cur:
        cur.execute("UPDATE alpha.model SET feature_set=%s WHERE model_id='new'", (FEATURE_SET_VERSION,))
    conn.commit()
    model, status = serving_model(conn, 5)
    assert (model["model_id"], status) == ("new", "unvalidated")
