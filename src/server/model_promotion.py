"""
Shared champion/challenger model-promotion gate.

Seven training scripts (ml_ensemble.py, cs_ranker.py, confluence_ml_engine.py,
live_screener_ml_ranker.py, dl_engine.py, movement_predictor.py, breakout_classifier.py)
each independently decided whether a freshly trained model beats the currently active one
by enough margin to replace it. Six of the seven were found, one audit pass at a time
(Finding #17, 2026-07-28 full-stack audit), to be missing the gate entirely and had to be
retrofitted by hand -- because "does the new model beat the old one before I overwrite the
file" was never a shared, importable primitive. This is that primitive now.

Two call shapes exist across the seven sites, and BOTH are preserved here exactly rather
than merged into one "safer-looking" behavior, because the two sites that already do a
NaN/None check (movement_predictor.py, breakout_classifier.py) treat "no baseline yet" and
"invalid candidate metric" as different states on purpose (a NaN held-out AUC must never
auto-promote just because there happens to be no prior baseline to fail against). The other
five sites did not special-case a NaN candidate until 2026-11-17 (AF-20261029-94); the shared
helper now refuses a missing or non-finite candidate for all of them.
"""
import datetime
import math
from dataclasses import dataclass
from typing import Optional, Tuple


def clears_promotion_bar(candidate_metric: Optional[float], baseline_metric: Optional[float],
                          margin: float) -> bool:
    """The bare comparison used (inline, un-extracted) by ml_ensemble.py's clears_cv_bar,
    cs_ranker.py, confluence_ml_engine.py, dl_engine.py, and live_screener_ml_ranker.py:
    promote if there is no baseline yet, or the candidate beats it by >= margin.

    `baseline_metric` must already be resolved to plain None for "no baseline" -- callers
    whose baseline is a dict/row object (e.g. `baseline.get("test_auc")`) resolve that
    themselves before calling, so this function stays agnostic to each site's storage shape.
    A candidate whose metric is missing or non-finite never clears the bar, baseline or not
    (AF-20261029-94): until 2026-11-17 a NaN candidate with no baseline promoted, and +inf
    beat any baseline.
    """
    if not metric_is_usable(candidate_metric):
        return False
    return baseline_metric is None or candidate_metric >= baseline_metric + margin


def metric_is_usable(metric: Optional[float]) -> bool:
    """True when a metric was actually computed: not None, NaN or infinite."""
    return metric is not None and math.isfinite(metric)


def decide_promotion_with_nan_guard(candidate_metric: Optional[float],
                                     baseline_metric: Optional[float],
                                     margin: float,
                                     metric_name: str = "test AUC") -> Tuple[bool, Optional[str]]:
    """The NaN-guarded (candidate, baseline) -> (promote, refusal_reason) shape already
    duplicated identically between movement_predictor.py's _movement_promotion_decision and
    breakout_classifier.py's _breakout_promotion_decision. Unlike clears_promotion_bar above,
    this refuses to promote a NaN/None candidate even with no baseline to compare against --
    that was each of those two sites' existing, deliberate behavior (a held-out AUC that
    couldn't be computed at all must never be treated as "automatically better than nothing").
    """
    if candidate_metric is None or (isinstance(candidate_metric, float) and math.isnan(candidate_metric)):
        return False, (f"held-out {metric_name} is NaN (insufficient holdout data) -- cannot "
                        f"confirm this model is safe to promote.")
    if baseline_metric is None:
        return True, None
    if candidate_metric >= baseline_metric + margin:
        return True, None
    return False, (f"new held-out {metric_name} {candidate_metric:.4f} did not beat active "
                    f"model's {baseline_metric:.4f} + {margin} margin.")


# ── Staleness override ────────────────────────────────────────────────────────
#
# ml_ensemble.py originally built this as a local, one-off mechanism (2026-07-28 audit,
# model_registry id=26: a baseline's CV score became permanently unbeatable after a data
# leak feeding it was fixed -- every honest retrain rejected forever against a number that
# was never real). cs_ranker.py and confluence_ml_engine.py had no equivalent at all, which
# is exactly how the same class of deadlock recurred for them (2026-08-06: cs_ranker's and
# ensemble's active baselines were both found still pointing at pre-leak-fix runs, with every
# honest post-fix retrain rejected against them, and neither model's promotion gate had any
# way to recover on its own). Generalized here so all three (and any future model_registry
# consumer) share one implementation instead of each hand-rolling its own age/rejection math.

