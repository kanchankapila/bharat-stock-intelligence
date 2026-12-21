"""Does morning order flow confirm a Buy rating? Reader of the frozen test in
docs/audits/2026-12-21-orderflow-confirmation-preregistration.md (AF-20261221-07). Read-only.

    backend-python/venv/Scripts/python.exe scripts/orderflow_confirmation_report.py

"Chained with the close-to-close ratio" is read as: (15:14 price / entry) x (next close / that close) - 1.
"""
import os
import sys
from collections import defaultdict
from statistics import mean

DATES_TO_READ = 60
MIN_MINUTES = 50
FIRST, ENTRY, LAST = "09:15", "10:14", "15:15"


def evaluate(minutes, ratings, ratios):
    """minutes: (symbol, day, 'HH:MM' IST, buy_qty, sell_qty, last_price) rows. Returns {day: (same_day, next_day)}."""
    by_name = defaultdict(list)
    for symbol, day, *row in minutes:
        by_name[(day, symbol)].append(row)

    days = defaultdict(list)
    for (day, symbol), rows in by_name.items():
        rows.sort(key=lambda r: r[0])
        window = [r for r in rows if FIRST <= r[0] <= ENTRY]
        buy, sell = sum(r[1] for r in window), sum(r[2] for r in window)
        entry = next((r[3] for r in window if r[0] == ENTRY and r[3]), None)
        later = [r[3] for r in rows if ENTRY < r[0] < LAST and r[3]]
        if len(window) < MIN_MINUTES or not (buy + sell) or not entry or not later:
            continue
        gross = later[-1] / entry
        ratio = ratios.get((symbol, day))
        days[day].append((ratings.get((day, symbol)), buy > sell, gross - 1, gross * ratio - 1 if ratio else None))

    def statistic(names, col):
        have = [n for n in names if n[col] is not None]
        if not have:
            return None
        market = mean(n[col] for n in have)
        split = []
        for classes in (("Strong Buy", "Buy"), ("Hold",)):
            sides = [[n[col] - market for n in have if n[0] in classes and n[1] is c] for c in (True, False)]
            if not all(sides):
                return None
            split.append(mean(sides[0]) - mean(sides[1]))
        return split[0] - split[1]

    out = {}
    for day, names in days.items():
        same_day = statistic(names, 2)
        if same_day is not None:
            out[day] = (same_day, statistic(names, 3))
    return out


def report(stats):
    """The result is read once, on the first DATES_TO_READ usable dates."""
    if len(stats) < DATES_TO_READ:
        return f"{len(stats)} of {DATES_TO_READ} usable dates. The result is not read before {DATES_TO_READ}."
    from scipy.stats import ttest_1samp

    first = [stats[d] for d in sorted(stats)[:DATES_TO_READ]]
    lines = []
    for label, col in (("(a) same-day close, primary", 0), ("(b) next close, secondary", 1)):
        values = [v[col] for v in first if v[col] is not None]
        if len(values) < 2:
            lines.append(f"{label}: too few dates (n={len(values)})")
            continue
        t, p = ttest_1samp(values, 0.0)
        lines.append(f"{label}: n={len(values)} mean={mean(values):+.4%} t={t:.2f} p={p:.3f} (two-sided)")
    return "\n".join(lines)


def main() -> int:
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "server"))
    from db_compat import connect, iter_rows

    conn = connect()
    conn.execute("SET TRANSACTION READ ONLY")
    conn.execute("SET LOCAL statement_timeout = '300s'")
    minutes = list(iter_rows(
        conn,
        """SELECT symbol, to_char(minute AT TIME ZONE 'Asia/Kolkata', 'YYYY-MM-DD'),
                  to_char(minute AT TIME ZONE 'Asia/Kolkata', 'HH24:MI'), buy_qty, sell_qty, last_price
             FROM orderflow_minute WHERE source = 'heatcharting'""",
    ))
    days = sorted({m[1] for m in minutes})
    ratings, ratios = {}, {}
    for day in days:
        # The latest ranking run written before the open. computed_at is only a date, so it cannot say this.
        rows = conn.execute(
            """SELECT symbol, classification FROM unified_recommendations_history
                WHERE generated_at = (SELECT max(generated_at) FROM unified_recommendations_history
                                       WHERE generated_at < CAST(? AS timestamptz))""",
            (f"{day} 09:15:00+05:30",),
        ).fetchall()
        ratings.update({(day, s): c for s, c in rows})
    if days:
        symbols = sorted({m[0] for m in minutes})
        rows = conn.execute(
            f"""SELECT symbol, date::text, next_close / close FROM (
                 SELECT symbol, date, close, is_suspect,
                        lead(close) OVER w AS next_close, lead(is_suspect) OVER w AS next_suspect
                   FROM stock_ohlcv WHERE symbol IN ({','.join('?' * len(symbols))}) AND date >= ?
                 WINDOW w AS (PARTITION BY symbol ORDER BY date)) x
                WHERE close > 0 AND next_close > 0
                  AND COALESCE(is_suspect, 0) = 0 AND COALESCE(next_suspect, 0) = 0""",
            (*symbols, days[0]),
        ).fetchall()
        ratios = {(s, d): float(r) for s, d, r in rows}
    conn.close()
    print(report(evaluate(minutes, ratings, ratios)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
