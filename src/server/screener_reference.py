"""Single reviewed reference for screener horizon and descriptive bias (AF-20261210-06).

`config/screener_reference.csv` is the one file to consult for what a screener means. Regenerate it with
`python scripts/build_screener_reference.py`; the columns are:

  live_horizon / live_bias   what screener_catalog stores today
  reviewed_horizon           canonical horizon (intraday, swing, positional, long_term)
  reviewed_bias              what the screener's own condition says, from screenerSemantics.json
  scoring_bias               what the rankers use. Equals live_bias until a dated out-of-sample
                             measurement shows a correction ranks better: the 2026-11-27 replay
                             (AF-20261126-11) found name-faithful intraday labels HARMFUL, because
                             intraday returns are reversal-driven
  status                     reviewed / horizon_unreviewed ; bias_unreviewed when no policy rule fires
"""
import csv
import re
from pathlib import Path

REFERENCE_PATH = Path(__file__).parent / 'config/screener_reference.csv'

CANONICAL_HORIZONS = ('intraday', 'swing', 'positional', 'long_term')
# Legacy catalog vocabulary. unified_ranker.HORIZON_MULT already scores these identically.
HORIZON_ALIASES = {'short_term': 'swing', 'medium_term': 'positional'}

# A one-day event is not a multi-day setup: the condition is true for the session it was seen in.
_EVENT = re.compile(
    r'\btoday\b|\b(1|5|10|15|30|60)[ -]?min\b|\bintraday\b|\bgap (up|down)\b|'
    r'\b(upper|lower) circuit\b|\bopening\b',
    re.I,
)


def canonical_horizon(horizon):
    h = (horizon or '').strip().lower()
    return HORIZON_ALIASES.get(h, h) or None


def review_horizon(name, live_horizon):
    """(reviewed_horizon, status, reason). Only the event rule is a review; the rest is vocabulary."""
    live = canonical_horizon(live_horizon)
    if _EVENT.search(name or ''):
        return 'intraday', 'reviewed', 'condition describes a single-session event'
    return live, 'horizon_unreviewed', 'vocabulary normalised only'


def load_reference(path=REFERENCE_PATH):
    with open(path, newline='', encoding='utf-8') as fh:
        return {(r['source'].lower(), r['screener_id']): r for r in csv.DictReader(fh)}


_DIRECTIONAL = ('bullish', 'bearish')
# Technical-indicator conventions (overbought, oversold, crossovers) are disputed, not wrong; the repo's
# measured rules own them (AF-20260829-11), so only the other categories may move to or from neutral.
_CONVENTION_CATEGORIES = ('technical', 'technical_breakout', 'technical_trend', 'technical_reversal', 'volatility')


def bias_override(row):
    """Corrected bias for a reference row, or None to leave the label alone.

    Intraday screeners are never corrected (the 2026-11-27 replay read HARMFUL: intraday returns are
    reversal-driven). A bullish<->bearish flip is applied in every other category; a move to or from
    neutral only outside indicator conventions. A bearish risk flag is never weakened.
    """
    live, reviewed = row['live_bias'], row['reviewed_bias']
    if live == reviewed or row['status'] == 'bias_unreviewed':
        return None
    if 'intraday' in (row['live_horizon'], row['reviewed_horizon']):
        return None
    if row['category'] == 'risk_red_flags' and live == 'bearish':
        return None
    flip = live in _DIRECTIONAL and reviewed in _DIRECTIONAL
    if not flip and row['category'] in _CONVENTION_CATEGORIES:
        return None
    return reviewed


def lapsed_symbols(stored: set, scored: set) -> set:
    """Stored symbols absent from this run; empty when the run covers under half of what is stored."""
    if len(stored) >= 10 and len(scored & stored) < len(stored) * 0.5:
        return set()
    return stored - scored