DEFAULT_STALENESS_MAX_DAYS = 7
DEFAULT_STALENESS_MAX_REJECTIONS = 10


def days_since(trained_at) -> float:
    """Age in days of a model_registry `trained_at` value (str or datetime). Handles the
    tz-aware-vs-naive mismatch Postgres introduces (it returns tz-aware UTC datetimes;
    datetime.now() is naive by default) -- comparing the two directly raises, which without
    this guard silently produced an age of 0.0 for every Postgres-backed caller."""
    try:
        if isinstance(trained_at, str):
            trained_at = datetime.datetime.fromisoformat(trained_at)
        now = datetime.datetime.now(trained_at.tzinfo) if trained_at.tzinfo else datetime.datetime.now()
        return (now - trained_at).total_seconds() / 86400.0
    except Exception:
        return 0.0


def rejections_since(conn, model_name: str, baseline_id: int) -> int:
    """How many candidates have been registered (and rejected, is_active=0) against the
    given model_name since baseline_id -- i.e. how many consecutive honest retrains have
    failed to beat the current baseline."""
    try:
        row = conn.execute(
            "SELECT COUNT(*) FROM model_registry WHERE model_name = ? "
            "AND is_active = 0 AND id > ?", (model_name, baseline_id)
        ).fetchone()
        return int(row[0]) if row and row[0] is not None else 0
    except Exception:
        # A failed SELECT on a shared Postgres connection leaves the transaction aborted --
        # every later query on the same conn fails with "current transaction is aborted"
        # until rolled back (this exact class of bug recurs across this codebase's history).
        try:
            conn.rollback()
        except Exception:
            pass
        return 0


def staleness_override_applies(baseline_trained_at, rejections: int,
                                max_days: float = DEFAULT_STALENESS_MAX_DAYS,
                                max_rejections: int = DEFAULT_STALENESS_MAX_REJECTIONS
                                ) -> Tuple[bool, float]:
    """A candidate stuck behind a stale baseline forever (e.g. the baseline's score was
    inflated by a leak/bug that's since been fixed, so nothing can ever clear the promotion
    margin over it again) gets auto-adopted once the baseline has gone unbeaten this long.
    This is a safety valve, not a relaxation of the promotion bar itself -- it only fires
    after sustained, repeated rejection (both conditions, not either).

    Returns (override_applies, age_days) -- age_days is always returned (even when the
    override doesn't apply) so callers can log/report it regardless of outcome."""
    age_days = days_since(baseline_trained_at)
    return (age_days >= max_days and rejections >= max_rejections), age_days


def file_staleness_override_applies(baseline_metrics: dict | None,
                                     max_days: float = DEFAULT_STALENESS_MAX_DAYS,
                                     max_rejections: int = DEFAULT_STALENESS_MAX_REJECTIONS
                                     ) -> Tuple[bool, float, int]:
    """Same safety valve as staleness_override_applies(), for the engines whose promotion
    gate persists to a local pickle/JSON file instead of model_registry (ml-promotion-gate-
    review, 2026-08-14: dl_engine.py, live_screener_ml_ranker.py, breakout_classifier.py,
    flyer_classifier.py, movement_predictor.py) -- rejections_since() needs a Postgres
    model_registry connection these files don't have, so they had no equivalent self-healing
    path at all: a stale baseline (e.g. inflated by a leak that's since been fixed) would
    reject every future honest retrain forever, same class of deadlock already found and
    fixed twice for the model_registry-backed engines (ensemble, cs_ranker).

    Rejection bookkeeping lives inside the baseline's own stored metrics dict:
    `first_rejected_at` (ISO string, set the first time a candidate is rejected against this
    exact baseline) and `rejection_count` (int, incremented on each subsequent rejection).
    The caller is responsible for writing the incremented fields back into the baseline
    file's metrics dict when a candidate is rejected, and for clearing both fields when a
    candidate IS promoted (the new baseline starts with a clean slate) -- this function only
    reads them and decides.

    Returns (override_applies, age_days, rejection_count) -- age_days/rejection_count are
    always returned (even when the override doesn't apply) so callers can log regardless of
    outcome. A baseline with no `first_rejected_at` yet (never been rejected) returns
    (False, 0.0, 0) -- age is meaningless before the first rejection is recorded."""
    if not baseline_metrics:
        return False, 0.0, 0
    rejection_count = int(baseline_metrics.get('rejection_count') or 0)
    first_rejected_at = baseline_metrics.get('first_rejected_at')
    if not first_rejected_at:
        return False, 0.0, rejection_count
    age_days = days_since(first_rejected_at)
    return (age_days >= max_days and rejection_count >= max_rejections), age_days, rejection_count


