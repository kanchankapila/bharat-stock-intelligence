"""AF-20261204-01: reclassify stored nse_pr_bc rows with the fixed parser, then re-flag and re-derive from
2026-09-29 (first native bar). Default is a preview that ROLLS BACK; --apply commits. --full re-derives over
all history (2026-12-04: the new-basis guard drops TVVISION 2023-10-12; DEMERGER events become 'demerger'). Run from bharat_alpha/
with U = the main Postgres URL."""
import datetime as dt
import os
import sys

import psycopg
from psycopg.types.json import Jsonb

sys.path.insert(0, "src")
from bharat_alpha.db import read_df  # noqa: E402
from bharat_alpha.ingest.sources.nse_pr import classify_purpose  # noqa: E402
from bharat_alpha.marketdata import derive_adjustments, flag_suspect_bars, load_panel  # noqa: E402

START = dt.date(2026, 9, 29)
SYM = ("coalesce((select symbol from alpha.symbol_history h where h.instrument_id = x.instrument_id "
       "order by valid_to desc nulls first limit 1), x.instrument_id::text)")
ADJ = f"select x.instrument_id, x.ex_date, round(x.factor::numeric, 4)::float8, x.source, {SYM} from alpha.adjustment x"
SUS = f"select x.instrument_id, x.trade_date, {SYM} from alpha.daily_bar x where x.is_suspect and x.trade_date >= '2026-09-29'"
apply = "--apply" in sys.argv

c = psycopg.connect(os.environ["U"].rsplit("/", 1)[0] + "/bharat_alpha")
c.execute("SET statement_timeout = '600s'")
try:
    adj0 = {(r[0], r[1]): r for r in c.execute(ADJ).fetchall()}
    sus0 = {(r[0], r[1]): r for r in c.execute(SUS).fetchall()}
    rows = c.execute("select instrument_id, event_date, event_type, detail->>'purpose' from alpha.corporate_event "
                     "where source = 'nse_pr_bc' and event_type = 'other'").fetchall()
    changed = 0
    for iid, day, kind, purpose in rows:
        new_kind, factor = classify_purpose(purpose or "")
        if new_kind == kind:
            continue
        changed += c.execute(
            "update alpha.corporate_event set event_type = %s, detail = detail || %s "
            "where source = 'nse_pr_bc' and instrument_id = %s and event_date = %s and event_type = %s",
            (new_kind, Jsonb({"expected_factor": factor}), iid, day, kind)).rowcount
        print("reclassified", iid, day, kind, "->", new_kind, factor, "|", purpose)
    print("events reclassified:", changed)
    print("suspect flags changed:", flag_suspect_bars(c, START))
    print("adjustments upserted:", derive_adjustments(c, None if "--full" in sys.argv else START))
    adj1 = {(r[0], r[1]): r for r in c.execute(ADJ).fetchall()}
    sus1 = {(r[0], r[1]): r for r in c.execute(SUS).fetchall()}
    print("adjustments", len(adj0), "->", len(adj1))
    for k in sorted(adj1.keys() - adj0.keys(), key=lambda k: k[1]):
        print(" added  ", adj1[k][4], k[1], adj1[k][2], adj1[k][3])
    for k in adj0.keys() - adj1.keys():
        print(" REMOVED", adj0[k][4], k[1], adj0[k][2], adj0[k][3])
    for k in adj1.keys() & adj0.keys():
        if adj1[k][2] != adj0[k][2]:
            print(" CHANGED", adj1[k][4], k[1], adj0[k][2], "->", adj1[k][2])
    print("unflagged:", sorted((sus0[k][2], str(k[1])) for k in sus0.keys() - sus1.keys()))
    print("newly flagged:", sorted((sus1[k][2], str(k[1])) for k in sus1.keys() - sus0.keys()))
    panel = load_panel(c, dt.date(2026, 9, 1), dt.date(2026, 12, 3))
    for k in sorted(adj1.keys() - adj0.keys(), key=lambda k: k[1]):
        x = panel.close[k[0]].ffill().pct_change()
        print(" panel largest fall since 09-01", adj1[k][4], round(float(x.min()), 3), x.idxmin().date())
    if apply:
        c.commit()
        print("COMMITTED")
finally:
    c.rollback()
    c.close()
