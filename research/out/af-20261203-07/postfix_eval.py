"""Post-adjacency-fix walk-forward + gate for h5, h21, s1. register=False on a read-only connection:
nothing is written to alpha.model or artifacts/. (A registered rerun of the same window reuses the model id.)"""
import datetime as dt
import json
import sys

sys.path.insert(0, "src")
from bharat_alpha.db import connect, jsonable, read_df  # noqa: E402
from bharat_alpha.modeling.dataset import build_dataset  # noqa: E402
from bharat_alpha.modeling.gate import evaluate_gate  # noqa: E402
from bharat_alpha.modeling.train import train_model  # noqa: E402
from bharat_alpha.session.model import build_session_dataset, train_session_model  # noqa: E402

OUT = "../research/out/af-20261203-07/postfix_{}.json"


def save(name, model_id, report):
    v = evaluate_gate(report, None).as_dict()
    doc = jsonable({"model_id": model_id, "ensemble": report["ensemble"], "backtest": report["backtest"], "gate": v})
    with open(OUT.format(name), "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2)
    print(name, model_id, "passed" if v["passed"] else f"FAILED {v.get('failures')}", flush=True)


with connect() as conn:
    conn.read_only = True
    end = read_df(conn, "SELECT max(trade_date) d FROM alpha.trading_day").d[0]
    start = end - dt.timedelta(days=365 * 6)
    for h in (5, 21):
        print(dt.datetime.now().strftime("%H:%M:%S"), "train h", h, flush=True)
        r = train_model(conn, build_dataset(conn, start, end, h), register=False)
        save(f"h{h}", r.model_id, r.report)
        conn.rollback()
    print(dt.datetime.now().strftime("%H:%M:%S"), "train s1", flush=True)
    model_id, report, _, _ = train_session_model(conn, build_session_dataset(conn, start, end), register=False)
    save("s1", model_id, report)
print(dt.datetime.now().strftime("%H:%M:%S"), "done", flush=True)
