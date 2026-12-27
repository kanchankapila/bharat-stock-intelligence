"""AF-20261226-31: re-grade every stored unified_signal_outcomes row that has a return, with the resolver's OWN
grading (outcome_resolver._resolve_unified_batch with `keys=` and `sink=`), after a change to the grading rule.

Two steps, because grading takes hours and must not hold a write transaction open:
  1. --grade-to FILE   grades into a JSON-lines file and writes nothing to the database. Re-run it to resume.
  2. --results FILE    compares that file with the stored rows; dry-run unless --apply.
Left alone: a row whose new result is PENDING, one the resolver skips, and one graded on 15-minute bars that would now
be graded on daily bars (lost precision, not a correction). Each graded row also keeps what the old stop rule gives on
the same bars, so the report separates the rule from prices that changed since the row was stored. computed_at is kept, and the UPDATE only
touches a row whose stored fields still equal the ones written to the rollback CSV.

    python scripts/repair/regrade_unified_outcomes.py --grade-to backups/regrade.jsonl
    python scripts/repair/regrade_unified_outcomes.py --results backups/regrade.jsonl
    ... --apply --dump-path backups/uso_pre.dump --rollback-prefix backups/regrade_pre
With --table recommendation_log it does the same for that table (resolved_at is kept).
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import time
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import parser, run  # noqa: E402
from regrade_outcomes_after_sweep import (CHUNK, STORED_OUTCOMES, UNI_FIELDS, _update_op, row_same,  # noqa: E402
                                          write_rollback)
import outcome_resolver as R  # noqa: E402

FIELDS = UNI_FIELDS + [("exit_time", 14, "t")]
KEYS = ["id", "symbol", "signal_date", "horizon"]
REC = "recommendation_log"                         # stands where the horizon stands in a results file
REC_FIELDS = [("outcome", 0, "s"), ("actual_exit_price", 1, "n"), ("actual_return_pct", 2, "n")]
OP_ROWS = 20000


def read_results(path):
    """Yields (horizon, ids asked for, graded params) per finished chunk; a line cut short by a crash is skipped."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            yield r["h"], r["ids"], r["rows"]


class _Graded(list):
    """The resolver's sink: each row's upsert parameters plus [new gross, old-rule gross, direction] from the wrapped
    simulate_exit (None for a row without bars, which never calls it)."""
    last = (None, None, None)

    def append(self, params):
        super().append(list(params) + list(self.last))
        self.last = (None, None, None)


def grade_chunk(conn, h, ids):
    """The resolver swallows a failed 15-minute-bar or dividend read and grades without it; here that fails the chunk."""
    sink, errors = _Graded(), []
    sim, intra, one = R.simulate_exit, R._intraday_bars, R.query_one

    def simulate(bars, **kw):
        out = sim(bars, **kw)
        sink.last = (out[3], sim([b[:4] for b in bars], **kw)[3], kw.get("direction", "long"))
        return out

    def watched(fn):
        def call(*a, **kw):
            try:
                return fn(*a, **kw)
            except Exception as exc:
                errors.append(exc)
                raise
        return call

    R.simulate_exit, R._intraday_bars, R.query_one = simulate, watched(intra), watched(one)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            if h == REC:
                R.resolve_recommendation_log(conn, keys=ids, sink=sink)
            else:
                R._resolve_unified_batch(conn, horizon_days=h, keys=ids, sink=sink)
    finally:
        R.simulate_exit, R._intraday_bars, R.query_one = sim, intra, one
    if errors:
        raise RuntimeError(f"{len(errors)} reads failed while grading h={h}, first: {errors[0]!r}")
    return sink


def graded_ids(conn, table):
    """[(horizon, ids)] of the rows that hold a grade."""
    if table == REC:
        return [(REC, [int(r[0]) for r in conn.execute(
            f"SELECT id FROM recommendation_log WHERE outcome IN {STORED_OUTCOMES} AND actual_return_pct IS NOT NULL "
            "ORDER BY signal_date DESC, id").fetchall()])]
    # Stop exits first: they are the rows the changed rule reaches, if the run is cut short.
    return [(int(h), [int(r[0]) for r in conn.execute(
        f"SELECT unified_signal_id FROM unified_signal_outcomes WHERE horizon_days = ? AND outcome IN {STORED_OUTCOMES} "
        "AND return_pct IS NOT NULL ORDER BY CASE WHEN exit_reason IN ('STOP_LOSS','TRAILING_STOP') THEN 0 ELSE 1 END, "
        "signal_date DESC, unified_signal_id", (int(h),)).fetchall()])
        for (h,) in map(tuple, conn.execute("SELECT DISTINCT horizon_days FROM unified_signal_outcomes ORDER BY 1 DESC").fetchall())]