# ── Leaked training data ──────────────────────────────────────────────────────
#
# When each trainer stopped reading values from after the signal date (the commit time of its
# fix). A model trained earlier cannot defend itself in a promotion gate: its CV score is
# inflated, and the realized-edge reading grades a column that several such models wrote. Without
# this the leaked model stays live until ten honest retrains have been rejected against it.
# When another training leak is fixed, move that model's time forward in the same change.
TRAINING_LEAK_FIXED_AT = {
    'confluence_ml': datetime.datetime(2026, 12, 25, 7, 33, 17, tzinfo=datetime.timezone.utc),  # AF-20261225-21
    'ensemble': datetime.datetime(2026, 12, 25, 7, 36, 56, tzinfo=datetime.timezone.utc),       # AF-20261225-22
    'exit_policy': datetime.datetime(2026, 12, 25, 7, 36, 56, tzinfo=datetime.timezone.utc),    # AF-20261225-22
}
# A replacement still has to rank better than a coin toss.
CHANCE_AUC = 0.5


def trained_on_leaked_data(model_name: str, trained_at) -> bool:
    """True when a model_registry `trained_at` (str or datetime; naive means UTC) predates the
    fix of that model's training query. An unreadable or missing time counts as leaked: a model
    that cannot show it was trained on corrected data gets no protection."""
    fixed_at = TRAINING_LEAK_FIXED_AT.get(model_name)
    if fixed_at is None:
        return False
    if isinstance(trained_at, str):
        try:
            trained_at = datetime.datetime.fromisoformat(trained_at)
        except ValueError:
            return True
    if not isinstance(trained_at, datetime.datetime):
        return True
    if trained_at.tzinfo is None:
        trained_at = trained_at.replace(tzinfo=datetime.timezone.utc)
    return trained_at < fixed_at


# ── Realized-forward-edge gate ────────────────────────────────────────────────
#
# A promotion gate built on a model's own self-reported CV/held-out AUC cannot tell a real
# edge from an overfit one. Measured live 2026-08-21: the active ensemble (model_registry
# id=220) held the BEST CV of all 59 registered ensemble candidates -- cv_roc_auc=0.7664 --
# while the same model's live output, graded against realized forward returns by
# factor_edge.py, scored hit_auc 0.493 / 0.512 / 0.535 at 1/5/21d. That is chance. A baseline
# whose realized edge is that weak is not evidence of anything, and letting its inflated CV
# block every honest challenger is the same permanent-deadlock failure that
# staleness_override_applies() above exists to break -- just sourced from overfitting rather
# than from a since-fixed leak, and therefore invisible to the age/rejection-count math (a
# model that keeps winning on CV never accumulates rejections, so it never goes "stale").
#
# The bar is factor_edge.py's own persisted verdict, not a copy of its thresholds: the incumbent
# holds an edge when its latest run reads USABLE on the whole universe (regime ALL). Until
# 2026-12-11 this file mirrored the old rule (|rank_IC| >= 0.03 AND hit_AUC >= 0.55); the owner
# replaced the AUC half with a calibrated significance test on the daily IC series
# (AF-20261210-15), and reading the verdict means the two can never drift apart again.

