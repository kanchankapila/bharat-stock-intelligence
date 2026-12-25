"""Shadow arms rebuilt at grading time from unified_recommendations_history (spec 2026-10-08, section 2.C.1).

Pure functions on a DataFrame with one row per (session, symbol) and the history columns regime, unified_score,
classification, ml_score, confluence_score, technical_score, breakout_score. No database access here.

Arms:
  published       the stored unified_score (every overlay and veto the ranker applied)
  reblend         per-session percentile normalisation (unified_ranker._normalize_to_100) of the four weighted engines,
                  blended with the live REGIME_WEIGHTS, weights renormalised over the engines present for that symbol
  reblend_vol_veto  reblend x0.7 on the top 20% of the session by 20-day realised vol (vol passed in)
  reblend_no_ml   reblend without the ml engine
  reblend_no_sector_slot  reblend with the confluence "sector" slot (the stock's own momentum, AF-20261008-24) taken out of the
                  confluence engine. Needs the persisted confluence sub-scores as of each call (SLOT_COLS, from
                  confluence_signals); NaN for a session whose rebuild does not reproduce the stored score, and for every
                  session when the columns are absent
  random_control  the published scores shuffled within each session (same distribution, no information), seeded
  reblend_learned  reblend with weights learned from each engine's realised rank IC (AF-20261119): for a session, only
                  sessions whose forward window had CLOSED by then are used (no look-ahead), same regime when it has
                  enough history, shrunk towards the live REGIME_WEIGHTS by n_eff / (n_eff + LEARN_SHRINK_K). NaN
                  when no forward returns are passed in
  reblend_sector_rs_gate  reblend x0.7 on stocks that lag their sector benchmark (rs_vs_sector_21d < 0, RS_20d < 0,
                  AF-20261119-08 / learning-loop review). Fails open (no haircut) for missing/NaN sector RS; NaN
                  for sessions where sector RS is entirely absent
ponytail: the ranker's zero-dispersion engine drop, quality gate and red-flag vetoes are not replayed; `published` carries them.

Live arms (2026-12-25): the published score rebuilt exactly from the stored engine scores and the recorded penalties, with ONE thing
changed, so arm minus published measures that change alone. Blank before penalties were recorded (2026-11-05) and for any session whose
unchanged rebuild misses a published score by more than LIVE_REBUILD_MAX_ERR.
  live_raw_ml               ml from raw win_probability (RAW_ML_COL, only values scored before the call) without the regime trust gate,
                            at its live weight; the zero-dispersion floor still applies
  live_red_flag_label_only  the red-flag halving undone; the ranker's Hold label is a separate rule and is not graded here
  live_momentum_merged      confluence trend and sector slots averaged into one 0-15 slot
  live_no_volume            confluence without the volume slot
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from factor_edge import _effective_dates
from unified_ranker import (HIGH_VOL_VETO_MULT, RED_FLAG_VETO_MULT, REGIME_WEIGHTS, UnifiedRanker,
                            drop_zero_dispersion_engines)

ENGINES = ("ml", "confluence", "technical", "breakout")
ARMS = ("published", "reblend", "reblend_vol_veto", "reblend_no_ml", "random_control", "reblend_no_sector_slot",
        "reblend_learned", "reblend_sector_rs_gate",
        "live_raw_ml", "live_red_flag_label_only", "live_momentum_merged", "live_no_volume")
VOL_VETO_TOP_SHARE = 0.20
VOL_VETO_MULT = 0.7
SECTOR_RS_GATE_MULT = 0.7
SLOT_COLS = ("cs_trend", "cs_vol", "cs_sector", "cs_fund")   # confluence_signals.{trend_alignment,volume,sector_strength,fundamental}_score
SLOT_REBUILD_MIN_RANK_CORR = 0.9999
PENALTY_COLS = ("pen_quality", "pen_red_flag", "pen_high_vol", "pen_crowding")   # unified_recommendations_history.penalties
RAW_ML_COL = "raw_ml"                                        # 0-100, accuracy_scorecard.attach_raw_ml
RAW_ML_MIN_COVERAGE = 0.9                                    # share of the session's ml names; below it the score was rewritten after the call
LIVE_REBUILD_MAX_ERR = 0.02                                  # stored scores and engine scores are each rounded to 2 decimals
TREND_SLOT_MAX, SECTOR_SLOT_MAX = 15.0, 8.0                  # confluenceEngine.ts scoreStock caps
LEARN_HORIZON = 5          # sessions; the forward return the learned weights are fitted to
LEARN_SHRINK_K = 20.0      # = factor_edge.MIN_DATES_RELIABLE: half-way to the IC weights at 20 independent windows
LEARN_MIN_REGIME_EFF = 5.0 # below this many independent windows in the session's own regime, pool all regimes
LEARN_MIN_N = 30           # names per session for an engine IC (accuracy_scorecard.MIN_PER_DATE)


def _pct100(s: pd.Series) -> pd.Series:
    # (less + 0.5 * equal) / n * 100 == (average rank - 0.5) / n * 100, n = present values in the session
    return (s.rank(method="average") - 0.5) / s.notna().sum() * 100.0


def _live_weights(regime: str) -> dict:
    return REGIME_WEIGHTS.get(regime, REGIME_WEIGHTS["BULL"])      # the ranker falls back to BULL


VIX_CLOSE_KNOWN_HOUR = 16          # IST; a run before this could only have read the previous session's close


def weight_regime(regime: pd.Series, generated_at: pd.Series, vix: pd.Series) -> pd.Series:
    """The regime the ranker weighted each run by: UnifiedRanker._effective_regime_for_weights replayed with the VIX
    close known at the run. History stores only the raw label (AF-20261222-16). generated_at is tz-aware IST."""
    out = regime.astype(str).str.upper()
    v = vix.dropna()
    if v.empty:
        return out
    v = pd.Series(v.to_numpy(float), index=pd.DatetimeIndex(pd.to_datetime(v.index))).sort_index()
    day = generated_at.dt.tz_localize(None).dt.normalize()
    asof = day.where(generated_at.dt.hour >= VIX_CLOSE_KNOWN_HOUR, day - pd.Timedelta(days=1))
    k = v.index.searchsorted(asof.to_numpy(), side="right") - 1
    known = pd.Series(np.where(k >= 0, v.to_numpy()[np.maximum(k, 0)], np.nan), index=regime.index)
    return out.mask((out == "HIGH_VOL") & (known < UnifiedRanker._HIGH_VOL_VIX_FLOOR), "SIDEWAYS") \
              .mask((out == "CRASH") & (known < UnifiedRanker._CRASH_VIX_FLOOR), "BEAR")


def load_ranker_vix(con) -> pd.Series:
    rows = con.execute("SELECT date, close FROM macro_asset_prices WHERE symbol = 'INDIAVIX' AND close IS NOT NULL "
                       "ORDER BY date").fetchall()
    return pd.Series([float(r[1]) for r in rows], index=[r[0] for r in rows], dtype=float)


def reblend(df: pd.DataFrame, drop=(), weights: pd.DataFrame | None = None) -> pd.Series:
    """`weights` (optional): one column per engine, row-aligned with df, replacing the live REGIME_WEIGHTS."""
    num = pd.Series(0.0, index=df.index)
    den = pd.Series(0.0, index=df.index)
    regime = df["regime"].astype(str).str.upper()
    for e in ENGINES:
        if e in drop:
            continue
        v = df.groupby("session")[f"{e}_score"].transform(_pct100)
        w = weights[e] if weights is not None else regime.map(lambda r: _live_weights(r)[e])
        ok = v.notna() & (w > 0)
        num += np.where(ok, w * v.fillna(0.0), 0.0)
        den += np.where(ok, w, 0.0)
    return (num / den.where(den > 0)).rename("reblend")


def reblend_no_ml(df: pd.DataFrame) -> pd.Series:
    return reblend(df, drop=("ml",)).rename("reblend_no_ml")


def _confluence_raw(parts: pd.DataFrame) -> pd.Series:
    # unified_ranker._get_confluence_scores: sum of the sub-scores, a missing one imputed at the cross-sectional median
    return parts.fillna(parts.median()).sum(axis=1)


def reblend_no_sector_slot(df: pd.DataFrame) -> pd.Series:
    """reblend with cs_sector out of the confluence sum. The sub-scores are rebuilt as of each call, so a session is used
    only if its trend+vol+sector+fund rebuild reproduces the stored confluence_score ranking; otherwise it is NaN
    (a proxy would not be the slot's value, and a silent drop of the engine would be a different arm)."""
    parts = df[list(SLOT_COLS)].apply(pd.to_numeric, errors="coerce")
    has = df["confluence_score"].notna()
    out = pd.Series(np.nan, index=df.index, name="reblend_no_sector_slot")
    for _, idx in df.groupby("session").groups.items():
        p, h = parts.loc[idx], has.loc[idx]
        full = _confluence_raw(p).where(h)
        if h.sum() < 2 or not (full[h].rank().corr(df.loc[idx, "confluence_score"][h].rank()) >= SLOT_REBUILD_MIN_RANK_CORR):
            continue
        sub = df.loc[idx].assign(confluence_score=_confluence_raw(p.drop(columns="cs_sector")).where(h))
        out.loc[idx] = reblend(sub).to_numpy()
    return out


def reblend_vol_veto(df: pd.DataFrame, vol: pd.Series) -> pd.Series:
    base = reblend(df)
    rank = vol.groupby(df["session"]).rank(pct=True)
    return base.where(~(rank > 1 - VOL_VETO_TOP_SHARE), base * VOL_VETO_MULT).rename("reblend_vol_veto")


def reblend_sector_rs_gate(df: pd.DataFrame, sector_rs: pd.Series | None = None) -> pd.Series:
    """reblend with a haircut (x0.7) on stocks that lag their sector (sector_rs < 0, RS_20d < 0).

    Fails open (keeps base score) for missing or NaN sector RS. If sector RS is entirely absent
    or all-NaN across a session, that session is left NaN so unpopulated windows are not graded."""
    if sector_rs is None:
        if "sector_rs" in df.columns:
            sector_rs = df["sector_rs"]
        elif "rs_vs_sector_21d" in df.columns:
            sector_rs = df["rs_vs_sector_21d"]
        else:
            return pd.Series(np.nan, index=df.index, name="reblend_sector_rs_gate")
    out = pd.Series(np.nan, index=df.index, name="reblend_sector_rs_gate")
    base = reblend(df)
    for _, idx in df.groupby("session").groups.items():
        s = sector_rs.loc[idx]
        if s.isna().all():
            continue
        gated = s.notna() & (s < 0.0)
        b = base.loc[idx]
        out.loc[idx] = b.where(~gated, b * SECTOR_RS_GATE_MULT).to_numpy()
    return out


def live_replay(df: pd.DataFrame, ml: pd.Series | None = None, confluence: pd.Series | None = None,
                red_flag_mult: float = RED_FLAG_VETO_MULT, check: bool = True) -> pd.Series:
    """UnifiedRanker.run's score from stored inputs: weighted mean of the engine percentiles over the engines present, times
    the recorded penalties. confluence_score and technical_score are stored as percentiles already, so they are used as is.
    `ml` (a percentile) is absent unless given: the ranker has dropped the flat ml engine in every session with penalties."""
    if not set(PENALTY_COLS) <= set(df.columns):
        return pd.Series(np.nan, index=df.index)
    regime = df["regime"].astype(str).str.upper()
    num, den = pd.Series(0.0, index=df.index), pd.Series(0.0, index=df.index)
    for e, v in (("confluence", df["confluence_score"] if confluence is None else confluence),
                 ("technical", df["technical_score"]), ("ml", ml)):
        if v is None:
            continue
        w = regime.map(lambda r: _live_weights(r)[e]).astype(float).where(v.notna(), 0.0)
        num += w * v.fillna(0.0)
        den += w
    pen = df[list(PENALTY_COLS)].apply(pd.to_numeric, errors="coerce").astype(float)
    out = num / den.where(den > 0) * pen["pen_quality"] * pen["pen_crowding"] \
        * pen["pen_red_flag"].map({1.0: red_flag_mult, 0.0: 1.0}) * pen["pen_high_vol"].map({1.0: HIGH_VOL_VETO_MULT, 0.0: 1.0})
    if check:
        err = (live_replay(df, check=False) - df["unified_score"]).abs().groupby(df["session"]).transform("max")
        out = out.where(err <= LIVE_REBUILD_MAX_ERR)          # a NaN error compares False: blank, not trusted
    return out


def live_red_flag_label_only(df: pd.DataFrame) -> pd.Series:
    return live_replay(df, red_flag_mult=1.0)


def live_raw_ml(df: pd.DataFrame) -> pd.Series:
    if RAW_ML_COL not in df.columns:
        return pd.Series(np.nan, index=df.index)
    ml, blank = pd.Series(np.nan, index=df.index), pd.Series(False, index=df.index)
    for _, idx in df.groupby("session").groups.items():
        raw, had = pd.to_numeric(df.loc[idx, RAW_ML_COL], errors="coerce"), df.loc[idx, "ml_score"].notna()
        if not (had.any() and raw[had].notna().mean() >= RAW_ML_MIN_COVERAGE):
            blank.loc[idx] = True
        elif drop_zero_dispersion_engines({"ml": raw.dropna().to_dict()})[0]:
            ml.loc[idx] = _pct100(raw)
    return live_replay(df, ml=ml).mask(blank)


def _live_slot_arm(df: pd.DataFrame, change) -> pd.Series:
    """live_replay with the confluence sub-scores changed. As in reblend_no_sector_slot, a session counts only if the
    unchanged sub-scores reproduce the stored confluence ranking."""
    if not set(SLOT_COLS) <= set(df.columns):
        return pd.Series(np.nan, index=df.index)
    parts, has = df[list(SLOT_COLS)].apply(pd.to_numeric, errors="coerce"), df["confluence_score"].notna()
    conf, ok = pd.Series(np.nan, index=df.index), pd.Series(False, index=df.index)
    for _, idx in df.groupby("session").groups.items():
        p, h = parts.loc[idx], has.loc[idx]
        full = _confluence_raw(p).where(h)
        if h.sum() < 2 or not (full[h].rank().corr(df.loc[idx, "confluence_score"][h].rank()) >= SLOT_REBUILD_MIN_RANK_CORR):
            continue
        conf.loc[idx] = _pct100(change(p.fillna(p.median())).sum(axis=1).where(h))
        ok.loc[idx] = True
    return live_replay(df, confluence=conf).where(ok)


def live_momentum_merged(df: pd.DataFrame) -> pd.Series:
    return _live_slot_arm(df, lambda p: p.drop(columns="cs_sector").assign(
        cs_trend=(p["cs_trend"] + p["cs_sector"] * TREND_SLOT_MAX / SECTOR_SLOT_MAX) / 2))


def live_no_volume(df: pd.DataFrame) -> pd.Series:
    return _live_slot_arm(df, lambda p: p.drop(columns="cs_vol"))


def published(df: pd.DataFrame) -> pd.Series:
    return df["unified_score"]


def random_control(df: pd.DataFrame, seed: int = 0) -> pd.Series:
    rng = np.random.default_rng(seed)
    out = pd.Series(np.nan, index=df.index, name="random_control")
    for _, idx in df.groupby("session").groups.items():
        out.loc[idx] = rng.permutation(df.loc[idx, "unified_score"].to_numpy(copy=True))
    return out


def engine_session_ic(df: pd.DataFrame, fwd: pd.Series, min_n: int = LEARN_MIN_N) -> pd.DataFrame:
    """Per session x engine Spearman IC of the engine score against the forward return (NaN when thin)."""
    out = {}
    for e in ENGINES:
        out[e] = session_ic(df, df[f"{e}_score"], fwd, date_col="session", min_n=min_n)
    return pd.DataFrame(out)


def learned_weights(ic: pd.DataFrame, regimes: pd.Series, sessions: pd.DatetimeIndex, session, regime: str,
                    horizon: int = LEARN_HORIZON) -> dict:
    """Engine weights for `session`, from ICs of sessions whose forward window had closed by then.

    A call on session j enters at the open of j+1 and exits at the open of j+1+horizon, so its return is known
    when session i is ranked only if pos(j) <= pos(i) - (horizon + 1). Weights are the positive mean ICs,
    normalised, shrunk towards the live REGIME_WEIGHTS by n_eff / (n_eff + LEARN_SHRINK_K)."""
    live = _live_weights(regime)
    i = sessions.get_indexer([session])[0]
    if i < 0 or ic.empty:
        return dict(live)
    pos = pd.Series(sessions.get_indexer(ic.index), index=ic.index)
    known = ic[(pos >= 0) & (pos <= i - (horizon + 1))]
    same = known[regimes.reindex(known.index).astype(str).str.upper() == regime]
    use = same if _effective_dates(len(same), horizon) >= LEARN_MIN_REGIME_EFF else known
    if use.empty:
        return dict(live)
    mean = use.mean().clip(lower=0).fillna(0.0)
    if mean.sum() <= 0:
        return dict(live)
    target = (mean / mean.sum()).to_dict()
    n_eff = _effective_dates(len(use), horizon)
    lam = n_eff / (n_eff + LEARN_SHRINK_K)
    w = {e: (1 - lam) * live.get(e, 0.0) + lam * target.get(e, 0.0) for e in ENGINES}
    tot = sum(w.values())
    return {e: v / tot for e, v in w.items()} if tot > 0 else dict(live)


def reblend_learned(df: pd.DataFrame, fwd: pd.Series | None, sessions: pd.DatetimeIndex,
                    horizon: int = LEARN_HORIZON) -> pd.Series:
    if fwd is None or fwd.notna().sum() == 0:
        return pd.Series(np.nan, index=df.index, name="reblend_learned")
    ic = engine_session_ic(df, fwd)
    regimes = df.groupby("session")["regime"].agg(lambda r: str(r.mode().iat[0]).upper() if len(r.mode()) else "BULL")
    rows = []
    for sess, idx in df.groupby("session").groups.items():
        w = learned_weights(ic, regimes, sessions, sess, regimes.get(sess, "BULL"), horizon)
        rows.append(pd.DataFrame({e: w[e] for e in ENGINES}, index=idx))
    weights = pd.concat(rows).reindex(df.index)
    return reblend(df, weights=weights).rename("reblend_learned")


def arm_scores(df: pd.DataFrame, vol: pd.Series, seed: int = 0, fwd: pd.Series | None = None,
               sessions: pd.DatetimeIndex | None = None,
               sector_rs: pd.Series | None = None) -> pd.DataFrame:
    return pd.DataFrame({"published": published(df), "reblend": reblend(df), "reblend_vol_veto": reblend_vol_veto(df, vol),
                         "reblend_no_ml": reblend_no_ml(df), "random_control": random_control(df, seed),
                         "reblend_no_sector_slot": (reblend_no_sector_slot(df) if set(SLOT_COLS) <= set(df.columns)
                                                    else pd.Series(np.nan, index=df.index)),
                         "reblend_learned": (reblend_learned(df, fwd, sessions) if sessions is not None
                                             else pd.Series(np.nan, index=df.index)),
                         "reblend_sector_rs_gate": reblend_sector_rs_gate(df, sector_rs),
                         "live_raw_ml": live_raw_ml(df), "live_red_flag_label_only": live_red_flag_label_only(df),
                         "live_momentum_merged": live_momentum_merged(df), "live_no_volume": live_no_volume(df)}, index=df.index)


def session_ic(df: pd.DataFrame, score: pd.Series, fwd: pd.Series, date_col: str = "session", min_n: int = 30) -> pd.Series:
    """Spearman rank IC of score vs forward return, one value per session (thin or degenerate sessions dropped)."""
    d = pd.DataFrame({"d": df[date_col], "s": score, "f": fwd}).dropna()
    out = {}
    for k, g in d.groupby("d"):
        if len(g) >= min_n and g["s"].nunique() > 3:
            out[k] = g["s"].rank().corr(g["f"].rank())
    return pd.Series(out, dtype=float)