def grade_to(conn, path, max_chunks=None, table=None):
    done = set()
    for h, ids, _ in read_results(path):
        done.update((h, i) for i in ids)
    with open(path, "a", encoding="utf-8") as f:
        f.write("\n")                                         # closes a line a crash cut short
        for h, ids in graded_ids(conn, table):
            todo = [i for i in ids if (h, i) not in done]
            print(f"h={h}: {len(todo)} of {len(ids)} left to grade", flush=True)
            for i in range(0, len(todo), CHUNK):
                if max_chunks is not None and max_chunks <= 0:
                    return
                max_chunks = None if max_chunks is None else max_chunks - 1
                sink = grade_chunk(conn, h, todo[i:i + CHUNK])
                conn.rollback()                               # read-only: do not hold a snapshot for hours
                for cache in (R._ATR_CACHE, R._CLOSES_CACHE, R._VOLTHRESH_CACHE):
                    cache.clear()
                f.write(json.dumps({"h": h, "ids": todo[i:i + CHUNK], "rows": sink}, default=str) + "\n")
                f.flush()
                print(f"{time.strftime('%H:%M:%S')} h={h}: {min(i + CHUNK, len(todo))}/{len(todo)}", flush=True)


def stored(conn, h, ids):
    names = KEYS + [f[0] for f in FIELDS]
    return {int(r[0]): dict(zip(names, tuple(r))) for r in conn.execute(
        "SELECT unified_signal_id, symbol, signal_date::text, horizon_days, entry_price, check_date::text, exit_price, outcome, "
        "return_pct, exit_reason, intraday_max_return_pct, intraday_min_return_pct, exit_time::text "
        f"FROM unified_signal_outcomes WHERE horizon_days = ? AND outcome IN {STORED_OUTCOMES} "
        "AND unified_signal_id = ANY(CAST(? AS bigint[]))", (h, ids)).fetchall()}


def stat_lines(stats, name):
    return [f"{name.format(k)}: {s[0]} rows; stored -> old rule on today's prices -> new rule: wins "
            + " -> ".join(f"{100 * w / s[0]:.2f}%" for w in s[1:4]) + ", average "
            + " -> ".join(f"{a / s[0]:+.3f}%" for a in s[4:]) for k, s in sorted(stats.items())]


def plan(conn, path, rollback_prefix=None, horizon=None, wrong_scale=frozenset()):
    upd, cnt, flips, stats = [], Counter(), Counter(), {}
    for h, ids, rows in read_results(path):
        if horizon is not None and h != horizon:
            continue
        old, new = stored(conn, h, ids), {int(p[0]): p for p in rows}
        for uid, o in old.items():
            n = new.get(uid)
            if n is None:
                cnt[f"h{h}: resolver gives no result, left alone"] += 1
                continue
            if n[8] == "PENDING" and (h, uid) not in wrong_scale:
                cnt[f"h{h}: regrade is PENDING, left alone"] += 1
                continue
            if o["exit_time"] is not None and n[14] is None and (h, uid) not in wrong_scale:
                cnt[f"h{h}: graded on 15-minute bars, now only daily bars, left alone"] += 1
                continue
            if n[9] is None:
                cnt[f"h{h}: new result has no return ({n[10]})"] += 1
            elif o["return_pct"] is not None:
                old_rule = n[9] - (n[15] - n[16])               # cost and dividend are the same under both rules
                s = stats.setdefault((h, n[17]), [0] * 7)
                s[0] += 1
                for j, v in enumerate((o["return_pct"], old_rule, n[9])):
                    s[1 + j] += v > 0
                    s[4 + j] += v
            if row_same(FIELDS, o, n):
                cnt[f"h{h}: unchanged"] += 1
                continue
            upd.append((o, n))
            cnt[f"h{h}: to update"] += 1
            if n[15] is not None and n[15] != n[16]:
                cnt[f"h{h}: to update, stop rule changes the result"] += 1
            if o["outcome"] != n[8]:
                flips[(o["outcome"], n[8])] += 1
    notes = [f"{k}: {v}" for k, v in sorted(cnt.items())]
    notes += stat_lines(stats, "h{0[0]} {0[1]}")
    notes.append(f"outcome changes: {sum(flips.values())} {dict(flips) or ''}")
    if rollback_prefix and upd:
        out = f"{rollback_prefix}_unified_signal_outcomes.csv"
        names = KEYS + [f[0] for f in FIELDS]
        write_rollback(out, names, [[o[k] for k in names] for o, _ in upd])
        notes.append(f"rollback CSV: {out} ({len(upd)} rows)")
    return [_update_op("unified_signal_outcomes", "unified_signal_outcomes", FIELDS, None,
                       "e.unified_signal_id = v.i AND e.horizon_days = v.h", part,
                       [("i", [o["id"] for o, _ in part], "bigint"), ("h", [o["horizon"] for o, _ in part], "bigint")])
            for part in (upd[i:i + OP_ROWS] for i in range(0, len(upd), OP_ROWS))], notes


