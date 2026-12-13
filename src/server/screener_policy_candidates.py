"""Screener oscillator-label policy (AF-20261213-04) and benchmark candidate (AF-20261213-05).

`measured_oscillator_bias` and `apply_oscillator_policy` are WIRED (2026-12-13, owner approval after the
pre-registered replay read SHIP: docs/audits/2026-12-13-screener-oscillator-policy-preregistration.md).
`date_mean_benchmark` / `excess_outcome` are NOT wired: a display/label decision, see AF-20261213-05.
Tests: tests/test_screener_policy_candidates.py.
"""
import re
from collections import defaultdict

from nlp_engine import NLPScreenerInference

_EXTREME = re.compile(r'\b(?:oversold|overbought)\b')


def measured_oscillator_bias(name):
    """'bearish' for oversold, 'neutral' for overbought (nlp_engine's 5-year backtest: oversold
    t=-4.26 negative in 6 of 6 years, overbought t=-0.18), None for any other screener."""
    t = (name or '').lower()
    return NLPScreenerInference.domain_override(t) if _EXTREME.search(t) else None


def date_mean_benchmark(rows):
    """{date: mean return} over distinct (symbol, date) of (symbol, date, ret) rows.

    Phase B benchmarks against Nifty, but screened stocks are an equal-weight broad universe:
    2026-05-30..11-11 Nifty's 20d mean was -0.99% against +0.97% for the screened stocks, so a
    stock merely matching its universe read as a WIN. The same-date universe has no such offset.
    """
    seen = {(s, d): r for s, d, r in rows}
    by_date = defaultdict(list)
    for (_, d), r in seen.items():
        by_date[d].append(r)
    return {d: sum(v) / len(v) for d, v in by_date.items()}


def excess_outcome(ret, benchmark, band=0.5):
    """WIN/LOSS/NEUTRAL on the same +-0.5pp band Phase B uses against Nifty."""
    diff = ret - benchmark
    return 'WIN' if diff > band else ('LOSS' if diff < -band else 'NEUTRAL')


def apply_oscillator_policy(con):
    """Set oversold/overbought rows of screener_master and screener_catalog to the measured label.

    Narrow on purpose: no other name is touched, so a hand correction elsewhere survives. Returns rows changed.
    """
    changed = 0
    for table, id_col, name_col, col in (('screener_master', 'scan_id', 'name', 'inferred_sentiment'),
                                         ('screener_catalog', 'screener_id', 'screener_name', 'signal_bias')):
        rows = con.execute(f"SELECT {id_col} AS i, source AS s, {name_col} AS n, {col} AS b FROM {table} "
                           f"WHERE LOWER({name_col}) LIKE '%oversold%' OR LOWER({name_col}) LIKE '%overbought%'").fetchall()
        for r in rows:
            new = measured_oscillator_bias(r['n'])
            if new and new != r['b']:
                con.execute(f"UPDATE {table} SET {col} = ? WHERE {id_col} = ? AND LOWER(source) = LOWER(?)",
                            (new, r['i'], r['s']))
                changed += 1
    return changed
