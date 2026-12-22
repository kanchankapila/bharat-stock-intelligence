"""AF-20261221-14 step 3: grade the ranking under each weight arm with the project's own functions. READ-ONLY.

From src/server:  ../../backend-python/venv/Scripts/python.exe <path>/grade.py <replay.csv> [since]
"""
import os, sys
os.environ["PGOPTIONS"] = "-c default_transaction_read_only=on"
sys.path.insert(0, os.getcwd())
import numpy as np, pandas as pd
import accuracy_scorecard as C, accuracy_shadow_arms as A, forward_test_report as F
import ranker_challenger_gate as G
import signal_eval as E
from db_compat import connect

ARMS = ["as_read", "all_one", "own_sector", "random"]
path, since = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "2026-08-10")
r = pd.read_csv(path, parse_dates=["date"])
hit = r[r.has_patterns == 1]
rep = float((hit.stored == hit.as_read).mean()) if len(hit) else float("nan")
print(f"replay reproduces {rep:.1%} of {len(hit):,} stored pattern scores (bar: 95%)")
if not rep >= 0.95:
    print("STATUS: INVALID, the replay does not reproduce production; do not read anything below")

con = connect()
sessions = F.load_sessions(con)
calls = F.apply_protocol_start(F.latest_call_per_session(C.load_history(con, since), sessions), since)
# unified_ranker._get_technical_scores: mean signal_score over the last 3 sessions, percentile over every symbol.
# reblend() re-ranks within the session, so the raw mean is enough here.
rd = sorted(r.date.unique())
for a in ARMS[:3]:
    wide = r.pivot_table(index="date", columns="symbol", values=a).reindex(rd)
    m = wide.rolling(3, min_periods=1).mean().stack().rename("t").reset_index().rename(columns={"date": "session"})
    s = calls[["symbol", "session"]].merge(m, on=["symbol", "session"], how="left")["t"].to_numpy()
    calls[a] = A.reblend(calls.assign(technical_score=np.where(calls.technical_score.notna(), s, np.nan)), drop=("ml",))
    calls[f"tech_{a}"] = s
calls["random"] = A.random_control(calls.assign(unified_score=calls["all_one"]))
d = calls.groupby("session").apply(lambda g: pd.Series({
    "rank_corr": g.as_read.corr(g.all_one, method="spearman"),
    "top10_overlap": len(set(g.nlargest(max(1, len(g) // 10), "as_read").symbol) & set(g.nlargest(max(1, len(g) // 10), "all_one").symbol)) / max(1, len(g) // 10),
    "changed": float((g.tech_as_read != g.tech_all_one).mean())}))
print("\nDOES IT CHANGE THE RANKING? as_read against all_one, mean per session")
print(d.mean().round(4).to_string())
if (calls.as_read.fillna(-1) == calls.all_one.fillna(-1)).all():
    print("as_read and all_one are identical: the learned weights never reach the score. Only own_sector (what a repaired reader would do) is informative below.")

for floor in (5e7, 1e8):
    p = F.build_panel(con, calls, sessions, [1, 5, 10, 21], floor)
    print(f"\n=== traded value floor Rs {floor / 1e7:.0f} cr ===")
    for h in (5, 1, 10, 21):
        ic = {a: A.session_ic(p, p[a], p[f"fwd_{h}"], date_col="date") for a in ARMS}
        books = {}
        for a in ARMS:
            for c in (0.003, 0.005):
                b = E.turnover_book(p, a, f"fwd_{h}", step=h, cost_rt=c)
                books[a, c] = E.book_summary(b).get("net_excess", float("nan")) * 100
        for a in ARMS:
            line = f"h{h:<2} {a:<10} IC {ic[a].mean():+.4f}  top-decile net excess {books[a, .003]:+.2f}% / {books[a, .005]:+.2f}% (0.30 / 0.50 cost)"
            if a != "all_one":
                x = (ic[a] - ic["all_one"]).dropna()
                q = E.calibrated_nw(x, h); eff = len(x) / h
                line += f"  | minus all_one: {x.mean():+.4f}, p {q['p_cal']:.3f}, halves {x.iloc[:len(x)//2].mean():+.4f}/{x.iloc[len(x)//2:].mean():+.4f}, eff dates {eff:.1f}{' LOW-DATA' if eff < G.PROTOCOL['min_eff_dates'] else ''}"
            print(line + ("   <- PRIMARY" if h == 5 and floor == 5e7 and a == "as_read" else ""))
con.close()