def plan_rec(conn, path, rollback_prefix=None):
    names = ["id", "symbol", "signal_date", "horizon"] + [f[0] for f in REC_FIELDS]
    upd, cnt, flips, stats = [], Counter(), Counter(), {}
    for _, ids, rows in read_results(path):
        new = {int(p[3]): p for p in rows}
        for r in conn.execute(
                "SELECT id, symbol, signal_date::text, horizon_days, outcome, actual_exit_price, actual_return_pct FROM recommendation_log "
                f"WHERE outcome IN {STORED_OUTCOMES} AND actual_return_pct IS NOT NULL AND id = ANY(CAST(? AS bigint[]))", (ids,)).fetchall():
            o = dict(zip(names, tuple(r)))
            n = new.get(int(o["id"]))
            if n is None or n[0] == "PENDING" or n[2] is None:
                cnt["no new grade, left alone"] += 1
                continue
            s = stats.setdefault(o["horizon"], [0] * 7)
            s[0] += 1
            for j, v in enumerate((o["actual_return_pct"], n[2] - (n[4] - n[5]), n[2])):
                s[1 + j] += v > 0
                s[4 + j] += v
            if row_same(REC_FIELDS, o, n):
                cnt["unchanged"] += 1
                continue
            upd.append((o, n))
            cnt["to update"] += 1
            cnt["to update, stop rule changes the result"] += n[4] != n[5]
            if o["outcome"] != n[0]:
                flips[(o["outcome"], n[0])] += 1
    notes = [f"{k}: {v}" for k, v in sorted(cnt.items()) if v] + stat_lines(stats, "h{}")
    notes.append(f"outcome changes: {sum(flips.values())} {dict(flips) or ''}")
    if rollback_prefix and upd:
        out = f"{rollback_prefix}_{REC}.csv"
        write_rollback(out, names, [[o[k] for k in names] for o, _ in upd])
        notes.append(f"rollback CSV: {out} ({len(upd)} rows)")
    return [_update_op(REC, REC, REC_FIELDS, None, "e.id = v.i", part, [("i", [o["id"] for o, _ in part], "bigint")])
            for part in (upd[i:i + OP_ROWS] for i in range(0, len(upd), OP_ROWS))], notes


def main(argv=None, conn=None) -> int:
    ap = parser(__doc__)
    ap.add_argument("--grade-to", help="grade into this JSON-lines file (no database write); re-run to resume")
    ap.add_argument("--results", help="a finished --grade-to file")
    ap.add_argument("--horizon", type=int, help="plan and apply this horizon only")
    ap.add_argument("--table", choices=["unified_signal_outcomes", REC], default="unified_signal_outcomes")
    ap.add_argument("--max-chunks", type=int, help="stop --grade-to after this many chunks (a trial run)")
    ap.add_argument("--wrong-scale", help="JSON list of [horizon, unified_signal_id] whose 15-minute bars were on another price "
                                          "scale: these do take the daily grade (AF-20261227-24)")
    ap.add_argument("--rollback-prefix", help="write the stored pre-state of every row to update (required with --apply)")
    args = ap.parse_args(argv)
    if bool(args.grade_to) == bool(args.results) or (args.grade_to and args.apply):
        ap.error("give either --grade-to or --results; --apply goes with --results")
    if args.apply and not args.rollback_prefix:
        ap.error("--apply requires --rollback-prefix")
    if args.grade_to:
        own = conn is None
        if own:
            from db_compat import connect
            conn = connect()
        try:
            grade_to(conn, args.grade_to, args.max_chunks, args.table)
        finally:
            if own:
                conn.close()
        return 0
    if args.table == REC:
        return run(args, conn, lambda c: plan_rec(c, args.results, args.rollback_prefix))
    listed = set()
    if args.wrong_scale:
        with open(args.wrong_scale, encoding="utf-8") as f:
            listed = {tuple(k) for k in json.load(f)}
    return run(args, conn, lambda c: plan(c, args.results, args.rollback_prefix, args.horizon, listed))


if __name__ == "__main__":
    sys.exit(main())