LIVE_EDGE_MIN_DATES = 20
# ponytail: weekly grade (ml-weekly-retrain) plus one missed run; nothing smarter than an age bound.
# A 2026-09-27 reading decided the 2026-12-09 promotion because nothing re-graded it (AF-20261210-12).
LIVE_EDGE_MAX_AGE_DAYS = 15


def live_edge_verdict(conn, table_name: str, score_col: str,
                      max_age_days: int = LIVE_EDGE_MAX_AGE_DAYS) -> Optional[dict]:
    """Realized-forward-return reading for a scored column, from the most recent factor_edge.py
    run recorded in factor_edge_history.

    Takes the BEST horizon of that run (MAX over rank_ic/hit_auc/dates, and USABLE on any
    horizon), deliberately: this reading is used to decide whether an incumbent's edge is too weak
    to defend its CV baseline, so being generous to the incumbent keeps the override conservative
    -- it can only fire when even the incumbent's best horizon fails.

    Returns None if the column has never been graded, or its latest grade is older than
    max_age_days (an old reading describes an older model and an older tape)."""
    try:
        row = conn.execute(
            "SELECT MAX(rank_ic), MAX(hit_auc), MAX(dates), MAX(run_at), "
            "BOOL_OR(regime = 'ALL' AND verdict = 'USABLE') FROM factor_edge_history "
            "WHERE table_name = ? AND score_col = ? AND run_at = ("
            "  SELECT MAX(run_at) FROM factor_edge_history "
            "  WHERE table_name = ? AND score_col = ?)",
            (table_name, score_col, table_name, score_col),
        ).fetchone()
    except Exception:
        # A failed SELECT aborts the whole transaction on Postgres -- roll back or every later
        # query on this shared conn dies with "current transaction is aborted".
        try:
            conn.rollback()
        except Exception:
            pass
        return None
    if not row or row[0] is None or row[1] is None:
        return None
    # run_at is naive local ISO text written by factor_edge.py on this host.
    graded = datetime.datetime.fromisoformat(str(row[3]))
    if graded.tzinfo is not None:
        graded = graded.astimezone().replace(tzinfo=None)
    if (datetime.datetime.now() - graded).days > max_age_days:
        return None
    return {'rank_ic': float(row[0]), 'hit_auc': float(row[1]), 'dates': int(row[2] or 0),
            'usable': bool(row[4])}


def live_edge_is_unproven(verdict: Optional[dict],
                           min_dates: int = LIVE_EDGE_MIN_DATES) -> Tuple[bool, str]:
    """(is_unproven, reason) for a live_edge_verdict() reading.

    "Unmeasured" is NOT the same as "measured and bad", and this returns False for both the
    never-graded and the too-thin case on purpose: a newly-scored column with 3 dates behind it
    must not be allowed to override its own baseline on no evidence. Only a reading with
    >= min_dates dates whose factor_edge verdict is not USABLE counts as unproven."""
    if not verdict:
        return False, "no realized-edge reading yet"
    if verdict['dates'] < min_dates:
        return False, f"realized-edge reading too thin ({verdict['dates']} dates < {min_dates})"
    if verdict['usable']:
        return False, (f"live edge holds: factor_edge reads USABLE (rank_ic={verdict['rank_ic']:.4f}, "
                        f"{verdict['dates']} dates)")
    return True, (f"live rank_ic={verdict['rank_ic']:.4f} over {verdict['dates']} dates is not USABLE "
                   f"(factor_edge: |IC| >= 0.03 and calibrated IC p < 0.05)")

@dataclass(frozen=True)
class PromotionDecision:
    promote: bool
    reason: str


def promotion_decision(
    *,
    candidate_cv: Optional[float],
    baseline_cv: Optional[float],
    clears_cv_bar: bool,
    clears_test_gate: bool,
    label_changed: bool,
    edge: Optional[dict],
    staleness_override: bool,
    has_baseline: bool,
    baseline_leaked: bool = False,
) -> PromotionDecision:
    """Decide promotion with REALIZED edge as the primary input, not self-reported CV.

    Why this exists: the active ensemble once held the best cv_roc_auc of all 59 registered
    candidates (0.7664) while the same model, graded against realized forward returns, scored
    hit_auc 0.493/0.512/0.535. A gate whose only input is a number the candidate computed about
    itself cannot detect overfitting, and the better the overfit the harder it defends it.

    `live_edge_verdict` already existed but only as an OVERRIDE -- it could let a candidate
    through past a demonstrably hollow incumbent, but could not stop one getting in on CV alone,
    which is the direction that actually causes harm. This makes it the gate.

    Precedence (order matters; each step's docstring says why it sits where it does):
      1. NaN candidate is refused before any override can carry it. With the CV comparison
         bypassed there is nothing else left to catch a diverged model, and `float(nan or 0.0)`
         is NaN, not 0.0 -- this codebase's own recurring truthiness trap.
      2. No incumbent -> promote. Nothing to defend.
      2b. Incumbent trained on leaked data (trained_on_leaked_data) -> promote any candidate that
         beats chance. This comes before the realized-edge steps because that reading pools every
         model that ever wrote the column, so it says nothing about this one.
      3. Incumbent untrustworthy (label changed, or realized edge measured-and-failing) -> its CV
         is not evidence and cannot block.
      4. Incumbent has a PROVEN realized edge -> CV superiority alone must not displace it.
      5. Incumbent ungraded, or its reading is below the reliability floor -> refuse. Previously
         CV decided by default here, which is precisely the hole the incident above came
         through. `staleness_override` remains the escape hatch so this cannot deadlock.
    """
    if candidate_cv is None or not math.isfinite(candidate_cv):
        return PromotionDecision(False, "candidate cv_auc is not a finite number")

    if not has_baseline:
        return PromotionDecision(True, "no incumbent to defend")

    if baseline_leaked:
        if candidate_cv > CHANCE_AUC:
            return PromotionDecision(True, "incumbent was trained on leaked data; its numbers are not evidence")
        return PromotionDecision(False, f"incumbent was trained on leaked data, but candidate "
                                        f"cv_auc={candidate_cv:.4f} is no better than chance")

    edge_unproven, edge_reason = live_edge_is_unproven(edge)

    # NOTE ON ORDER, because the first version of this got it wrong and the existing suite
    # caught it: the test-AUC gate is checked AFTER the untrustworthy-baseline branches, not
    # before. Both clears_cv_bar and clears_test_gate are BASELINE-RELATIVE comparisons, so when
    # the incumbent's own numbers are not evidence -- a different label, or a realized edge at
    # chance -- both are equally meaningless and both must be bypassed. Checking the test gate
    # first let a hollow incumbent keep defending itself with a second self-reported number
    # after the first had been disqualified.
    if label_changed:
        return PromotionDecision(True, "incumbent trained on a different label; its CV is not comparable")

    if edge_unproven:
        return PromotionDecision(True, f"incumbent has no realized edge to defend ({edge_reason})")

    if staleness_override:
        return PromotionDecision(True, "staleness override: incumbent is old and has rejected repeatedly")

    # From here the incumbent's numbers ARE trustworthy, so its relative gates apply.
    if not clears_test_gate:
        return PromotionDecision(False, "candidate fails the held-out test-AUC gate")

    if edge is None or edge.get("dates", 0) < LIVE_EDGE_MIN_DATES:
        # NOT "promote because CV says so". An ungraded incumbent means we do not know whether
        # its CV reflects skill, and CV alone is exactly the evidence this gate exists to stop
        # trusting. Grade it (factor_edge.py --persist) and the decision becomes answerable.
        return PromotionDecision(
            False,
            f"incumbent is not graded against realized returns ({edge_reason}); "
            f"CV alone is not evidence -- run factor_edge.py --persist for this column",
        )

    # Incumbent's realized edge holds. CV superiority is not sufficient to displace it.
    return PromotionDecision(
        False,
        f"incumbent's realized edge holds ({edge_reason}); a candidate must beat it live, "
        f"not on CV (candidate cv={candidate_cv:.4f} vs baseline cv="
        f"{baseline_cv if baseline_cv is None else round(baseline_cv, 4)})",
    )
