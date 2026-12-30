"""
ML Ensemble Signal Confidence Scorer
======================================
Trains an ensemble of classifiers on historical signal_outcomes and uses the
combined probability estimate as win_probability for new signals.

Models:
  - LGBMClassifier              (CPU by default; optional CUDA build support)
  - XGBClassifier               (GPU-accelerated when CUDA is available)
  - RandomForestClassifier
  - ExtraTreesClassifier
  - LogisticRegression          (linear baseline)
  Meta-learner: LogisticRegression on out-of-fold base model probabilities (stacking)

All models are calibrated with CalibratedClassifierCV (isotonic for tree models,
sigmoid for logistic).

Features:
  - signal_score, rsi, adx, volume_ratio, sma200_dist
  - nifty_regime (encoded: BULL=1, SIDEWAYS=0, BEAR=-1)
  - horizon_days
  - signal type one-hot (17 types)
  - score × regime interaction

Requirements:
    pip install scikit-learn pandas numpy lightgbm xgboost

Run:  python ml_ensemble.py
      python ml_ensemble.py --train
      python ml_ensemble.py --score
      python ml_ensemble.py --retrain-full      # discard saved model, retrain from scratch
      python ml_ensemble.py --min-samples 30
"""

import os, sys, json, math, datetime, argparse, pickle, shutil, warnings
import re
warnings.filterwarnings('ignore')

import numpy as np
import pandas as pd

from db_compat import connect, read_df, use_postgres, ConnWrapper, now_utc_iso
from as_of import as_of_join_sql
from semantic_contracts import validate_feature_inputs
from model_promotion import (clears_promotion_bar, rejections_since,
                              staleness_override_applies,
                              live_edge_verdict, live_edge_is_unproven, promotion_decision,
                              trained_on_leaked_data,
                              DEFAULT_STALENESS_MAX_DAYS, DEFAULT_STALENESS_MAX_REJECTIONS)
try:
    from purged_cv import make_purged_group_time_series_split
except ImportError:  # package import path used by some pytest modules
    from src.server.purged_cv import make_purged_group_time_series_split

# Script-relative, not os.getcwd()-relative (2026-08-09): the old cwd-relative join silently
# wrote/read the model at a doubled src/server/src/server/ml_models path when this script was
# invoked from src/server instead of the repo root -- a real, previously-documented gotcha
# (see [[weekly_jobs_and_closed_day_scheduling_2026_07_12]]) that this makes structural instead
# of relying on every future invocation remembering the right cwd.
MODELS_DIR  = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ml_models')
ENSEMBLE_PATH = os.path.join(MODELS_DIR, 'ensemble.pkl')
# Promotion bar: a retrain must beat the active model's purged-OOF CV AUC by this margin to go
# live, else the current model is kept (rejected candidate is saved here + registered inactive).
PROMOTION_MARGIN = 0.005
# Where this ensemble's own output lands, and therefore which factor_edge_history reading tells
# us whether the CURRENTLY ACTIVE model has any realized forward edge worth defending.
# 2026-09-11: flipped to the __open_entry grades (panel-spec convention: enter at d+1's
# open — the first price actually purchasable). The close-entry rows credit the untradeable
# overnight gap and read optimistic (measured 2026-08-22, measurement-history.md: h=1 IC
# more than halves under open entry). unified_ranker.load_engine_edge_verdicts already
# reads open-entry; this constant was the last gate consumer still grading on the biased
# convention. Missing open rows for a column => live_edge_verdict returns None =>
# "ungraded" branch => CV alone cannot promote. That is the designed conservative path,
# NOT a regression: grade the column with `python factor_edge.py --table technical_signals
# --scores <cols> --entry open --persist` to make it answerable.
LIVE_EDGE_TABLE  = 'technical_signals__open_entry'
LIVE_EDGE_COLUMN = 'win_probability'
CANDIDATE_PATH = ENSEMBLE_PATH + '.candidate'

# Finding #19 (2026-07-28 audit): previously only {'BULL':1.0,'SIDEWAYS':0.0,'BEAR':-1.0} —
# HIGH_VOL/CRASH fell through .fillna(0.0) and were indistinguishable from SIDEWAYS to the
# model, even though _REGIME_THRESHOLDS/position sizing treat all 5 as materially different.
# Ordinal scale ordered by "risk-off-ness" (mirrors _REGIME_THRESHOLDS' own severity ordering:
# CRASH's 0.42 confidence bar is the strictest, HIGH_VOL's 0.38 sits between SIDEWAYS and BEAR).
REGIME_MAP   = {'BULL': 1.0, 'SIDEWAYS': 0.0, 'HIGH_VOL': -0.5, 'BEAR': -1.0, 'CRASH': -2.0}
SIGNAL_TYPES = [
    'RSI_DIVERGENCE', 'HIDDEN_DIVERGENCE', 'RESISTANCE_BREAKOUT',
    'MACD_CROSSOVER', 'BB_COMPRESSION', 'GOLDEN_CROSS', 'OVERSOLD_RECOVERY',
    'EMA_BULL_STACK', 'WEEK_52_BREAKOUT', 'BULLISH_ENGULFING', 'SUPERTREND_CROSS',
    'NR7_COMPRESSION', 'VOLUME_ACCUMULATION', 'NEAR_52W_HIGH',
    'CONSECUTIVE_STRENGTH', 'ATR_CONTRACTION', 'PCR_EXTREME',
]

_REGIME_THRESHOLDS: dict[str, float] = {
    'BULL':     0.40,
    'BEAR':     0.36,
    'HIGH_VOL': 0.38,
    'CRASH':    0.42,
    'SIDEWAYS': 0.40,
}


# ── Feature Engineering ──────────────────────────────────────────────────────

def _parse_signal_types(signals_json) -> set[str]:
    if signals_json is None:
        return set()
    try:
        return {s.get('type', '') for s in json.loads(signals_json) if isinstance(s, dict)}
    except Exception:
        return set()


def _days_to_fno_expiry(dates: pd.Series) -> pd.Series:
    """Calendar days from each date to the NSE monthly F&O expiry (last Thursday of the
    month before 2025-09, last Tuesday from then on). If the date is past this month's
    expiry, roll to next month's. Expiry week pins price to max-pain and inflates gamma — a
    real, leak-free timing feature."""
    def _monthly_expiry(year: int, month: int):
        if month == 12:
            nxt = datetime.date(year + 1, 1, 1)
        else:
            nxt = datetime.date(year, month + 1, 1)
        last = nxt - datetime.timedelta(days=1)
        # ponytail: market holidays are not modelled, so a holiday-shifted expiry reads at most
        # one session late (same as lastTuesdayExpiry); market_holidays is the upgrade path.
        # Cutover is the repo-documented 2025-09 date (nse_fo_bhav_history_fetcher.py), unconfirmed in our data.
        weekday = 3 if last < datetime.date(2025, 9, 1) else 1
        return last - datetime.timedelta(days=(last.weekday() - weekday) % 7)

    def _dte(ts):
        if pd.isna(ts):
            return np.nan
        d = ts.date()
        exp = _monthly_expiry(d.year, d.month)
        if d > exp:
            ny, nm = (d.year + 1, 1) if d.month == 12 else (d.year, d.month + 1)
            exp = _monthly_expiry(ny, nm)
        return (exp - d).days

    return dates.apply(_dte)


def _results_season_flag(dates: pd.Series) -> pd.Series:
    """1 during Indian quarterly earnings season (results cluster in Jan/Apr/Jul/Oct), else 0.
    An entry inside results season carries idiosyncratic earnings-gap risk the price features
    can't see."""
    return dates.apply(lambda ts: 0.0 if pd.isna(ts) else (1.0 if ts.month in (1, 4, 7, 10) else 0.0))


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    feat: dict = {}

    def num(col, default):
        """Numeric Series for `col`, robust to the column being absent entirely. Production SQL
        always supplies it (Series); tests / partial joins may not, where df.get(col, scalar)
        would yield a scalar and break .fillna()."""
        validate_feature_inputs((col,))
        s = df[col] if col in df.columns else pd.Series(default, index=df.index)
        if isinstance(s, pd.DataFrame):
            s = s.iloc[:, 0]
        try:
            return pd.to_numeric(s, errors='coerce').replace([np.inf, -np.inf], np.nan).fillna(default)
        except TypeError:
            # Bad join produced object cells (nested arrays, etc.) — flatten element-wise
            return pd.to_numeric(
                s.apply(lambda x: x.item() if hasattr(x, 'item') else (x[0] if hasattr(x, '__len__') else x)),
                errors='coerce',
            ).replace([np.inf, -np.inf], np.nan).fillna(default)

    feat['signal_score']  = num('signal_score', 5)
    feat['rsi']           = num('rsi', 50)
    feat['adx']           = num('adx', 20)
    feat['volume_ratio']  = num('volume_ratio', 1.0)
    feat['horizon_days']  = num('horizon_days', 15)

    regime_raw  = df['nifty_regime'] if 'nifty_regime' in df.columns else pd.Series(['UNKNOWN'] * len(df), index=df.index)
    feat['regime'] = regime_raw.map(REGIME_MAP).fillna(0.0)

    cmp_   = num('cmp', np.nan)
    sma200 = num('sma200', np.nan)
    feat['sma200_dist'] = ((cmp_ - sma200) / sma200.replace(0, np.nan) * 100).fillna(0)

    # Interaction: score strength in current regime
    feat['score_x_regime'] = feat['signal_score'] * feat['regime']
    # Rsi deviation from neutral zone
    feat['rsi_deviation']  = (feat['rsi'] - 50).abs()

    # ── Dynamic triple-barrier regime (vol_rank) ────────────────────────────────
    # ATR percentile rank vs. trailing ~20 sessions (exit_labeler.compute_vol_rank,
    # leak-free). Labels are generated with barriers that WIDEN in high-vol regimes and
    # NARROW in low-vol ones, so a model that can see the same regime driver has a fair
    # shot at learning "when the label class is predictably easier/harder". Supplied at
    # training time by signal_outcomes⋈signal_excursions.se.vol_rank; at score time it is
    # recomputed from stock_ohlcv in score_pending(). Default 0.5 = neutral (mid-barrier
    # fallback from exit_labeler when history is insufficient), never stale-NULL.
    feat['vol_rank'] = num('vol_rank', 0.5).clip(0, 1)

    # Market breadth — used as interaction term only (standalone was noise, tested 2026-06)
    feat['breadth_x_score'] = (
        num('pct_above_200dma', 0.5).clip(0, 1) * feat['signal_score']
    )
    feat['breadth_thrust'] = num('adv_decline_ratio', 0.5).clip(0, 1)

    # FII flow — normalized (Cr), negative = selling pressure
    feat['fii_3d_net'] = num('fii_3d_net', 0) / 10000.0

    # Above SMA200 binary flag
    feat['above_sma200'] = num('above_sma200', 0).clip(0, 1)

    # Distance from 52-week high (as % — negative means below the high)
    hi52 = num('fifty_two_week_high', np.nan)
    feat['dist_52w_high'] = ((cmp_ - hi52) / hi52.replace(0, np.nan) * 100).fillna(0)

    # PCR — put/call ratio (stock level and market level)
    feat['pcr_oi']  = num('pcr_oi', 1.0)
    feat['pcr_vol'] = num('pcr_vol', 1.0)

    # Extended FII/DII flows (normalized to 10K Cr scale)
    feat['fii_10d_net'] = num('fii_10d_net', 0) / 10000.0
    feat['dii_3d_net']  = num('dii_3d_net', 0) / 10000.0

    # Delivery % (institutional conviction proxy, normalized to 0-1)
    feat['delivery_pct'] = num('delivery_pct', 50) / 100.0

    # Mutual fund holding — AMFI monthly disclosures via ET Markets
    # High MF ownership = institutional validation; rising MF holding = accumulation signal
    feat['mf_holding_pct']    = num('mf_holding_pct', 5.0).clip(0, 60) / 60.0
    feat['mf_fund_count_log'] = np.log1p(num('mf_fund_count', 0).clip(lower=0))
    feat['mf_chg_vs_prev']    = num('mf_chg_vs_prev', 0.0).clip(-5, 5)
    feat['mf_x_score']        = feat['mf_holding_pct'] * feat['signal_score']

    # Sector relative momentum
    feat['sector_ret_5d']  = num('sector_ret_5d', 0)
    feat['sector_ret_21d'] = num('sector_ret_21d', 0)

    # Sector-global benchmark correlation (sector return vs SP500/GOLD/CRUDE/DXY rolling 21d)
    feat['sector_global_corr_21d'] = num('sector_global_corr_21d', 0.0).clip(-1, 1)
    feat['corr_x_sector_ret']      = feat['sector_global_corr_21d'] * feat['sector_ret_5d']

    # ── Fundamental factors: Quality / Value / Growth / Size (from stock_fundamentals) ──
    # Point-in-time caveat: stock_fundamentals is a current snapshot keyed by symbol (same
    # join as fifty_two_week_high above), so historical training rows see latest fundamentals
    # — mild look-ahead for slow quarterly metrics, fully leak-free at predict time. Price-
    # derived/fast fields are deliberately excluded (those would be real leakage).
    feat['piotroski']         = num('piotroski_f_score', 4)
    feat['debt_to_equity']    = num('debt_to_equity', 0.5).clip(0, 10)
    feat['operating_margins'] = num('operating_margins', 0)
    feat['return_on_equity']  = num('return_on_equity', 0)
    feat['revenue_growth']    = num('revenue_growth', 0)
    feat['earnings_growth']   = num('earnings_growth', 0)
    feat['earnings_yield']    = num('earnings_yield', 0)
    feat['price_to_book']     = num('price_to_book', 3).clip(0, 50)
    feat['log_market_cap']    = np.log1p(num('market_cap', 0).clip(lower=0))

    # Interaction: delivery conviction × signal score
    feat['delivery_x_score'] = feat['delivery_pct'] * feat['signal_score']

    # ── Options-implied volatility (from stock_options_oi → iv_features.py) ──
    # iv_rank: where today's ATM IV sits in its trailing 252d range (0-1). Low IV-rank on a
    # breakout = cheap optionality / coiled move; high IV-rank = priced-in / fade risk.
    # iv_skew: put_iv − call_iv at ~25-delta. Positive = downside fear (crash hedging bid).
    feat['iv_rank'] = num('iv_rank', 0.5).clip(0, 1)
    feat['iv_skew'] = num('iv_skew', 0.0)
    # Interaction: a strong signal into cheap IV is the highest-quality entry
    feat['score_x_low_iv'] = feat['signal_score'] * (1.0 - feat['iv_rank'])

    # Options call/put walls (from iv_features.compute_options_walls → technical_signals)
    # call_wall_dist_pct: % distance from spot to nearest peak call OI strike (resistance)
    # put_wall_dist_pct:  % distance from spot to nearest peak put OI strike (support)
    # near_expiry_gamma:  1.0 if ≤7 days to nearest expiry (gamma risk zone)
    feat['call_wall_dist_pct'] = num('call_wall_dist_pct', 5.0).clip(0, 20)
    feat['put_wall_dist_pct']  = num('put_wall_dist_pct',  5.0).clip(0, 20)
    feat['near_expiry_gamma']  = num('near_expiry_gamma',  0.0).clip(0, 1)
    # Within 2% of call wall = resistance; within 2% = support zone
    feat['near_call_wall']     = (feat['call_wall_dist_pct'] < 2.0).astype(np.float32)
    feat['near_put_wall']      = (feat['put_wall_dist_pct']  < 2.0).astype(np.float32)
    # Strong signal near put wall = support-confirmed entry (highest-quality setup)
    feat['wall_x_score']       = (1.0 / (feat['call_wall_dist_pct'].clip(lower=0.5))) * feat['signal_score'] / 2.0

    # Max pain distance: how far spot is from max pain strike
    # Negative = below max pain (put writers dominate → likely support)
    # Positive = above max pain (call writers dominate → likely resistance)
    cmp_vals = df['cmp'].where(df['cmp'] > 0, np.nan) if 'cmp' in df.columns else pd.Series(np.nan, index=df.index)
    max_pain_vals = num('max_pain', np.nan)
    feat['max_pain_dist_pct'] = ((cmp_vals - max_pain_vals) / max_pain_vals.replace(0, np.nan) * 100).fillna(0).clip(-20, 20)
    feat['below_max_pain'] = (feat['max_pain_dist_pct'] < 0).astype(np.float32)

    # ── Cross-sectional relative strength (from relative_strength.py) ──
    # Universe percentile of trailing return (0=worst, 1=best). Absolute momentum (sector_ret)
    # can't tell a stock leading the tape from one merely floating up with it; rank can.
    feat['rs_rank_21d'] = num('rs_rank_21d', 0.5).clip(0, 1)
    feat['rs_rank_63d'] = num('rs_rank_63d', 0.5).clip(0, 1)

    # 12-1 momentum (12-month return minus last month — academia-validated factor)
    feat['ret_12m_ex1m']    = num('ret_12m_ex1m', 0.0).clip(-60, 60)
    feat['momentum_x_score'] = feat['ret_12m_ex1m'].clip(-30, 30) * feat['signal_score'] / 10.0

    # ── Analyst consensus (from analyst_estimates_history, AS-OF join) ──
    # analyst_buy_pct: fraction of bullish (BUY+OUTPERFORM) ratings — neutral default 0.5.
    # n_analysts_log:  log-scale analyst coverage (more coverage = more liquid/followed).
    # target_upside_pct: consensus price target vs current price — forward-return signal.
    n_analysts = num('n_analysts', 0)
    n_buy      = num('buy_count', 0)
    feat['n_analysts_log']    = np.log1p(n_analysts)
    feat['analyst_buy_pct']   = (n_buy / n_analysts.replace(0, np.nan)).fillna(0.5).clip(0, 1)
    feat['target_upside_pct'] = ((num('target_mean', np.nan) - cmp_) / cmp_.replace(0, np.nan) * 100).fillna(0)


    # ── MC Vitals: financial distress scores (AS-OF from proprietary_scores_history) ──
    # Altman Z-Score: > 2.99 = safe zone, 1.23–2.99 = grey zone, < 1.23 = distress zone.
    # Neutral default 2.0 = mid-grey (avoids penalising stocks not yet in 150-stock batch).
    feat['altman_z']        = num('altman_z', 2.0).clip(-5, 15)
    feat['altman_distress'] = (num('altman_z', 2.0) < 1.23).astype(np.float32)
    # Ohlson O-Score: log-odds of failure; negative = lower failure probability.
    # Neutral default -2.0 (moderate safety, representative of a typical listed company).
    feat['ohlson_o']        = num('ohlson_o', -2.0).clip(-10, 5)
    # Graham Number: Graham's intrinsic-value estimate is an absolute price, not directly
    # usable by the model at the stock's own price scale -- expressed as % discount/premium
    # vs current price, same pattern as target_upside_pct above. Positive = undervalued
    # (price below Graham fair value); negative = overvalued. Neutral default 0.0 (fairly
    # valued) rather than dropping the row when either side of the ratio is missing/zero.
    feat['graham_discount_pct'] = ((num('graham_number', np.nan) - cmp_) / cmp_.replace(0, np.nan) * 100) \
        .fillna(0).clip(-100, 200)
    # DuPont ROE: MC's 3-way decomposed ROE (margin x turnover x leverage), distinct from
    # stock_fundamentals.return_on_equity (a different vendor/methodology) -- kept as its own
    # feature rather than merged, so the model can weigh them independently. Neutral default
    # 12.0 (a representative mid-range ROE for a typical listed company).
    feat['dupont_roe'] = num('dupont_score', 12.0).clip(-50, 100)

    # ── Insider activity (from insider_features.py → technical_signals) ──
    # > 0.5 = promoters/directors accumulating (strong India signal: insider buying rarely occurs
    # without conviction). Neutral 0.5 = no data; never penalises uncovered stocks.
    feat['insider_buy_pct_90d'] = num('insider_buy_pct_90d', 0.5).clip(0, 1)
    feat['insider_x_score']     = feat['insider_buy_pct_90d'] * feat['signal_score']

    # ── Intraday microstructure (from intraday_features.py → technical_signals) ──
    # opening_range_break: trend direction relative to first 30-min range.
    # 1.0 = upside breakout; -1.0 = breakdown; 0.0 = no data or inside range.
    feat['opening_range_break']  = num('opening_range_break',  0.0).clip(-1, 1)
    # vwap_deviation_pct: close vs session VWAP. Positive = institutional demand bid.
    feat['vwap_deviation_pct']   = num('vwap_deviation_pct',   0.0).clip(-10, 10)
    # first_hour_vol_share: front-loaded volume (institutional activity at the open).
    feat['first_hour_vol_share'] = num('first_hour_vol_share', 0.5).clip(0, 1)

    # ── Anchored VWAP (from avwap_features.py) ──
    # avwap_deviation_pct: (close − 20d rolling VWAP) / vwap * 100.
    # Positive = price above multi-day supply/demand equilibrium (bullish structure).
    # Neutral default 0.0 (at equilibrium); capped at ±15% (extreme overextension).
    feat['avwap_deviation_pct'] = num('avwap_deviation_pct', 0.0).clip(-15, 15)
    # Interaction: strong signal with price already extended above AVWAP → mean-reversion risk
    feat['avwap_x_score'] = feat['avwap_deviation_pct'] * feat['signal_score'] / 10.0

    # ── Microstructure signals (OFI, VPIN, VWAP z-score, relative volume) ──
    # ofi_20: 20-period order flow imbalance (signed volume / total volume).
    # Positive = buying pressure accumulation; negative = distribution.
    # Normalized to [-1, 1]; neutral default 0.0.
    feat['ofi_20'] = num('ofi_20', 0.0).clip(-1, 1)
    # vpin_50: 50-period Volume-Synchronized Probability of Informed Trading proxy.
    # Higher = more informed trading (toxic flow) → wider spreads, worse fills.
    # Range [0, 1]; neutral default 0.3 (typical daily-bar background).
    feat['vpin_50'] = num('vpin_50', 0.3).clip(0, 1)
    # vwap_zscore_20: z-score of VWAP deviation over 20-day lookback.
    # |z| > 2 = statistically extended from VWAP (mean-reversion risk).
    # Neutral default 0.0 (at VWAP); capped at ±4.
    feat['vwap_zscore_20'] = num('vwap_zscore_20', 0.0).clip(-4, 4)
    # rel_vol_20: current volume / 20-day average volume.
    # > 1.5 = unusually high activity (institutional); < 0.5 = low interest.
    # Neutral default 1.0; capped at 5.0.
    feat['rel_vol_20'] = num('rel_vol_20', 1.0).clip(0, 5)
    # Interaction: high OFI × high relative volume = strong volume-confirmed buying
    feat['ofi_x_relvol'] = feat['ofi_20'] * (feat['rel_vol_20'] - 1.0).clip(-1, 4) / 4.0
    # Interaction: high VPIN × strong signal = potential adverse selection (fade)
    feat['vpin_x_score'] = feat['vpin_50'] * feat['signal_score'] / 10.0

    # ── OI-change delta (from oi_delta_features.py) ──
    # oi_net_change_pct: day-over-day % change in total open interest (calls + puts).
    # > 0 = OI building (new directional positions) → confirms the current move.
    # < 0 = OI unwinding (covering) → potential reversal / reduced conviction.
    # Neutral default 0.0; capped at ±30% (1 SD ≈ 5%, rare spikes excluded).
    feat['oi_net_change_pct'] = num('oi_net_change_pct', 0.0).clip(-30, 30)

    # ── Earnings beat/miss history (from earnings_beat_features.py) ──
    # eps_beat_last_q: most recent quarter result vs consensus (+1 beat / 0 inline / -1 miss).
    # Neutral default 0 (inline/unknown). Sustained beats signal management credibility.
    feat['eps_beat_last_q']    = num('eps_beat_last_q',    0.0).clip(-1, 1)
    # eps_beat_streak_4q: consecutive beats over last 4 quarters (0-4).
    feat['eps_beat_streak_4q'] = num('eps_beat_streak_4q', 0.0).clip(0, 4)
    # eps_miss_streak_4q: consecutive misses over last 4 quarters (0-4).
    feat['eps_miss_streak_4q'] = num('eps_miss_streak_4q', 0.0).clip(0, 4)
    # eps_surprise_last_yr: actual EPS vs consensus for most recent annual period (%).
    # Positive = beat; negative = miss. Neutral default 0 (no data / inline).
    # Capped at ±30% (larger moves are typically data anomalies or tiny-cap stocks).
    feat['eps_surprise_last_yr'] = num('eps_surprise_last_yr', 0.0).clip(-30, 30)
    # eps_estimate_dispersion: (high − low) / avg for most recent annual EPS estimate.
    # Low = tight analyst consensus (high conviction); high = wide disagreement (uncertain).
    # Neutral default 0.2 (typical mid-cap dispersion); capped at 1.0.
    feat['eps_estimate_dispersion'] = num('eps_estimate_dispersion', 0.2).clip(0, 1)

    # ── F&O Rollover (from fno_rollover_fetcher.py → technical_signals) ──
    # rollover_pct: next_month_OI / (near + next) × 100.
    # High rollover (>55%) near expiry = institutions staying long → bullish continuation.
    # cost_of_carry_ann: annualised futures basis (%). Positive = contango; negative = backwardation.
    feat['rollover_pct']      = num('rollover_pct',      40.0).clip(0, 100) / 100.0
    feat['cost_of_carry_ann'] = num('cost_of_carry_ann',  0.0).clip(-30, 30)
    # High rollover + strong upward carry → smart money positioned bullish
    feat['rollover_x_score']  = feat['rollover_pct'] * feat['signal_score']

    # ── Block Deals (from block_deal_fetcher.py → technical_signals) ──
    # block_deal_net_qty: buy_qty − sell_qty on NSE block-deal window.
    # Positive = accumulation; negative = distribution. Log-scaled to handle outliers.
    block_raw = df.get('block_deal_net_qty', pd.Series(0, index=df.index)).fillna(0).astype(float)
    feat['block_deal_net_log']   = np.sign(block_raw) * np.log1p(block_raw.abs())
    feat['block_deal_value_cr']  = num('block_deal_value_cr', 0.0).clip(0, 500) / 500.0

    # ── Trendlyne EPS TTM + DVM (from trendlyne_fundamentals_fetcher.py → technical_signals) ──
    # EPS growth is the single strongest fundamental momentum signal in literature.
    # YoY: consistent improvement in earnings power; QoQ: short-term acceleration.
    # Acceleration (delta-of-delta) captures inflection points missed by level/growth alone.
    feat['eps_ttm']          = num('eps_ttm',         5.0).clip(0, 500) / 500.0  # normalised level
    feat['eps_growth_yoy']   = num('eps_growth_yoy',  0.0).clip(-100, 200)       # %
    feat['eps_growth_qoq']   = num('eps_growth_qoq',  0.0).clip(-50, 100)        # %
    feat['eps_acceleration'] = num('eps_acceleration', 0.0).clip(-100, 100)       # Δ%YoY
    # EPS momentum × signal conviction interaction
    feat['eps_yoy_x_score']  = feat['eps_growth_yoy'].clip(-50, 100) * feat['signal_score'] / 50.0

    # Trendlyne DVM scores (0–100, higher = better on each dimension):
    #   dvm_durability = business quality / consistency
    #   dvm_valuation  = cheapness vs fair value (high = cheap)
    #   dvm_momentum   = price + earnings momentum
    feat['dvm_durability'] = num('dvm_durability', 50.0).clip(0, 100) / 100.0
    feat['dvm_valuation']  = num('dvm_valuation',  50.0).clip(0, 100) / 100.0
    feat['dvm_momentum']   = num('dvm_momentum',   50.0).clip(0, 100) / 100.0
    # High durability + high signal = confirmation from fundamentals
    feat['dvm_dur_x_score'] = feat['dvm_durability'] * feat['signal_score']

    # PE TTM: valuation context — high P/E means market priced-in growth (risk of miss)
    feat['pe_ttm'] = num('pe_ttm', 25.0).clip(0, 100) / 100.0  # normalised; >100 capped

    # ── PE/PB percentile ranks (from trendlyne_fundamentals_fetcher.py) ──
    # Percentile rank vs own 252d history is more predictive than raw P/E — it captures
    # whether the stock is cheap/expensive relative to its own historical norm.
    feat['pe_pct_rank_252d']  = num('pe_pct_rank_252d', 50.0).clip(0, 100) / 100.0
    feat['pe_vs_median_1yr']  = num('pe_vs_median_1yr', 0.0).clip(-50, 100)
    feat['pb_pct_rank_252d']  = num('pb_pct_rank_252d', 50.0).clip(0, 100) / 100.0
    feat['div_yield_ttm']     = num('div_yield_ttm', 1.0).clip(0, 10)
    # Valuation headroom × conviction: cheap PE percentile + strong signal = better odds
    feat['pe_rank_x_score']   = (1.0 - feat['pe_pct_rank_252d']) * feat['signal_score']

    # ── Trendlyne Advanced Technical (from trendlyne_adv_tech_fetcher.py) ──
    # MA and oscillator consensus from Trendlyne's computed signals (16 MAs, 9 oscillators).
    feat['ma_bull_frac']       = num('ma_bull_frac', 0.5).clip(0, 1)
    feat['osc_bull_frac']      = num('osc_bull_frac', 0.5).clip(0, 1)
    feat['adx_tl']             = num('adx_tl', 25.0).clip(0, 100) / 100.0
    feat['atr_pct_tl']         = num('atr_pct_tl', 2.0).clip(0, 10) / 10.0
    feat['mfi_tl']             = num('mfi_tl', 50.0).clip(0, 100) / 100.0
    feat['pivot_dist_pct_tl']  = num('pivot_dist_pct_tl', 0.0).clip(-10, 10)
    feat['delivery_avg_1m_tl'] = num('delivery_avg_1m_tl', 50.0).clip(0, 100) / 100.0
    feat['beta_1y_tl']         = num('beta_1y_tl', 1.0).clip(0, 3)
    # Price momentum by horizon (Trendlyne computes vs Nifty-adjusted)
    feat['ret_1m_tl']          = num('ret_1m_tl', 0.0).clip(-30, 50)
    feat['ret_3m_tl']          = num('ret_3m_tl', 0.0).clip(-40, 80)
    feat['ret_6m_tl']          = num('ret_6m_tl', 0.0).clip(-50, 100)
    feat['ret_1y_tl']          = num('ret_1y_tl', 0.0).clip(-60, 150)
    # Strong trend + high MA alignment = momentum confirmation
    feat['ma_x_adx']           = feat['ma_bull_frac'] * feat['adx_tl']

    # ── Analyst Consensus (from trendlyne_overview_fetcher.py) ──
    # Broker target upside is a direct measure of fundamental analyst conviction.
    # analyst_upside_pct > 20% = strong buy zone; < 0 = overvalued per consensus.
    feat['analyst_upside_pct'] = num('analyst_upside_pct', 0.0).clip(-50, 100)
    feat['analyst_count_log']  = np.log1p(num('analyst_count', 0).clip(lower=0))
    # NOTE: distinct from analyst_buy_pct above (MC's analyst_estimates_history AS-OF join) —
    # this is Trendlyne's own reported consensus, a different source. Was accidentally assigned
    # the SAME column name as the MC feature, silently overwriting it (the MC value was computed
    # then immediately discarded on every row, since Trendlyne coverage is close to universal and
    # this line always ran last) — that bug meant the MC AS-OF analyst_buy_pct never reached the
    # model despite the E1 data-gap program shipping it. Keep both as separate features.
    feat['analyst_buy_pct_tl'] = num('analyst_buy_pct', 50.0).clip(0, 100) / 100.0
    # Upside × signal conviction: high analyst target + strong signal = high-confidence entry
    feat['analyst_x_score']    = feat['analyst_upside_pct'].clip(0, 100) * feat['signal_score'] / 100.0


    # ── Fundamental Profile (from trendlyne_overview_fetcher.py) ──
    # Quality factors: ROE/ROCE capture returns on capital; margins capture pricing power.
    feat['roe_annual']      = num('roe_annual', 15.0).clip(0, 100) / 100.0
    feat['roce_annual']     = num('roce_annual', 15.0).clip(0, 100) / 100.0
    feat['ebitda_margin']   = num('ebitda_margin', 15.0).clip(0, 60) / 60.0
    feat['np_margin']       = num('np_margin', 8.0).clip(-20, 40) / 40.0
    feat['promoter_pct']    = num('promoter_pct', 50.0).clip(0, 100) / 100.0
    feat['fii_pct_tl']      = num('fii_pct', 10.0).clip(0, 80) / 80.0
    feat['mf_pct_tl']       = num('mf_pct', 5.0).clip(0, 60) / 60.0
    feat['pledge_pct']      = num('pledge_pct', 5.0).clip(0, 100) / 100.0
    feat['promoter_chg_qoq'] = num('promoter_chg_qoq', 0.0).clip(-10, 10) / 10.0
    feat['fii_chg_qoq']      = num('fii_chg_qoq', 0.0).clip(-10, 10) / 10.0
    feat['mf_chg_qoq_tl']    = num('mf_chg_qoq', 0.0).clip(-10, 10) / 10.0
    feat['pledge_chg_qoq']   = num('pledge_chg_qoq', 0.0).clip(-10, 10) / 10.0
    feat['inst_chg_qoq']     = (feat['fii_chg_qoq'] + feat['mf_chg_qoq_tl']).clip(-2, 2)
    # Revenue and profit growth (quarterly YoY)
    feat['rev_growth_yoy_q'] = num('rev_growth_yoy_q', 0.0).clip(-50, 100)
    feat['np_growth_yoy_q']  = num('np_growth_yoy_q', 0.0).clip(-100, 200)
    # Quality × price: high-ROE stock with bullish signal = higher success probability
    feat['roe_x_score']     = feat['roe_annual'] * feat['signal_score']
    # Days since last dividend (freshness of income signal)
    feat['div_recency']     = np.log1p(num('days_since_dividend', 90).clip(0, 365))
    feat['last_div_log']    = np.log1p(num('last_dividend_amt', 0.0).clip(lower=0))
    # Forward-looking: ex-div in <7 days → mechanical price drop risk; board meeting soon → pre-earnings drift.
    feat['near_ex_div']     = (num('days_to_ex_div', 999).clip(0, 30) < 3).astype(float)
    feat['days_to_ex_div']  = num('days_to_ex_div', 30).clip(0, 30) / 30.0     # 0=today, 1=30d+
    feat['upcoming_div_yield'] = num('upcoming_div_pct', 0.0).clip(0, 15)      # % yield (attractive if >2%)
    feat['near_board_mtg']  = (num('days_to_board_meeting', 999).clip(0, 30) <= 5).astype(float)

    # ── MC Pricefeed (from mc_pricefeed_fetcher.py) ──
    # 52-week position: near 52w high = momentum; near 52w low = reversal candidate
    feat['mc_52w_high_dist'] = num('mc_52w_high_dist_pct', -10.0).clip(-60, 0)      # dist from 52wH (≤0)
    feat['mc_52w_low_dist']  = num('mc_52w_low_dist_pct',  20.0).clip(0, 100)       # dist from 52wL (≥0)
    feat['mc_days_from_52wh']= np.log1p(num('mc_days_from_52wh', 90).clip(0, 365))  # log-days since peak
    # CAGR: long-run price trend (quality of business compound growth)
    feat['mc_cagr_3y']       = num('mc_cagr_3y', 10.0).clip(-30, 100)
    feat['mc_cagr_5y']       = num('mc_cagr_5y', 10.0).clip(-30, 100)
    # Industry P/E and relative valuation (IND_PE = avg PE of entire sector)
    feat['mc_ind_pe']        = num('mc_ind_pe', 30.0).clip(5, 100) / 100.0
    feat['mc_pe_vs_ind']     = num('mc_pe_vs_ind', 0.0).clip(-0.5, 1.0)   # PE/IND_PE - 1
    feat['mc_consensus_pe']  = num('mc_consensus_pe', 25.0).clip(0, 100) / 100.0
    # MA distance: price above/below 50 and 200 DMA
    feat['mc_ma50_dist']     = num('mc_ma50_dist_pct', 0.0).clip(-20, 20)
    feat['mc_ma200_dist']    = num('mc_ma200_dist_pct', 0.0).clip(-30, 30)
    # Delivery % 20-day average (institutional quality of trading)
    feat['mc_del_pct_20d']   = num('mc_del_pct_20d', 50.0).clip(0, 100) / 100.0
    # Volume ratio (today vs 20d avg): >1 = unusual activity
    feat['mc_vol_ratio_log'] = np.log1p(num('mc_vol_ratio', 1.0).clip(lower=0))
    # Distance to upper circuit limit: near circuit = high volatility risk
    feat['mc_circuit_dist']  = num('mc_circuit_dist_pct', 10.0).clip(0, 20)
    # MA golden/death cross indicator: both above 200DMA = uptrend confirmation
    feat['mc_above_200dma']  = (feat['mc_ma200_dist'] > 0).astype(float)
    feat['mc_above_50dma']   = (feat['mc_ma50_dist'] > 0).astype(float)
    # 30DMA and 150DMA fill the gap between 50DMA and 200DMA (trend regime)
    feat['mc_ma30_dist']     = num('mc_ma30_dist_pct',  0.0).clip(-15, 15)
    feat['mc_ma150_dist']    = num('mc_ma150_dist_pct', 0.0).clip(-25, 25)
    feat['mc_above_150dma']  = (feat['mc_ma150_dist'] > 0).astype(float)

    # Delivery % at 3d vs 20d baseline: rising = institutional accumulation accelerating
    feat['mc_del_pct_3d']     = num('mc_del_pct_3d',    50.0).clip(0, 100) / 100.0
    feat['mc_del_acceleration']= num('mc_del_acceleration', 0.0).clip(-0.5, 1.0)  # (d3/d20-1)
    # F&O eligibility proxy: indices/large-cap = higher liquidity + institutional tracking
    feat['mc_fno_eligible']   = num('mc_fno_eligible', 0).clip(0, 1)

    # 3-day and YTD returns: very recent price action + calendar momentum
    feat['mc_3d_return']      = num('mc_3d_return',  0.0).clip(-15, 15)
    feat['mc_ytd_return']     = num('mc_ytd_return', 0.0).clip(-50, 100)

    # Consensus earnings vs actual: positive = stock beating analyst consensus EPS (key signal)
    feat['mc_eps_vs_cons']    = num('mc_eps_vs_cons', 0.0).clip(-30, 30)       # % beat/miss
    # Forward PE discount: negative = analysts expect earnings growth (price looks cheap fwd)
    feat['mc_pe_fwd_discount']= num('mc_pe_fwd_discount', 0.0).clip(-0.5, 0.5)
    # Consensus P/B: analyst-mean book value ratio (smoother than trailing PB)
    feat['mc_consensus_pb']   = num('mc_consensus_pb', 3.0).clip(0, 20) / 20.0
    # 10-year CAGR: very long-run quality signal (compound machines vs mean-reversion candidates)
    feat['mc_cagr_10y']       = num('mc_cagr_10y', 10.0).clip(-10, 50)
    # P/Cash earnings: less distorted by depreciation than P/E (capex-heavy sector signal)
    feat['mc_price_cash']     = num('mc_price_cash', 25.0).clip(0, 100) / 100.0
    # Interaction: EPS beat × signal score → conviction amplifier
    feat['mc_eps_x_score']    = feat['mc_eps_vs_cons'].clip(0, 30) / 30.0 * feat['signal_score']
    # Consensus EPS (level): lower-than-market consensus = low bar to beat
    feat['mc_consensus_eps']  = num('mc_consensus_eps', 20.0).clip(0.1, 500)
    feat['mc_consensus_eps_log'] = np.log1p(feat['mc_consensus_eps'])

    # ── MC Chart Patterns (from mc_chart_patterns_fetcher.py) ──
    # MC's professional pattern analysis: bullish/bearish count from technical charts.
    # bull_count=3 means 3 active buy-side patterns; net_score=bull-bear.
    feat['mc_cp_bull_count'] = num('mc_cp_bull_count', 0).clip(0, 12) / 12.0    # normalised
    feat['mc_cp_bear_count'] = num('mc_cp_bear_count', 0).clip(0, 12) / 12.0
    feat['mc_cp_net_score']  = num('mc_cp_net_score', 0).clip(-12, 12) / 12.0
    feat['mc_cp_target_pct'] = num('mc_cp_avg_target_pct', 0.0).clip(0, 30)     # avg upside %
    # Pattern conviction × signal conviction: overlapping bull signals
    feat['mc_cp_x_score']    = feat['mc_cp_net_score'].clip(lower=0) * feat['signal_score']

    # ── Trendlyne Price Analysis (from trendlyne_price_analysis_fetcher.py) ──
    # Cross-sectional alpha: outperforming Nifty suggests stock-specific momentum
    feat['tl_alpha_nifty_1m'] = num('tl_vs_nifty_1m', 0.0).clip(-20, 30)
    feat['tl_alpha_nifty_3m'] = num('tl_vs_nifty_3m', 0.0).clip(-30, 50)
    feat['tl_alpha_nifty_6m'] = num('tl_vs_nifty_6m', 0.0).clip(-40, 70)
    feat['tl_alpha_ind_1m']   = num('tl_vs_ind_1m',   0.0).clip(-20, 30)
    feat['tl_alpha_ind_3m']   = num('tl_vs_ind_3m',   0.0).clip(-30, 50)
    # Monthly seasonality: 5-year avg return for current calendar month
    feat['tl_seasonality']   = num('tl_seasonal_month_5y', 0.0).clip(-10, 20)
    # Distance from quarterly high/low
    feat['tl_3m_high_dist']  = num('tl_dist_3m_high_pct', -5.0).clip(-40, 0)   # ≤0
    feat['tl_3m_low_dist']   = num('tl_dist_3m_low_pct',  10.0).clip(0, 80)    # ≥0
    # Alpha persistence: positive 3M alpha + positive seasonal = sustained momentum
    feat['tl_alpha_x_season'] = feat['tl_alpha_nifty_3m'].clip(0, 50) * feat['tl_seasonality'].clip(0, 20) / 50.0

    # ── NiftyTrader F&O Dashboard (from nt_dashboard_fetcher.py) ──
    # Max pain: price gravitates toward max_pain near expiry (market-maker pinning effect).
    # Negative dist = price below max pain = upward pull; large positive = sell pressure expected.
    feat['nt_max_pain_dist'] = num('nt_max_pain_dist_pct', 0.0).clip(-15, 15)
    feat['nt_near_max_pain'] = (feat['nt_max_pain_dist'].abs() < 3.0).astype(float)  # within 3% = gravitational zone
    # OI direction: (puts_Δoi - calls_Δoi) / total_oi. Positive = put side building (bearish).
    # Negative = calls unwound faster than puts (bullish smart-money signal).
    feat['nt_oi_direction']  = num('nt_oi_direction', 0.0).clip(-0.3, 0.3)
    # PCR: <1 = more call OI than put OI (often contrarian bullish when extreme)
    feat['nt_pcr']           = num('nt_pcr', 1.0).clip(0, 3)
    # Option volume: log-scaled activity — high volume = event anticipation / institutional move
    feat['nt_option_vol']    = num('nt_option_volume_log', 0.0).clip(0, 25)
    # Interaction: bearish OI direction weakening an already-low signal score = conviction short
    feat['nt_oi_x_score']    = feat['nt_oi_direction'] * feat['signal_score']  # negative = bearish pile-on

    # ── Historical Volatility (from hv_features.py, computed on stock_ohlcv) ──
    # Low HV = calm stock, fewer false breakouts. iv_hv_ratio > 1 = options overpriced vs realized.
    feat['hv_20d']           = num('hv_20d', 20.0).clip(5, 80) / 80.0
    feat['hv_60d']           = num('hv_60d', 22.0).clip(5, 80) / 80.0
    feat['hv_ratio_60_20']   = (num('hv_60d', 22.0) / num('hv_20d', 20.0).replace(0, np.nan)).fillna(1.0).clip(0.5, 2.0)
    feat['iv_hv_ratio']      = num('iv_hv_ratio', 1.0).clip(0, 5) / 5.0

    # ── Analyst estimate revision (from analyst_revision.py) ──
    # Upward EPS revisions predict sustained demand (institutional mandate buying). Top quant factor.
    feat['eps_rev_3m']       = num('eps_revision_3m_pct', 0.0).clip(-30, 30)
    feat['target_rev_3m']    = num('target_revision_3m_pct', 0.0).clip(-20, 20)
    feat['analyst_chg']      = num('analyst_count_chg', 0).clip(-5, 5) / 5.0
    # Interaction: rising estimates + strong score = high-conviction long
    feat['eps_rev_x_score']  = feat['eps_rev_3m'].clip(0, 30) / 30.0 * feat['signal_score']


    # ── Sector-relative RS (from relative_strength.py extension) ──
    # Distinguishes sector leaders from laggards — absolute RS can't see this.
    feat['rs_vs_sector_21d'] = num('rs_vs_sector_21d', 0.0).clip(-15, 15)
    feat['rs_vs_sector_63d'] = num('rs_vs_sector_63d', 0.0).clip(-20, 20)
    feat['sector_leader']    = (feat['rs_vs_sector_21d'] > 2.0).astype(float)

    # ── Surveillance risk flags (from asm_gsm_fetcher.py) ──
    # ASM = 100% margin → institutional forced selling; GSM stage 5-6 = near-untradeable.
    feat['asm_flag']         = num('asm_flag', 0).clip(0, 1)
    feat['gsm_severity']     = num('gsm_stage', 0).clip(0, 6) / 6.0
    feat['surveillance_risk'] = feat['asm_flag'] + feat['gsm_severity']  # 0=clean, >0=risk

    # ── Commodity / FX sensitivity (from commodity_sensitivity.py) ──
    # Sector-routing signal: crude_corr>0.4 = oil/aviation; dxy_corr<-0.3 = IT exporters.
    feat['crude_corr']       = num('crude_corr_90d', 0.0).clip(-1, 1)
    feat['gold_corr']        = num('gold_corr_90d', 0.0).clip(-1, 1)
    feat['dxy_corr']         = num('dxy_corr_90d', 0.0).clip(-1, 1)
    feat['sp500_corr']       = num('sp500_corr_90d', 0.0).clip(-1, 1)

    # ── Broker recommendation events (from mc_broker_reco_fetcher.py) ──
    # Fresh named-broker BUY initiations drive institutional mandate demand for 2-4 weeks.
    feat['broker_buy_7d']    = num('mc_broker_buy_7d', 0).clip(0, 10) / 10.0
    feat['broker_sell_7d']   = num('mc_broker_sell_7d', 0).clip(0, 10) / 10.0
    feat['broker_net_7d']    = feat['broker_buy_7d'] - feat['broker_sell_7d']
    feat['broker_upside']    = num('mc_broker_upside', 0.0).clip(0, 60) / 60.0
    # Interaction: high upside target + good signal score = conviction
    feat['broker_x_score']   = feat['broker_upside'] * feat['signal_score']

    # ── Market-level macro regime (from global_macro_fetcher + preopen_fetcher) ──
    # These are cross-sectional constants (same for all stocks) but encode the risk regime.
    feat['gift_nifty_pct']   = num('gift_nifty_pct', 0.0).clip(-3, 3)
    feat['nifty_gex']        = num('nifty_gex', 0.0).clip(-50, 50) / 50.0  # dealer GEX in ₹B
    feat['nifty_long_gamma'] = (feat['nifty_gex'] > 0).astype(float)  # 1=mean-rev, 0=trend
    feat['india_10y']        = num('india_10y', 6.5).clip(5, 9) / 9.0
    feat['india_us_spread']  = num('india_us_spread', 2.0).clip(0, 5) / 5.0
    feat['high_impact_3d']   = num('high_impact_3d', 0).clip(0, 5) / 5.0  # macro event risk
    feat['asia_sentiment']   = num('asia_sentiment', 0.0).clip(-3, 3)
    feat['global_risk']      = num('global_risk', 0.0).clip(-3, 3)
    feat['risk_on']          = (feat['global_risk'] > 0).astype(float)  # 1=global risk-on
    # Interaction: risk-on regime × bullish signal = higher conviction
    feat['risk_x_score']     = feat['global_risk'].clip(0, 3) / 3.0 * feat['signal_score']
    # Indian ADR overnight bullishness (0-100 → 0-1). >60 = institutional risk-on for India.
    feat['adrs_bullish']     = num('adrs_bullish_pct', 50.0).clip(0, 100) / 100.0

    # Market Mood Index (mmi_fetcher.py → macro_asset_prices INDIA_MMI, 0-100 fear/greed).
    # A raw market-level scalar didn't help the per-stock model (see india_vix, below), so MMI
    # is used two ways that DO vary per stock: (1) mmi_x_score — sentiment confirming a stock's
    # own signal; (2) mmi_extreme_fear — contrarian flag, extreme-fear days historically precede
    # bounces. Candidate features: the ensemble.pkl promotion bar keeps them out of production
    # unless they improve held-out AUC. Neutral default 50 for the pre-collection history.
    feat['mmi_norm']         = num('india_mmi', 50.0).clip(0, 100) / 100.0
    feat['mmi_x_score']      = feat['mmi_norm'] * feat['signal_score']
    feat['mmi_extreme_fear'] = (feat['mmi_norm'] < 0.30).astype(float)
    # USD/INR daily return — negative = INR strengthening (bullish for importers, bearish for IT).
    feat['usdinr_ret']       = num('usdinr_ret_1d', 0.0).clip(-2, 2)
    # Leading Asian indices (close before India opens) — strongest same-day predictor.
    feat['nikkei_ret']       = num('nikkei_ret_1d', 0.0).clip(-8, 8)
    feat['hangseng_ret']     = num('hangseng_ret_1d', 0.0).clip(-8, 8)
    # Composite Asia+ADR risk signal
    feat['asia_adr_risk']    = (feat['asia_sentiment'] + feat['adrs_bullish'] * 2 - 1).clip(-3, 3)

    # ── Earnings calendar & PEAD (from mc_earnings_fetcher.py) ──
    # Pre-earnings: stocks drift up avg 2-3% in 5 days before results (Jegadeesh-Livnat).
    # Post-earnings PEAD: BP category stocks drift up 60 days; NT drift down (Bernard 1992).
    feat['days_to_results']    = num('days_to_next_results', 30).clip(0, 30) / 30.0
    feat['near_results']       = (num('days_to_next_results', 30) <= 5).astype(float)
    feat['cat_yoy']            = num('earnings_category_yoy', 0).clip(-2, 2) / 2.0
    feat['cat_qoq']            = num('earnings_category_qoq', 0).clip(-2, 2) / 2.0
    feat['np_growth_yoy']      = num('earnings_np_growth_yoy', 0.0).clip(-50, 100) / 100.0
    feat['np_growth_qoq']      = num('earnings_np_growth_qoq', 0.0).clip(-50, 100) / 100.0
    feat['shocker_flag']       = num('earnings_shocker_flag', 0).clip(0, 1)
    feat['shocker_gain']       = num('earnings_shocker_gain', 0.0).clip(0, 200) / 200.0
    # beat_pct: % above/below analyst consensus. Positive=beat, negative=miss.
    feat['mc_beat_pct']        = num('mc_eps_vs_cons', 0.0).clip(-100, 200) / 100.0
    feat['beat_magnitude']     = feat['mc_beat_pct'].clip(0, 2)  # how much beat (0 if miss)
    feat['miss_magnitude']     = (-feat['mc_beat_pct']).clip(0, 1)  # how much miss (0 if beat)
    # Turnaround stocks: high volatility + mean-reversion opportunity
    feat['positive_turnaround'] = num('positive_turnaround', 0).clip(0, 1)
    feat['negative_turnaround'] = num('negative_turnaround', 0).clip(0, 1)
    # Market earnings breadth: below 0.5 means majority of stocks disappointing
    feat['earnings_breadth']   = num('high_impact_3d', 0.5).clip(0, 1)  # reuse macro slot if needed
    # Interaction: BP category + strong signal = highest PEAD conviction
    feat['pead_signal']        = feat['cat_yoy'].clip(0, 1) * feat['signal_score']

    # ── Sector earnings quality (from mc_sector_earnings via JOIN) ──
    # Stock in sector where NP growing >15% YoY = earnings tailwind for all stocks in that sector.
    # The table keeps only the latest fetch, so the training queries select NULL: joining it put today's
    # growth on past rows, and a fetched_at cut-off left one sector with values while scoring fills 21
    # (AF-20261225-22). Constant in training, so a retrain drops or ignores them. Restore with a history table.
    feat['sector_np_yoy']      = num('sector_np_growth_yoy', 0.0).clip(-20, 40) / 40.0
    feat['sector_np_qoq']      = num('sector_np_growth_qoq', 0.0).clip(-20, 30) / 30.0
    feat['sector_rev_yoy']     = num('sector_rev_growth_yoy', 0.0).clip(-10, 20) / 20.0
    feat['sector_earnings_up'] = (feat['sector_np_yoy'] > 0.25).astype(float)  # sector NP>10% tailwind

    # ── Sector F&O sentiment (from sector_fo_sentiment via AS-OF JOIN) ──
    # sector_pcr > 1 = net put buying (bearish hedging); < 0.8 = call-heavy (bullish bias).
    # Neutral default 1.0 = balanced. Log of sector OI captures flow volume intensity.
    raw_pcr = num('sector_pcr', 1.0).clip(0.3, 3.0)
    feat['sector_pcr_norm']     = (raw_pcr - 1.0).clip(-1, 1)  # centred: negative = bullish flow
    feat['sector_oi_log']       = np.log1p(num('sector_call_oi', 0).clip(lower=0) +
                                         num('sector_put_oi',  0).clip(lower=0))
    feat['sector_fo_bullish']   = (raw_pcr < 0.8).astype(np.float32)   # strong call OI dominance

    # ── Market-level earnings breadth (from macro_snap + mc_earnings_fetcher dashboard) ──
    feat['mkt_np_yoy']         = num('market_np_yoy', 10.0).clip(-10, 40) / 40.0
    feat['earnings_breadth_m'] = num('earnings_breadth_mkt', 0.5).clip(0, 1)  # >0.5 = majority positive

    # ── Index membership (passive ETF flow signal) ──
    feat['is_nifty50']   = num('is_nifty50',  0.0).clip(0, 1)
    feat['is_nifty100']  = num('is_nifty100', 0.0).clip(0, 1)
    feat['nifty_tier']   = num('nifty_tier',  0.0).clip(0, 250) / 250.0  # 50=top→0.2, 0=none→0

    # ── Promoter pledge trend (deleveraging = bullish, increasing = distress) ──
    feat['pledge_chg_90d']    = num('pledge_chg_90d', 0.0).clip(-10, 10) / 10.0
    feat['pledge_deleveraging'] = (feat['pledge_chg_90d'] < -0.2).astype(float)
    feat['pledge_distress']     = (feat['pledge_chg_90d'] > 0.2).astype(float)

    # ── Pre-open IEP signal (gap-up/gap-down expected at open) ──
    feat['iep_gap_pct']      = num('iep_gap_pct', 0.0).clip(-5, 5) / 5.0
    feat['preopen_imbalance']= num('preopen_imbalance', 0.0).clip(-1, 1)
    feat['gap_up_open']      = (feat['iep_gap_pct'] > 0.1).astype(float)

    # ── Per-stock option chain (expected move + GEX proxy) ──
    feat['expected_move_pct'] = num('expected_move_pct', 3.0).clip(0.5, 15) / 15.0
    feat['stock_gex_proxy']   = num('stock_gex_proxy', 0.0).clip(-1, 1)  # >0=mean-rev, <0=trending
    feat['low_expected_move'] = (feat['expected_move_pct'] < 0.15).astype(float)  # cheap options
    # IV term structure (next-month ATM IV minus near-month) -- negative (backwardation,
    # near-term IV priced above far-term) often anticipates a near-term event; default 0
    # (contango-neutral) when the second leg wasn't fetched for this row.
    feat['iv_term_slope']      = num('iv_term_slope', 0.0).clip(-0.15, 0.15)
    feat['iv_term_backwardation'] = (feat['iv_term_slope'] < -0.02).astype(float)

    # ── Provisional FII flow (T+0, available by 6 PM same day) ──
    feat['fii_net_today']  = num('fii_net_today', 0.0).clip(-5000, 5000) / 5000.0
    feat['fii_buying']     = (feat['fii_net_today'] > 0.1).astype(float)
    feat['fii_selling']    = (feat['fii_net_today'] < -0.1).astype(float)


    # ── India VIX (from macro_asset_prices — used in regime detection only) ──
    # Normalised to [0,1] over the 8-35 observable range. Used for regime-conditional
    # scoring layer; not fed to the per-stock classifier (tested, hurt held-out AUC).
    # feat['india_vix'] = num('india_vix', 15.0).clip(8, 35) / 35.0
    # feat['high_vix']  = (feat['india_vix'] > 0.57).astype(float)  # > 20 normalised

    # ── Second-order interactions (cross-signal alpha) ──────────────────────────
    # Analyst upgrade × sector RS: double-confirmation of institutional interest
    feat['eps_rev_x_rs']    = feat['eps_rev_3m'].clip(-1, 1) * feat.get('rs_vs_sector_21d', pd.Series(0.0, index=df.index)).clip(-1, 1)

    # Broker buy × IEP gap-up: institutional recommendation + pre-market momentum
    broker_buy_norm = num('mc_broker_buy_7d', 0.0).clip(0, 5) / 5.0
    feat['broker_x_iep']    = broker_buy_norm * feat['iep_gap_pct'].clip(0, 1)

    # EPS beat streak × near results: strongest PEAD setup
    feat['pead_confirmed']  = feat.get('eps_beat_streak', pd.Series(0.0, index=df.index)).clip(0, 1) * feat['near_results']

    # Low expected move × high RS: options cheap on a relative strength leader
    feat['cheap_opts_rs']   = feat['low_expected_move'] * feat.get('sector_leader', pd.Series(0.0, index=df.index))

    # FII buying × gift nifty positive: double market-risk-on confirmation
    feat['risk_on_confirm'] = feat['fii_buying'] * (feat['gift_nifty_pct'] > 0.1).astype(float)

    # High IV × earnings near: expensive options near results (sell premium signal)
    feat['iv_near_results'] = (num('iv_hv_ratio', 1.0) > 1.5).astype(float) * feat['near_results']

    # Nifty50 index member × bull GEX: passive flow + mean-reverting gamma environment
    feat['index_bull_gex']  = feat['is_nifty50'] * (1 - feat['nifty_long_gamma'])  # nifty50 in long-gamma = flow support

    # Pledge improving × strong FCF: deleveraging + cash generation = quality compound
    # TODO: enable once there's enough live fcf_yield_approx history to validate this interaction
    # (financial_ratios_fetcher.py now populates it via ET_Stats; was previously always 0 rows)
    # feat['quality_compound'] = feat['pledge_deleveraging'] * num('fcf_yield', 0.0).clip(0, 0.2) / 0.2

    # ── EPS surprise streak (from eps_surprise_fetcher.py) ──────────────────
    # TODO: enable once eps_surprise_fetcher populates eps_surprise_q1/q2 (currently 0 rows)
    # feat['eps_surprise_q1']      = num('eps_surprise_q1', 0.0).clip(-20, 20) / 20.0
    # feat['eps_surprise_q2']      = num('eps_surprise_q2', 0.0).clip(-20, 20) / 20.0
    feat['eps_beat_streak_norm'] = num('eps_beat_streak', 0.0).clip(0, 8) / 8.0
    feat['eps_miss_after_run']   = num('eps_miss_after_streak', 0.0).clip(0, 1)
    feat['rev_surprise_q1']      = num('rev_surprise_q1', 0.0).clip(-10, 10) / 10.0
    # feat['eps_momentum']         = feat['eps_surprise_q1'] * feat['eps_beat_streak_norm']  # streak × size — disabled: eps_surprise_q1 unpopulated

    # ── Financial quality: FCF + interest coverage (financial_ratios_fetcher.py) ──
    # CFO+CFI is only a labelled cash-after-investing proxy; it includes acquisitions,
    # disposals and securities-book flows and must never masquerade as free cash flow.
    # Only the four-quarter CFO-CapEx basis may drive FCF model features.
    if 'fcf_basis' in df.columns:
        true_fcf = df['fcf_basis'].astype('string').str.lower().eq('capex').fillna(False)
    else:
        true_fcf = pd.Series(False, index=df.index)
    feat['fcf_yield_norm']    = (num('fcf_yield', 0.0).clip(-5, 20) / 20.0).where(true_fcf, 0.0)
    feat['interest_cov']      = num('interest_coverage', 5.0).clip(0, 20) / 20.0
    feat['fcf_positive']      = num('fcf_positive', 0.0).clip(0, 1).where(true_fcf, 0.0)
    feat['debt_risk']         = num('debt_coverage_risk', 0.0).clip(0, 1)
    feat['quality_score']     = feat['fcf_positive'] * (1 - feat['debt_risk'])  # FCF+safe = quality

    # Ratio harvest (financial_ratios_fetcher.py — ET_Stats Ratio payload we already fetch).
    # Chosen to be orthogonal to the fundamentals_history block below (which already carries
    # ROE / D-E / margins / growth): ROCE + its YoY trend, quick ratio, EV/EBITDA, asset turnover,
    # CFO growth. Neutral-ish defaults so uncovered names are never penalised.
    feat['roce_norm']         = num('roce', 10.0).clip(-20, 50) / 50.0
    feat['roce_trend']        = num('roce_trend', 0.0).clip(-15, 15) / 15.0
    feat['quick_ratio_norm']  = num('quick_ratio', 1.0).clip(0, 3) / 3.0
    feat['ev_ebitda_norm']    = num('ev_ebitda', 15.0).clip(0, 50) / 50.0
    feat['asset_turnover']    = num('asset_turnover', 0.7).clip(0, 3) / 3.0
    feat['cfo_growth_norm']   = num('cfo_growth', 0.0).clip(-100, 100) / 100.0

    # ── 2026-07-23 harvest: universal solvency (same financial_ratios_fetcher.py payload) ──
    feat['interest_cov_posttax'] = num('interest_coverage_post_tax', 5.0).clip(0, 20) / 20.0
    feat['lt_de_norm']           = num('lt_de_ratio', 0.3).clip(0, 3) / 3.0
    feat['cfi_growth_norm']      = num('cfi_growth', 0.0).clip(-100, 100) / 100.0
    feat['cff_growth_norm']      = num('cff_growth', 0.0).clip(-100, 100) / 100.0
    feat['cfo_cagr_3y_norm']     = num('cfo_cagr_3y', 0.0).clip(-50, 100) / 100.0
    feat['cfi_cagr_3y_norm']     = num('cfi_cagr_3y', 0.0).clip(-50, 100) / 100.0
    feat['cff_cagr_3y_norm']     = num('cff_cagr_3y', 0.0).clip(-50, 100) / 100.0
    feat['cfo_cagr_5y_norm']     = num('cfo_cagr_5y', 0.0).clip(-50, 100) / 100.0
    feat['cfi_cagr_5y_norm']     = num('cfi_cagr_5y', 0.0).clip(-50, 100) / 100.0
    feat['cff_cagr_5y_norm']     = num('cff_cagr_5y', 0.0).clip(-50, 100) / 100.0

    # ── 2026-07-23 harvest: banking-only ratios (financial_ratios_fetcher.py ET_Stats
    # Ratio bucket, NULL for ~95% of the universe — non-bank/non-NBFC stocks). Neutral
    # mid-range defaults so an uncovered (non-bank) name is never penalised or rewarded;
    # a constant default carries no split information for tree models, exactly like the
    # roce/quick_ratio defaults above. num_branches is intentionally NOT wired here — it's
    # a raw headcount-style level correlated with bank size/market cap already in the
    # model, not a normalized quality ratio (see business_per_employee/branch below for
    # the per-unit versions that actually carry signal).
    feat['nim_norm']            = num('nim', 3.0).clip(-2, 8) / 8.0
    feat['cost_to_income_norm'] = num('cost_to_income', 45.0).clip(20, 90) / 90.0
    feat['int_inc_ea_norm']     = num('int_income_earning_assets', 7.0).clip(0, 15) / 15.0
    feat['non_int_inc_ea_norm'] = num('non_int_income_earning_assets', 1.0).clip(-2, 5) / 5.0
    feat['op_profit_ea_norm']   = num('op_profit_earning_assets', 0.3).clip(-2, 5) / 5.0
    feat['op_expense_ea_norm']  = num('op_expense_earning_assets', 1.5).clip(0, 5) / 5.0
    feat['int_exp_ea_norm']     = num('int_exp_earning_assets', 4.0).clip(0, 10) / 10.0
    feat['capital_adequacy_norm'] = num('capital_adequacy', 15.0).clip(5, 30) / 30.0
    feat['tier1_capital_norm']  = num('tier1_capital', 12.0).clip(0, 25) / 25.0
    feat['tier2_capital_norm']  = num('tier2_capital', 2.0).clip(0, 10) / 10.0
    feat['gross_npa_norm']      = num('gross_npa_pct', 3.0).clip(0, 20) / 20.0
    feat['net_npa_norm']        = num('net_npa_pct', 1.0).clip(0, 10) / 10.0
    feat['net_npa_adv_norm']    = num('net_npa_to_advances', 0.5).clip(0, 5) / 5.0
    feat['int_inc_per_emp_norm'] = num('int_income_per_employee', 0.1).clip(0, 1) / 1.0
    feat['np_per_emp_norm']     = num('np_per_employee', 0.05).clip(0, 1) / 1.0
    feat['biz_per_emp_norm']    = num('business_per_employee', 2.0).clip(0, 10) / 10.0
    feat['int_inc_per_branch_norm'] = num('int_income_per_branch', 2.0).clip(0, 10) / 10.0
    feat['np_per_branch_norm']  = num('np_per_branch', 0.5).clip(0, 5) / 5.0

    # Mutual-fund ownership flow (mf_stock_holdings_fetcher.py). Net MoM change in MF-held shares
    # is an institutional accumulation/distribution signal; fund-count is ownership breadth.
    feat['mf_net_flow']       = num('mf_net_share_chg_pct', 0.0).clip(-25, 25) / 25.0
    feat['mf_accumulating']   = (feat['mf_net_flow'] > 0).astype(float)
    feat['mf_breadth']        = (num('mf_fund_count', 0.0).clip(0, 500) / 500.0)
    feat['mf_add_breadth']    = (num('mf_funds_adding', 0.0).clip(0, 250) / 250.0)
    feat['mf_trim_breadth']   = (num('mf_funds_trimming', 0.0).clip(0, 250) / 250.0)
    feat['mf_add_trim_ratio'] = num('mf_add_trim_ratio', 1.0).clip(0, 10) / 10.0
    feat['mf_conviction']     = (feat['mf_net_flow'].clip(0, 1) * feat['mf_add_trim_ratio']).clip(0, 1)
    # Conviction depth (avg % of fund assets) + big-money direction (top-5 holders' net flow).
    feat['mf_pct_assets']     = num('mf_avg_pct_assets', 0.0).clip(0, 10) / 10.0
    feat['mf_big_fund_flow']  = num('mf_big_fund_flow', 0.0).clip(-25, 25) / 25.0
    # Peer-relative flow (ownership_relative.py): sector-demeaned flow + universe percentile.
    feat['mf_flow_vs_sector'] = num('mf_flow_vs_sector', 0.0).clip(-25, 25) / 25.0
    feat['mf_flow_rank']      = num('mf_flow_rank', 0.5).clip(0, 1)

    # ── Delivery % trend + block deals + short proxy (delivery_trend_fetcher.py) ──
    feat['delivery_trend']   = num('delivery_trend_30d', 0.0).clip(-20, 20) / 20.0
    feat['block_deal']       = num('block_deal_flag', 0.0).clip(0, 1)
    feat['block_sell']       = (num('block_deal_direction', 0.0) < -0.5).astype(float)
    feat['short_proxy']      = num('short_interest_proxy', 0.3).clip(0, 1)
    feat['high_short']       = (feat['short_proxy'] > 0.55).astype(float)  # put-heavy = crowded short

    # ── Promoter insider transactions (insider_transactions_fetcher.py) ──────
    feat['promoter_net']      = num('promoter_net_90d', 0.0).clip(-50, 50) / 50.0
    # insider_buy_flag was genuinely 0 rows for 90+ days (2026-08-07: insider_transactions_
    # fetcher.py's own NSE per-symbol endpoint doesn't honor its from/to params -- fixed by
    # repointing that fetcher's feature computation at insider_trades instead; see its docstring).
    # NOT re-enabled here even though the data is now real: predict_proba_ensemble() passes X
    # straight to each base model, and adding a column changes the feature matrix's shape/order
    # against the CURRENTLY-ACTIVE trained model -- needs a coordinated retrain, not a live toggle.
    # feat['insider_buy']       = num('insider_buy_flag', 0.0).clip(0, 1)
    feat['insider_sell']      = num('insider_sell_flag', 0.0).clip(0, 1)

    # ── Credit rating events (credit_rating_fetcher.py) ──────────────────────
    feat['rating_up']         = num('rating_upgrade_180d', 0.0).clip(0, 1)
    feat['rating_down']       = num('rating_downgrade_180d', 0.0).clip(0, 1)
    feat['rating_recency']    = (365.0 - num('days_since_upgrade', 365.0).clip(0, 365)) / 365.0

    # ── MF sector flow (mf_sector_flow_fetcher.py) ──────────────────────────
    feat['mf_sector_flow']    = num('mf_sector_flow_pct', 0.0).clip(-2, 2) / 2.0
    feat['mf_inflow']         = (feat['mf_sector_flow'] > 0.1).astype(float)

    # ── Working capital cycle (working_capital_fetcher.py) ───────────────────
    feat['ccc_ttm_norm']      = num('ccc_ttm', 40.0).clip(0, 180) / 180.0
    feat['ccc_trend_norm']    = num('ccc_trend', 0.0).clip(-30, 30) / 30.0
    feat['wc_bad']            = num('wc_deteriorating', 0.0).clip(0, 1)
    feat['wc_good']           = num('wc_improving', 0.0).clip(0, 1)


    # ── Screener features (screener_features_fetcher.py) ─────────────────────
    # Aggregated signal from 1521 screeners: how many bullish/bearish, quality-weighted momentum,
    # category diversity, persistence (streak), and alpha of screeners that flag this stock.
    feat['screener_bull']     = num('screener_bull_count', 0).clip(0, 50) / 50.0
    feat['screener_bear']     = num('screener_bear_count', 0).clip(0, 20) / 20.0
    feat['screener_breadth']  = num('screener_cat_breadth', 0).clip(0, 19) / 19.0   # distinct categories
    feat['screener_tier1']    = num('screener_tier1_count', 0).clip(0, 20) / 20.0   # A/B tier only
    feat['screener_momentum'] = num('screener_momentum_score', 0).clip(0, 30) / 30.0  # bayesian-weighted
    feat['screener_streak']   = num('screener_streak_days', 0).clip(0, 60) / 60.0   # persistence days
    feat['screener_name_sig'] = num('screener_name_signal', 1.0).clip(0, 2) / 2.0   # 0=bear,1=neutral,2=bull
    feat['screener_alpha']    = num('screener_alpha_score', 0.0).clip(-10, 20) / 20.0
    feat['screener_net_bias'] = (feat['screener_bull'] - feat['screener_bear']).clip(-1, 1)  # directional
    # Cross-signal: screener bull + good breadth + persistence = high conviction
    feat['screener_conviction'] = (
        feat['screener_momentum'] * feat['screener_breadth'] * (1 + feat['screener_streak'])
    ).clip(0, 2)

    # ── Currency + futures basis (market_regime_fetcher.py) ──────────────────
    feat['usdinr_chg']        = num('usdinr_chg_pct', 0.0).clip(-2, 2) / 2.0
    feat['nifty_basis']       = num('nifty_basis_pct', 1.0).clip(-3, 5) / 5.0
    feat['nifty_contango']    = num('nifty_contango', 1.0).clip(0, 1)

    # NOTE: market-level India VIX + breadth were tested as ensemble features (raw and as
    # cross-sectional interactions) and BOTH hurt held-out AUC vs omitting them entirely
    # (baseline cv 0.651/held-out 0.543; interactions 0.640/0.531; raw 0.606/0.493). They add
    # no cross-sectional signal to this per-stock classifier, so they are deliberately NOT fed
    # here. The INDIAVIX series still feeds regime_detector (a separate model) and market_breadth
    # remains available for a future regime-conditional model.

    # ── Event-proximity calendar features (pure functions of signal_date, leak-free) ──
    if len(df) == 0:
        # Empty input (e.g. zero pending signals): the calendar helpers below divide an
        # empty datetime-typed Series, which raises. Emit empty float columns instead.
        feat['days_to_fno_expiry'] = pd.Series(dtype='float64')
        feat['results_season']     = pd.Series(dtype='float64')
    else:
        sd = pd.to_datetime(df['signal_date'], errors='coerce') if 'signal_date' in df.columns else \
            pd.Series(pd.NaT, index=df.index)
        feat['days_to_fno_expiry'] = _days_to_fno_expiry(sd).fillna(15) / 30.0
        feat['results_season']     = _results_season_flag(sd).fillna(0)

    # ── Timing & momentum signals (from existing populated columns) ──────────────
    rsi_v       = num('rsi', 50)
    vol_r       = num('volume_ratio', 1.0)
    adx_v       = num('adx', 20)
    pcr         = num('pcr_oi', 1.0)
    iv_r        = num('iv_rank', 50)
    sent        = num('news_sentiment_score', 0)
    fii_3       = num('fii_3d_net', 0)
    fii_10      = num('fii_10d_net', 0)
    dii_3       = num('dii_3d_net', 0)
    sec_5       = num('sector_ret_5d', 0)
    sec_21      = num('sector_ret_21d', 0)
    above_200   = num('above_sma200', 0)

    # RSI zone signals
    feat['rsi_oversold']      = (rsi_v < 35).astype(float)
    feat['rsi_momentum_zone'] = ((rsi_v >= 50) & (rsi_v <= 70)).astype(float)
    feat['rsi_overbought']    = (rsi_v > 75).astype(float)

    # Volume confirmation
    feat['vol_spike']         = (vol_r > 2.0).astype(float)
    feat['vol_above_avg']     = (vol_r > 1.3).astype(float)

    # Trend strength
    feat['adx_strong']        = (adx_v > 25).astype(float)
    feat['above_200_vol']     = (above_200 * (vol_r > 1.2)).astype(float)

    # Options/PCR signals
    feat['pcr_bullish']       = (pcr < 0.75).astype(float)
    feat['pcr_bearish']       = (pcr > 1.2).astype(float)
    feat['iv_low_entry']      = (iv_r < 30).astype(float)

    # News sentiment
    feat['sentiment_pos']     = (sent > 0.3).astype(float)
    feat['sentiment_neg']     = (sent < -0.3).astype(float)
    feat['sentiment_score']   = sent.clip(-1, 1)

    # FII/DII flow (raw units from fii_dii_fetcher, not normalised)
    feat['fii_buying_flow']   = ((fii_3 > 0) & (fii_10 > 0)).astype(float)
    feat['fii_selling_flow']  = ((fii_3 < 0) & (fii_10 < 0)).astype(float)
    feat['dii_buying_flow']   = (dii_3 > 0).astype(float)
    feat['fii_dii_agree']     = (((fii_3 > 0) & (dii_3 > 0)) | ((fii_3 < 0) & (dii_3 < 0))).astype(float)

    # Sector momentum
    feat['sector_strong']     = ((sec_5 > 1.5) & (sec_21 > 3)).astype(float)
    feat['sector_weak']       = ((sec_5 < -1.5) & (sec_21 < -3)).astype(float)

    # Compound conviction signals
    feat['bull_trifecta']     = (feat['rsi_momentum_zone'] * feat['vol_above_avg'] * feat['fii_buying_flow'])
    feat['trend_vol_confirm'] = (feat['adx_strong'] * feat['above_200_vol'])

    # ── PEAD + Event signals ─────────────────────────────────────────────────────
    feat['pead_score']        = num('pead_score', 0).clip(-1, 1)
    feat['event_score']       = num('event_signal_score', 0).clip(-3, 3) / 3.0
    feat['event_positive']    = (num('event_signal_score', 0) > 1.0).astype(float)
    feat['event_negative']    = (num('event_signal_score', 0) < -1.0).astype(float)
    feat['pead_x_event']      = (feat['pead_score'] * feat['event_score']).clip(-1, 1)

    # Days to next earnings: signals near earnings have binary outcome risk
    dte = num('days_to_next_earnings', 999).clip(0, 90)
    feat['days_to_earnings']  = dte / 90.0
    feat['pre_earnings_3d']   = (dte <= 3).astype(float)
    feat['pre_earnings_10d']  = (dte <= 10).astype(float)
    feat['earnings_x_score']  = feat['pre_earnings_10d'] * feat['signal_score']

    # Credit rating trend: (upgrades - downgrades) / (total + 1) in past 12m
    cr_up  = num('cr_upgrades',   0.0).clip(0, 10)
    cr_dn  = num('cr_downgrades', 0.0).clip(0, 10)
    feat['credit_trend']    = ((cr_up - cr_dn) / (cr_up + cr_dn + 1.0)).clip(-1, 1)
    feat['credit_upgraded'] = (cr_up > cr_dn).astype(float)
    feat['credit_x_score']  = feat['credit_trend'].clip(0, 1) * feat['signal_score']

    # Signal type one-hot
    sig_col = df['signals_json'] if 'signals_json' in df.columns else pd.Series(['[]'] * len(df), index=df.index)
    type_sets = sig_col.apply(_parse_signal_types)
    for t in SIGNAL_TYPES:
        feat[f'sig_{t}'] = type_sets.apply(lambda s: 1 if t in s else 0).astype(np.int8)

    # Signal count (complexity)
    feat['signal_count'] = type_sets.apply(len)

    # ── Extra endpoints features (parsed from indiatimes/marketsmojo/trading80) ──
    # ext_mojo_{quality_rank,valuation_rank,financial_pts} are live-verified (2026-07-30, 15/15
    # sample stocks + identical factor_edge rank_IC/hit_AUC) to be the SAME Trading80 dot_summary
    # values reissued under MarketsMojo's API -- not an independent source. Clip bounds below are
    # intentionally identical between the ext_t80_*/ext_mojo_* pairs for this reason; the previous
    # asymmetric bounds (e.g. mojo clip(0,5) vs t80 clip(0,20) for the *same* q_rank field) silently
    # destroyed most of the real variance on the mojo side. Ranges widened from a live sample that
    # showed q_rank 2-66 (plus a -99997 "no score" sentinel, now filtered in extra_features_parser.py)
    # and v_rank/f_pts running negative -- both previously clipped to a positive-only floor of 0.
    feat['ext_fii_holding_pct']    = num('ext_fii_holding_pct', 15.0).clip(0, 100) / 100.0
    feat['ext_dii_holding_pct']    = num('ext_dii_holding_pct', 15.0).clip(0, 100) / 100.0
    feat['ext_fii_qoq_chg']        = num('ext_fii_qoq_chg', 0.0).clip(-10, 10) / 10.0
    feat['ext_dii_qoq_chg']        = num('ext_dii_qoq_chg', 0.0).clip(-10, 10) / 10.0
    feat['ext_t80_tech_score']     = num('ext_t80_tech_score', 0.0).clip(-3, 3) / 3.0
    feat['ext_t80_quality_rank']   = num('ext_t80_quality_rank', 5.0).clip(0, 100) / 100.0
    feat['ext_t80_valuation_rank'] = num('ext_t80_valuation_rank', 2.0).clip(-5, 5) / 5.0
    feat['ext_t80_financial_pts']  = num('ext_t80_financial_pts', 5.0).clip(-50, 50) / 50.0
    feat['ext_mojo_quality_rank']  = num('ext_mojo_quality_rank', 5.0).clip(0, 100) / 100.0
    feat['ext_mojo_valuation_rank']= num('ext_mojo_valuation_rank', 2.0).clip(-5, 5) / 5.0
    feat['ext_mojo_financial_pts'] = num('ext_mojo_financial_pts', 5.0).clip(-50, 50) / 50.0

    # InvestSights/Tapetide (promoted 2026-07-30) -- two more independently-computed composite
    # scores. Both are documented 0-100 scales; unlike ext_t80_*/ext_mojo_*, these were NOT
    # found byte-identical to each other or to anything else in a live spot-check, but that
    # was not a rigorous factor_edge pass -- treat as unvalidated signal until enough
    # technical_signals history accumulates to run factor_edge.py against them too.
    feat['ext_is_overall_score']   = num('ext_is_overall_score', 50.0).clip(0, 100) / 100.0
    feat['ext_is_percentile_rank'] = num('ext_is_percentile_rank', 50.0).clip(0, 100) / 100.0
    feat['ext_tt_score']           = num('ext_tt_score', 50.0).clip(0, 100) / 100.0

    X = pd.DataFrame(feat, index=df.index)
    return X.astype(np.float32)


# ── Regime Thresholding ──────────────────────────────────────────────────────

# Requires: app_settings key 'current_nifty_regime' to be written by the
# technical-signals scan pipeline (e.g. technicalSignalsService). Until that
# writer is wired, this function returns the BULL default (0.40).
def regime_threshold(conn: ConnWrapper) -> float:
    """Return the win_probability gate calibrated to the current Nifty regime."""
    row = conn.execute(
        "SELECT value FROM app_settings WHERE key = 'current_nifty_regime'"
    ).fetchone()
    if row is None:
        print("[Ensemble] WARNING: 'current_nifty_regime' not set in app_settings — defaulting to BULL threshold (0.40). Wire a writer in the technical-signals scan to activate regime-adaptive gating.")
    regime = row[0] if row else 'BULL'
    return _REGIME_THRESHOLDS.get(regime, 0.40)


# ── Data Loading ─────────────────────────────────────────────────────────────

def _table_columns(conn: ConnWrapper, table: str) -> list:
    """Engine-aware column list (replaces sqlite-only PRAGMA table_info)."""
    if use_postgres():
        rows = conn.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_name = ? AND table_schema = current_schema()",
            (table,),
        ).fetchall()
        return [r[0] for r in rows]
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return [r[1] for r in rows]


def own_news_fallback_join(anchor: str, date_col: str) -> str:
    """LEFT JOIN LATERAL exposing `own_news.news_30d`: the mean sentiment of the platform's own
    tagged news (news_symbol_link -- all 21 captured sources, pre-market-hour articles included)
    for the symbol over the 30 days BEFORE the row's date.

    news_sentiment_score's primary value is the same plain mean over a 2-day window
    (technicalSignalsService.loadRecentNewsSentiment), so this is that feature with a longer
    memory, used ONLY where the primary is NULL. It replaces GDELT (retired 2026-09-11): GDELT
    throttled this host and filled 0 NULL rows over the last 10 trading dates, while own news
    covered ~80% of them. Strictly `< date`: scoring runs on the evening of the row's date, so
    nothing later is available at serve time -- the train and score queries must see the same.
    Every training AND scoring query uses this one definition; see test_own_news_fallback.py.
    """
    return f"""
            LEFT JOIN LATERAL (
                SELECT AVG(nsl.sentiment_score) AS news_30d
                FROM news_symbol_link nsl
                WHERE nsl.symbol = {anchor}.symbol
                  AND nsl.published_at >= ({anchor}.{date_col} - interval '30 days')
                  AND nsl.published_at < {anchor}.{date_col}
            ) own_news ON TRUE"""


def full_feature_train_sql(anchor: str = 'so', date_col: str = 'signal_date') -> tuple:
    """Returns (select_columns_sql, joins_sql) for the full technical/fundamental/analyst/
    proprietary-scores/macro/sector feature set this platform has accumulated on
    technical_signals -- the same ~275-column block load_training_data()'s Postgres branch
    below selects inline. `anchor`/`date_col` let any table shaped like signal_outcomes/
    signal_excursions (a `symbol` column plus a date column with the same as-of semantics)
    join into this block; both tables have exactly that shape.

    Extracted 2026-08-30 for cs_ranker.py and exit_policy.py, which were found training on
    only 29/304 and 23/304 of build_features()'s raw inputs respectively (this query supplies
    275/304, same as load_training_data() itself) -- see measurement.md's cs_ranker/exit_policy
    feature-completeness finding. load_training_data() below is deliberately left untouched --
    it already works and backs the live active ensemble model; this is a NEW, separately-used
    copy for the two under-fed scripts, not a refactor of the original, to keep this fix's
    blast radius to the two things that were actually broken. Postgres only (SQLite is
    decommissioned platform-wide -- see CLAUDE.md).
    """
    A, D = anchor, date_col
    select_cols = f"""
                   ts.rsi, ts.adx, ts.nifty_regime, ts.cmp, ts.sma200, ts.volume_ratio,
                   ts.fii_3d_net,
                   ts.above_sma200,
                   COALESCE(ts.news_sentiment_score, own_news.news_30d) AS news_sentiment_score,
                   ts.pcr_oi, ts.pcr_vol,
                   ts.fii_10d_net, ts.dii_3d_net,
                   ts.delivery_pct,
                   ts.sector_ret_5d, ts.sector_ret_21d,
                   ts.sector_global_corr_21d,
                   ts.iv_rank, ts.iv_skew, ts.call_wall_dist_pct, ts.put_wall_dist_pct, ts.near_expiry_gamma,
                   ts.rs_rank_21d, ts.rs_rank_63d,
                   ts.insider_buy_pct_90d,
                   ts.opening_range_break,
                   ts.vwap_deviation_pct,
                   ts.first_hour_vol_share,
                   ts.avwap_deviation_pct,
                   ts.oi_net_change_pct,
                   ts.eps_beat_last_q,
                   ts.eps_beat_streak_4q,
                   ts.eps_miss_streak_4q,
                   ts.eps_surprise_last_yr,
                   ts.eps_estimate_dispersion,
                   fs.ret_12m_ex1m,
                   mb.pct_above_200dma, mb.adv_decline_ratio, mb.net_highs_lows,
                   hfs.max_pain,
                   ts.mf_holding_pct, ts.mf_fund_count, ts.mf_chg_vs_prev,
                   ts.rollover_pct, ts.cost_of_carry_ann,
                   ts.block_deal_net_qty, ts.block_deal_value_cr,
                   ts.eps_ttm, ts.eps_growth_yoy, ts.eps_growth_qoq, ts.eps_acceleration,
                   ts.pe_ttm, ts.dvm_durability, ts.dvm_valuation, ts.dvm_momentum,
                   ts.pe_pct_rank_252d, ts.pe_vs_median_1yr, ts.pb_pct_rank_252d, ts.div_yield_ttm,
                   ts.ma_bull_frac, ts.osc_bull_frac, ts.adx_tl, ts.atr_pct_tl, ts.mfi_tl,
                   ts.pivot_dist_pct_tl, ts.delivery_avg_1m_tl, ts.beta_1y_tl,
                   ts.ret_1m_tl, ts.ret_3m_tl, ts.ret_6m_tl, ts.ret_1y_tl,
                   ts.analyst_upside_pct, ts.analyst_count, ts.analyst_buy_pct,
                   ts.roe_annual, ts.roce_annual, ts.ebitda_margin, ts.np_margin,
                   ts.promoter_pct, ts.fii_pct, ts.mf_pct, ts.pledge_pct,
                   ts.promoter_chg_qoq, ts.fii_chg_qoq, ts.mf_chg_qoq, ts.pledge_chg_qoq,
                   ts.rev_growth_yoy_q, ts.np_growth_yoy_q,
                   ts.days_since_dividend, ts.last_dividend_amt,
                   ts.days_to_ex_div, ts.days_to_board_meeting, ts.upcoming_div_pct,
                   COALESCE(ts.mc_52w_high_dist_pct, mp.dist_52w_high) AS mc_52w_high_dist_pct, COALESCE(ts.mc_52w_low_dist_pct, mp.dist_52w_low) AS mc_52w_low_dist_pct, COALESCE(ts.mc_days_from_52wh, mp.days_from_52wh) AS mc_days_from_52wh,
                   COALESCE(ts.mc_cagr_3y, mp.cagr_3y) AS mc_cagr_3y, COALESCE(ts.mc_cagr_5y, mp.cagr_5y) AS mc_cagr_5y, COALESCE(ts.mc_cagr_10y, mp.cagr_10y) AS mc_cagr_10y, COALESCE(ts.mc_ind_pe, mp.ind_pe) AS mc_ind_pe, COALESCE(ts.mc_pe_vs_ind, mp.pe_vs_ind) AS mc_pe_vs_ind,
                   COALESCE(ts.mc_consensus_pe, mp.consensus_pe) AS mc_consensus_pe, COALESCE(ts.mc_consensus_pb, mp.consensus_pb) AS mc_consensus_pb,
                   COALESCE(ts.mc_ma30_dist_pct, mp.ma30_dist_pct) AS mc_ma30_dist_pct, COALESCE(ts.mc_ma50_dist_pct, mp.ma50_dist_pct) AS mc_ma50_dist_pct, COALESCE(ts.mc_ma150_dist_pct, mp.ma150_dist_pct) AS mc_ma150_dist_pct, COALESCE(ts.mc_ma200_dist_pct, mp.ma200_dist_pct) AS mc_ma200_dist_pct,
                   COALESCE(ts.mc_del_pct_3d, mp.del_pct_3d) AS mc_del_pct_3d, COALESCE(ts.mc_del_pct_5d, mp.del_pct_5d) AS mc_del_pct_5d, COALESCE(ts.mc_del_pct_20d, mp.del_pct_20d) AS mc_del_pct_20d, ts.mc_del_acceleration,
                   COALESCE(ts.mc_vol_ratio, mp.vol_ratio) AS mc_vol_ratio, COALESCE(ts.mc_circuit_dist_pct, mp.circuit_dist_pct) AS mc_circuit_dist_pct, ts.mc_fno_eligible,
                   COALESCE(ts.mc_3d_return, mp.ret_3d) AS mc_3d_return, COALESCE(ts.mc_ytd_return, mp.ret_ytd) AS mc_ytd_return,
                   COALESCE(ts.mc_price_cash, mp.price_cash) AS mc_price_cash, COALESCE(ts.mc_consensus_eps, mp.consensus_eps) AS mc_consensus_eps, COALESCE(ts.mc_eps_vs_cons, mp.eps_vs_cons) AS mc_eps_vs_cons, COALESCE(ts.mc_pe_fwd_discount, mp.pe_fwd_discount) AS mc_pe_fwd_discount,
                   ts.mc_cp_bull_count, ts.mc_cp_bear_count, ts.mc_cp_net_score, ts.mc_cp_avg_target_pct,
                   ts.tl_vs_nifty_1m, ts.tl_vs_nifty_3m, ts.tl_vs_nifty_6m,
                   ts.tl_vs_ind_1m, ts.tl_vs_ind_3m,
                   ts.tl_seasonal_month_5y, ts.tl_dist_3m_high_pct, ts.tl_dist_3m_low_pct,
                   ts.nt_max_pain_dist_pct, ts.nt_oi_direction, ts.nt_pcr, ts.nt_option_volume_log,
                   ts.hv_10d, ts.hv_20d, ts.hv_30d, ts.hv_60d, ts.iv_hv_ratio,
                   ts.pead_score, ts.event_signal_score,
                   ts.eps_revision_3m_pct, ts.target_revision_3m_pct, ts.analyst_count_chg,
                   ts.rs_vs_sector_21d, ts.rs_vs_sector_63d,
                   ts.asm_flag, ts.gsm_stage,
                   ts.crude_corr_90d, ts.gold_corr_90d, ts.dxy_corr_90d, ts.sp500_corr_90d,
                   ts.mc_broker_buy_7d, ts.mc_broker_sell_7d, ts.mc_broker_upside,
                   ts.days_to_next_results, ts.earnings_category_yoy, ts.earnings_category_qoq,
                   ts.earnings_np_growth_yoy, ts.earnings_np_growth_qoq,
                   ts.positive_turnaround, ts.negative_turnaround,
                   ts.earnings_shocker_flag, ts.earnings_shocker_gain,
                   ts.is_nifty50, ts.is_nifty100, ts.nifty_tier,
                   ts.pledge_chg_90d,
                   ts.iep_gap_pct, ts.preopen_imbalance,
                   ts.expected_move_pct, ts.stock_gex_proxy, ts.iv_term_slope,
                   ts.eps_surprise_q1, ts.eps_surprise_q2, ts.eps_beat_streak,
                   ts.eps_miss_after_streak, ts.rev_surprise_q1,
                   ts.fcf_yield_approx AS fcf_yield, ts.fcf_basis, ts.interest_coverage, ts.fcf_positive, ts.debt_coverage_risk,
                   ts.roce, ts.roce_trend, ts.quick_ratio, ts.ev_ebitda, ts.asset_turnover, ts.cfo_growth,
                   ts.interest_coverage_post_tax, ts.lt_de_ratio,
                   ts.nim, ts.cost_to_income, ts.int_income_earning_assets, ts.non_int_income_earning_assets,
                   ts.op_profit_earning_assets, ts.op_expense_earning_assets, ts.int_exp_earning_assets,
                   ts.capital_adequacy, ts.tier1_capital, ts.tier2_capital,
                   ts.gross_npa_pct, ts.net_npa_pct, ts.net_npa_to_advances, ts.num_branches,
                   ts.int_income_per_employee, ts.np_per_employee, ts.business_per_employee,
                   ts.int_income_per_branch, ts.np_per_branch,
                   ts.cfi_growth, ts.cff_growth,
                   ts.cfo_cagr_3y, ts.cfi_cagr_3y, ts.cff_cagr_3y, ts.cfo_cagr_5y, ts.cfi_cagr_5y, ts.cff_cagr_5y,
                   ts.mf_net_share_chg_pct, ts.mf_fund_count,
                   ts.mf_funds_adding, ts.mf_funds_trimming, ts.mf_add_trim_ratio,
                   ts.mf_avg_pct_assets, ts.mf_big_fund_flow, ts.mf_flow_vs_sector, ts.mf_flow_rank,
                   ts.delivery_trend_30d, ts.block_deal_flag, ts.block_deal_direction,
                   ts.short_interest_proxy,
                   ts.promoter_buy_90d_cr, ts.promoter_sell_90d_cr, ts.promoter_net_90d,
                   ts.ext_fii_holding_pct, ts.ext_dii_holding_pct, ts.ext_fii_qoq_chg, ts.ext_dii_qoq_chg,
                   ts.ext_t80_tech_score, ts.ext_t80_quality_rank, ts.ext_t80_valuation_rank, ts.ext_t80_financial_pts,
                   ts.ext_mojo_quality_rank, ts.ext_mojo_valuation_rank, ts.ext_mojo_financial_pts,
                   ts.ext_is_overall_score, ts.ext_is_percentile_rank, ts.ext_tt_score,
                   ts.insider_buy_flag, ts.insider_sell_flag,
                   ts.rating_upgrade_180d, ts.rating_downgrade_180d, ts.days_since_upgrade,
                   ts.mf_sector_flow_pct,
                   ts.receivables_days_ttm, ts.ccc_ttm, ts.ccc_trend,
                   ts.wc_deteriorating, ts.wc_improving,
                   ts.screener_bull_count, ts.screener_bear_count, ts.screener_cat_breadth,
                   ts.screener_tier1_count, ts.screener_momentum_score, ts.screener_streak_days,
                   ts.screener_name_signal, ts.screener_alpha_score,
                   macro_snap.gift_nifty_pct, macro_snap.nifty_gex,
                   macro_snap.india_10y, macro_snap.india_us_spread,
                   macro_snap.high_impact_3d, macro_snap.asia_sentiment, macro_snap.global_risk,
                   macro_snap.market_np_yoy, macro_snap.earnings_breadth_mkt,
                   macro_snap.fii_net_today,
                   macro_snap.usdinr_chg_pct, macro_snap.nifty_basis_pct, macro_snap.nifty_contango,
                   macro_snap.india_vix, macro_snap.india_mmi,
                   macro_snap.adrs_bullish_pct, macro_snap.usdinr_ret_1d,
                   macro_snap.nikkei_ret_1d, macro_snap.hangseng_ret_1d,
                   NULL::double precision AS sector_np_growth_yoy, NULL::double precision AS sector_np_growth_qoq,
                   NULL::double precision AS sector_rev_growth_yoy,
                   fh.fifty_two_week_high, fh.piotroski_f_score, fh.debt_to_equity,
                   fh.operating_margins, fh.return_on_equity, fh.revenue_growth,
                   fh.earnings_growth, fh.earnings_yield, fh.price_to_book, fh.market_cap,
                   aeh.n_analysts, aeh.buy_count, aeh.target_mean,
                   psh_az.score_value AS altman_z,
                   psh_oo.score_value AS ohlson_o,
                   psh_gn.score_value AS graham_number,
                   psh_ds.score_value AS dupont_score,
                   (SELECT COUNT(*) FROM credit_rating_events cre
                     WHERE cre.symbol = {A}.symbol
                       AND UPPER(cre.action) LIKE '%UPGRADE%'
                       AND cre.announcement_date::date >= ({A}.{D}::date - interval '365 days')
                       AND cre.announcement_date::date <= {A}.{D}::date) AS cr_upgrades,
                   (SELECT COUNT(*) FROM credit_rating_events cre
                     WHERE cre.symbol = {A}.symbol
                       AND UPPER(cre.action) LIKE '%DOWNGRADE%'
                       AND cre.announcement_date::date >= ({A}.{D}::date - interval '365 days')
                       AND cre.announcement_date::date <= {A}.{D}::date) AS cr_downgrades,
                   sfs.sector_pcr, sfs.total_call_oi AS sector_call_oi, sfs.total_put_oi AS sector_put_oi
    """
    joins = f"""
            LEFT JOIN LATERAL (
                SELECT * FROM technical_signals ts2
                WHERE ts2.symbol = {A}.symbol
                  AND ts2.date <= {A}.{D}::date
                  AND ts2.date >= ({A}.{D}::date - interval '7 days')
                ORDER BY ts2.date DESC
                LIMIT 1
            ) ts ON TRUE
            LEFT JOIN LATERAL (
                SELECT * FROM mc_pricefeed_daily mp2
                WHERE mp2.symbol = {A}.symbol
                  AND mp2.date <= {A}.{D}
                  AND mp2.date >= ({A}.{D} - interval '7 days')
                ORDER BY mp2.date DESC
                LIMIT 1
            ) mp ON TRUE
            {as_of_join_sql('fundamentals_history', 'fh', A, 'symbol', D)}
            {as_of_join_sql('analyst_estimates_history', 'aeh', A, 'symbol', D)}
            {own_news_fallback_join(A, D)}
            LEFT JOIN proprietary_scores_history psh_az
                   ON psh_az.symbol = {A}.symbol
                  AND psh_az.source = 'moneycontrol'
                  AND psh_az.score_type = 'altman_z_score'
                  AND psh_az.date = (
                      SELECT MAX(p2.date) FROM proprietary_scores_history p2
                      WHERE p2.symbol = {A}.symbol AND p2.source = 'moneycontrol'
                        AND p2.score_type = 'altman_z_score'
                        AND p2.date <= {A}.{D}
                  )
            LEFT JOIN proprietary_scores_history psh_oo
                   ON psh_oo.symbol = {A}.symbol
                  AND psh_oo.source = 'moneycontrol'
                  AND psh_oo.score_type = 'ohlson_o_score'
                  AND psh_oo.date = (
                      SELECT MAX(p2.date) FROM proprietary_scores_history p2
                      WHERE p2.symbol = {A}.symbol AND p2.source = 'moneycontrol'
                        AND p2.score_type = 'ohlson_o_score'
                        AND p2.date <= {A}.{D}
                  )
            LEFT JOIN proprietary_scores_history psh_gn
                   ON psh_gn.symbol = {A}.symbol
                  AND psh_gn.source = 'moneycontrol'
                  AND psh_gn.score_type = 'graham_number'
                  AND psh_gn.date = (
                      SELECT MAX(p2.date) FROM proprietary_scores_history p2
                      WHERE p2.symbol = {A}.symbol AND p2.source = 'moneycontrol'
                        AND p2.score_type = 'graham_number'
                        AND p2.date <= {A}.{D}
                  )
            LEFT JOIN proprietary_scores_history psh_ds
                   ON psh_ds.symbol = {A}.symbol
                  AND psh_ds.source = 'moneycontrol'
                  AND psh_ds.score_type = 'dupont_score'
                  AND psh_ds.date = (
                      SELECT MAX(p2.date) FROM proprietary_scores_history p2
                      WHERE p2.symbol = {A}.symbol AND p2.source = 'moneycontrol'
                        AND p2.score_type = 'dupont_score'
                        AND p2.date <= {A}.{D}
                  )
            LEFT JOIN feature_store fs
                   ON fs.symbol = {A}.symbol AND fs.date = {A}.{D} AND fs.timeframe = 'D'
            LEFT JOIN market_breadth mb ON mb.date = {A}.{D}
            LEFT JOIN historical_fno_sentiment hfs
                   ON hfs.symbol = {A}.symbol AND hfs.date = {A}.{D}
            LEFT JOIN (
                SELECT
                    date AS snap_date,
                    MAX(CASE WHEN symbol='GIFT_NIFTY_CHG_PCT'   THEN close END) AS gift_nifty_pct,
                    MAX(CASE WHEN symbol='NIFTY_GEX'             THEN close END) AS nifty_gex,
                    MAX(CASE WHEN symbol='INDIA_10Y'             THEN close END) AS india_10y,
                    MAX(CASE WHEN symbol='INDIA_US_SPREAD'       THEN close END) AS india_us_spread,
                    MAX(CASE WHEN symbol='HIGH_IMPACT_EVENTS_3D' THEN close END) AS high_impact_3d,
                    MAX(CASE WHEN symbol='ASIA_SENTIMENT'        THEN close END) AS asia_sentiment,
                    MAX(CASE WHEN symbol='GLOBAL_RISK_SCORE'     THEN close END) AS global_risk,
                    MAX(CASE WHEN symbol='ADRS_BULLISH_PCT'      THEN close END) AS adrs_bullish_pct,
                    MAX(CASE WHEN symbol='USDINR'                THEN ret_1d  END) AS usdinr_ret_1d,
                    MAX(CASE WHEN symbol='NIKKEI'                THEN ret_1d  END) AS nikkei_ret_1d,
                    MAX(CASE WHEN symbol='HANGSENG'              THEN ret_1d  END) AS hangseng_ret_1d,
                    MAX(CASE WHEN symbol='MARKET_NP_GROWTH_YOY'  THEN close END) AS market_np_yoy,
                    MAX(CASE WHEN symbol='EARNINGS_BREADTH'       THEN close END) AS earnings_breadth_mkt,
                    MAX(CASE WHEN symbol='FII_NET_TODAY'           THEN close END) AS fii_net_today,
                    MAX(CASE WHEN symbol='INDIA_VIX'              THEN close END) AS india_vix,
                    MAX(CASE WHEN symbol='INDIA_MMI'              THEN close END) AS india_mmi,
                    MAX(CASE WHEN symbol='USDINR_CHG_PCT'          THEN close END) AS usdinr_chg_pct,
                    MAX(CASE WHEN symbol='NIFTY_BASIS_PCT'          THEN close END) AS nifty_basis_pct,
                    MAX(CASE WHEN symbol='NIFTY_CONTANGO'           THEN close END) AS nifty_contango
                FROM macro_asset_prices
                GROUP BY date
            ) macro_snap ON macro_snap.snap_date = {A}.{D}
            LEFT JOIN LATERAL (
                SELECT sfs2.sector_pcr, sfs2.total_call_oi, sfs2.total_put_oi
                FROM sector_fo_sentiment sfs2
                JOIN nse_stocks ns2 ON ns2.sector = sfs2.sector AND ns2.symbol = {A}.symbol
                WHERE sfs2.date <= {A}.{D}::date
                ORDER BY sfs2.date DESC
                LIMIT 1
            ) sfs ON true
    """
    return select_cols, joins


def full_feature_score_sql() -> tuple:
    """Returns (select_columns_sql, joins_sql) for the same feature set as
    full_feature_train_sql(), anchored directly on `ts` (technical_signals) for score-time
    use -- mirrors load_pending_signals()'s Postgres query below. Uses the LIVE
    stock_fundamentals snapshot (`sf`) rather than the as-of fundamentals_history join,
    same convention load_pending_signals() uses, since at score time "latest known" is
    correct (no point-in-time leakage risk -- the row being scored is today's).
    Extracted 2026-08-30 for cs_ranker.py's score_batch(), which was scoring off the same
    narrow ~29-column set its training query used -- see full_feature_train_sql()'s docstring.

    cr_upgrades/cr_downgrades are selected here DELIBERATELY, and their absence was a real
    (pre-existing, not introduced by the extraction) train/serve skew: the training query has
    always emitted both credit-rating counts, but no score-time query ever did, so
    build_features()'s num('cr_upgrades', 0.0) defaulted them to zero at inference. That made
    THREE features -- credit_trend, credit_upgraded, credit_x_score -- carry real values while
    training and constant 0.0 while scoring. drop_untrainable_features() cannot catch this:
    the columns are perfectly well-behaved in the training matrix, and only degenerate on the
    serving side. Verified against the committed file before fixing (git show HEAD -- the
    score path had no cr_upgrades either), so this closes an old defect rather than a
    regression. Keep the two subqueries in sync with full_feature_train_sql()'s copies; any
    column present in one and not the other is skew by construction.
    """
    select_cols = """
                   ts.rsi, ts.adx, ts.nifty_regime, ts.cmp, ts.sma200, ts.volume_ratio,
                   ts.fii_3d_net,
                   ts.above_sma200,
                   COALESCE(ts.news_sentiment_score, own_news.news_30d) AS news_sentiment_score,
                   ts.pcr_oi, ts.pcr_vol,
                   ts.fii_10d_net, ts.dii_3d_net,
                   ts.delivery_pct,
                   ts.sector_ret_5d, ts.sector_ret_21d,
                   ts.sector_global_corr_21d,
                   ts.iv_rank, ts.iv_skew, ts.call_wall_dist_pct, ts.put_wall_dist_pct, ts.near_expiry_gamma,
                   ts.rs_rank_21d, ts.rs_rank_63d,
                   ts.insider_buy_pct_90d,
                   ts.opening_range_break,
                   ts.vwap_deviation_pct,
                   ts.first_hour_vol_share,
                   ts.avwap_deviation_pct,
                   ts.oi_net_change_pct,
                   ts.eps_beat_last_q,
                   ts.eps_beat_streak_4q,
                   ts.eps_miss_streak_4q,
                   ts.eps_surprise_last_yr,
                   ts.eps_estimate_dispersion,
                   fs.ret_12m_ex1m,
                   mb.pct_above_200dma, mb.adv_decline_ratio, mb.net_highs_lows,
                   hfs.max_pain,
                   ts.mf_holding_pct, ts.mf_fund_count, ts.mf_chg_vs_prev,
                   ts.rollover_pct, ts.cost_of_carry_ann,
                   ts.block_deal_net_qty, ts.block_deal_value_cr,
                   ts.eps_ttm, ts.eps_growth_yoy, ts.eps_growth_qoq, ts.eps_acceleration,
                   ts.pe_ttm, ts.dvm_durability, ts.dvm_valuation, ts.dvm_momentum,
                   ts.pe_pct_rank_252d, ts.pe_vs_median_1yr, ts.pb_pct_rank_252d, ts.div_yield_ttm,
                   ts.ma_bull_frac, ts.osc_bull_frac, ts.adx_tl, ts.atr_pct_tl, ts.mfi_tl,
                   ts.pivot_dist_pct_tl, ts.delivery_avg_1m_tl, ts.beta_1y_tl,
                   ts.ret_1m_tl, ts.ret_3m_tl, ts.ret_6m_tl, ts.ret_1y_tl,
                   ts.analyst_upside_pct, ts.analyst_count, ts.analyst_buy_pct,
                   ts.roe_annual, ts.roce_annual, ts.ebitda_margin, ts.np_margin,
                   ts.promoter_pct, ts.fii_pct, ts.mf_pct, ts.pledge_pct,
                   ts.promoter_chg_qoq, ts.fii_chg_qoq, ts.mf_chg_qoq, ts.pledge_chg_qoq,
                   ts.rev_growth_yoy_q, ts.np_growth_yoy_q,
                   ts.days_since_dividend, ts.last_dividend_amt,
                   ts.days_to_ex_div, ts.days_to_board_meeting, ts.upcoming_div_pct,
                   COALESCE(ts.mc_52w_high_dist_pct, mp.dist_52w_high) AS mc_52w_high_dist_pct, COALESCE(ts.mc_52w_low_dist_pct, mp.dist_52w_low) AS mc_52w_low_dist_pct, COALESCE(ts.mc_days_from_52wh, mp.days_from_52wh) AS mc_days_from_52wh,
                   COALESCE(ts.mc_cagr_3y, mp.cagr_3y) AS mc_cagr_3y, COALESCE(ts.mc_cagr_5y, mp.cagr_5y) AS mc_cagr_5y, COALESCE(ts.mc_cagr_10y, mp.cagr_10y) AS mc_cagr_10y, COALESCE(ts.mc_ind_pe, mp.ind_pe) AS mc_ind_pe, COALESCE(ts.mc_pe_vs_ind, mp.pe_vs_ind) AS mc_pe_vs_ind,
                   COALESCE(ts.mc_consensus_pe, mp.consensus_pe) AS mc_consensus_pe, COALESCE(ts.mc_consensus_pb, mp.consensus_pb) AS mc_consensus_pb,
                   COALESCE(ts.mc_ma30_dist_pct, mp.ma30_dist_pct) AS mc_ma30_dist_pct, COALESCE(ts.mc_ma50_dist_pct, mp.ma50_dist_pct) AS mc_ma50_dist_pct, COALESCE(ts.mc_ma150_dist_pct, mp.ma150_dist_pct) AS mc_ma150_dist_pct, COALESCE(ts.mc_ma200_dist_pct, mp.ma200_dist_pct) AS mc_ma200_dist_pct,
                   COALESCE(ts.mc_del_pct_3d, mp.del_pct_3d) AS mc_del_pct_3d, COALESCE(ts.mc_del_pct_5d, mp.del_pct_5d) AS mc_del_pct_5d, COALESCE(ts.mc_del_pct_20d, mp.del_pct_20d) AS mc_del_pct_20d, ts.mc_del_acceleration,
                   COALESCE(ts.mc_vol_ratio, mp.vol_ratio) AS mc_vol_ratio, COALESCE(ts.mc_circuit_dist_pct, mp.circuit_dist_pct) AS mc_circuit_dist_pct, ts.mc_fno_eligible,
                   COALESCE(ts.mc_3d_return, mp.ret_3d) AS mc_3d_return, COALESCE(ts.mc_ytd_return, mp.ret_ytd) AS mc_ytd_return,
                   COALESCE(ts.mc_price_cash, mp.price_cash) AS mc_price_cash, COALESCE(ts.mc_consensus_eps, mp.consensus_eps) AS mc_consensus_eps, COALESCE(ts.mc_eps_vs_cons, mp.eps_vs_cons) AS mc_eps_vs_cons, COALESCE(ts.mc_pe_fwd_discount, mp.pe_fwd_discount) AS mc_pe_fwd_discount,
                   ts.mc_cp_bull_count, ts.mc_cp_bear_count, ts.mc_cp_net_score, ts.mc_cp_avg_target_pct,
                   ts.tl_vs_nifty_1m, ts.tl_vs_nifty_3m, ts.tl_vs_nifty_6m,
                   ts.tl_vs_ind_1m, ts.tl_vs_ind_3m,
                   ts.tl_seasonal_month_5y, ts.tl_dist_3m_high_pct, ts.tl_dist_3m_low_pct,
                   ts.nt_max_pain_dist_pct, ts.nt_oi_direction, ts.nt_pcr, ts.nt_option_volume_log,
                   ts.hv_10d, ts.hv_20d, ts.hv_30d, ts.hv_60d, ts.iv_hv_ratio,
                   ts.pead_score, ts.event_signal_score,
                   ts.eps_revision_3m_pct, ts.target_revision_3m_pct, ts.analyst_count_chg,
                   ts.rs_vs_sector_21d, ts.rs_vs_sector_63d,
                   ts.asm_flag, ts.gsm_stage,
                   ts.crude_corr_90d, ts.gold_corr_90d, ts.dxy_corr_90d, ts.sp500_corr_90d,
                   ts.mc_broker_buy_7d, ts.mc_broker_sell_7d, ts.mc_broker_upside,
                   ts.days_to_next_results, ts.earnings_category_yoy, ts.earnings_category_qoq,
                   ts.earnings_np_growth_yoy, ts.earnings_np_growth_qoq,
                   ts.positive_turnaround, ts.negative_turnaround,
                   ts.earnings_shocker_flag, ts.earnings_shocker_gain,
                   ts.is_nifty50, ts.is_nifty100, ts.nifty_tier,
                   ts.pledge_chg_90d,
                   ts.iep_gap_pct, ts.preopen_imbalance,
                   ts.expected_move_pct, ts.stock_gex_proxy, ts.iv_term_slope,
                   ts.eps_surprise_q1, ts.eps_surprise_q2, ts.eps_beat_streak,
                   ts.eps_miss_after_streak, ts.rev_surprise_q1,
                   ts.fcf_yield_approx AS fcf_yield, ts.fcf_basis, ts.interest_coverage, ts.fcf_positive, ts.debt_coverage_risk,
                   ts.roce, ts.roce_trend, ts.quick_ratio, ts.ev_ebitda, ts.asset_turnover, ts.cfo_growth,
                   ts.interest_coverage_post_tax, ts.lt_de_ratio,
                   ts.nim, ts.cost_to_income, ts.int_income_earning_assets, ts.non_int_income_earning_assets,
                   ts.op_profit_earning_assets, ts.op_expense_earning_assets, ts.int_exp_earning_assets,
                   ts.capital_adequacy, ts.tier1_capital, ts.tier2_capital,
                   ts.gross_npa_pct, ts.net_npa_pct, ts.net_npa_to_advances, ts.num_branches,
                   ts.int_income_per_employee, ts.np_per_employee, ts.business_per_employee,
                   ts.int_income_per_branch, ts.np_per_branch,
                   ts.cfi_growth, ts.cff_growth,
                   ts.cfo_cagr_3y, ts.cfi_cagr_3y, ts.cff_cagr_3y, ts.cfo_cagr_5y, ts.cfi_cagr_5y, ts.cff_cagr_5y,
                   ts.mf_net_share_chg_pct, ts.mf_fund_count,
                   ts.mf_funds_adding, ts.mf_funds_trimming, ts.mf_add_trim_ratio,
                   ts.mf_avg_pct_assets, ts.mf_big_fund_flow, ts.mf_flow_vs_sector, ts.mf_flow_rank,
                   ts.delivery_trend_30d, ts.block_deal_flag, ts.block_deal_direction,
                   ts.short_interest_proxy,
                   ts.promoter_buy_90d_cr, ts.promoter_sell_90d_cr, ts.promoter_net_90d,
                   ts.ext_fii_holding_pct, ts.ext_dii_holding_pct, ts.ext_fii_qoq_chg, ts.ext_dii_qoq_chg,
                   ts.ext_t80_tech_score, ts.ext_t80_quality_rank, ts.ext_t80_valuation_rank, ts.ext_t80_financial_pts,
                   ts.ext_mojo_quality_rank, ts.ext_mojo_valuation_rank, ts.ext_mojo_financial_pts,
                   ts.ext_is_overall_score, ts.ext_is_percentile_rank, ts.ext_tt_score,
                   ts.insider_buy_flag, ts.insider_sell_flag,
                   ts.rating_upgrade_180d, ts.rating_downgrade_180d, ts.days_since_upgrade,
                   ts.mf_sector_flow_pct,
                   ts.receivables_days_ttm, ts.ccc_ttm, ts.ccc_trend,
                   ts.wc_deteriorating, ts.wc_improving,
                   ts.screener_bull_count, ts.screener_bear_count, ts.screener_cat_breadth,
                   ts.screener_tier1_count, ts.screener_momentum_score, ts.screener_streak_days,
                   ts.screener_name_signal, ts.screener_alpha_score,
                   macro_snap.gift_nifty_pct, macro_snap.nifty_gex,
                   macro_snap.india_10y, macro_snap.india_us_spread,
                   macro_snap.high_impact_3d, macro_snap.asia_sentiment, macro_snap.global_risk,
                   macro_snap.market_np_yoy, macro_snap.earnings_breadth_mkt,
                   macro_snap.fii_net_today,
                   macro_snap.usdinr_chg_pct, macro_snap.nifty_basis_pct, macro_snap.nifty_contango,
                   macro_snap.india_vix, macro_snap.india_mmi,
                   macro_snap.adrs_bullish_pct, macro_snap.usdinr_ret_1d,
                   macro_snap.nikkei_ret_1d, macro_snap.hangseng_ret_1d,
                   mse.np_growth_yoy AS sector_np_growth_yoy, mse.np_growth_qoq AS sector_np_growth_qoq,
                   mse.rev_growth_yoy AS sector_rev_growth_yoy,
                   sf.fifty_two_week_high,
                   sf.piotroski_f_score, sf.debt_to_equity, sf.operating_margins,
                   sf.return_on_equity, sf.revenue_growth, sf.earnings_growth,
                   sf.earnings_yield, sf.price_to_book, sf.market_cap,
                   aeh.n_analysts, aeh.buy_count, aeh.target_mean,
                   psh_az.score_value AS altman_z,
                   psh_oo.score_value AS ohlson_o,
                   psh_gn.score_value AS graham_number,
                   psh_ds.score_value AS dupont_score,
                   (SELECT COUNT(*) FROM credit_rating_events cre
                     WHERE cre.symbol = ts.symbol
                       AND UPPER(cre.action) LIKE '%UPGRADE%'
                       AND cre.announcement_date::date >= (ts.date::date - interval '365 days')
                       AND cre.announcement_date::date <= ts.date::date) AS cr_upgrades,
                   (SELECT COUNT(*) FROM credit_rating_events cre
                     WHERE cre.symbol = ts.symbol
                       AND UPPER(cre.action) LIKE '%DOWNGRADE%'
                       AND cre.announcement_date::date >= (ts.date::date - interval '365 days')
                       AND cre.announcement_date::date <= ts.date::date) AS cr_downgrades,
                   sfs.sector_pcr, sfs.total_call_oi AS sector_call_oi, sfs.total_put_oi AS sector_put_oi
    """
    joins = """
            LEFT JOIN LATERAL (
                SELECT * FROM mc_pricefeed_daily mp2
                WHERE mp2.symbol = ts.symbol
                  AND mp2.date <= ts.date
                  AND mp2.date >= (ts.date - interval '7 days')
                ORDER BY mp2.date DESC
                LIMIT 1
            ) mp ON TRUE
            LEFT JOIN stock_fundamentals sf ON sf.symbol = ts.symbol
            LEFT JOIN feature_store fs
                   ON fs.symbol = ts.symbol AND fs.date = ts.date AND fs.timeframe = 'D'
            LEFT JOIN market_breadth mb ON mb.date = ts.date
            LEFT JOIN historical_fno_sentiment hfs
                   ON hfs.symbol = ts.symbol AND hfs.date = ts.date
            LEFT JOIN LATERAL (
                SELECT * FROM analyst_estimates_history aeh2
                WHERE aeh2.symbol = ts.symbol AND aeh2.as_of_date <= ts.date
                ORDER BY aeh2.as_of_date DESC
                LIMIT 1
            ) aeh ON TRUE
            LEFT JOIN proprietary_scores_history psh_az
                   ON psh_az.symbol = ts.symbol
                  AND psh_az.source = 'moneycontrol'
                  AND psh_az.score_type = 'altman_z_score'
                  AND psh_az.date = (
                      SELECT MAX(p2.date) FROM proprietary_scores_history p2
                      WHERE p2.symbol = ts.symbol AND p2.source = 'moneycontrol'
                        AND p2.score_type = 'altman_z_score'
                        AND p2.date <= ts.date
                  )
            LEFT JOIN proprietary_scores_history psh_oo
                   ON psh_oo.symbol = ts.symbol
                  AND psh_oo.source = 'moneycontrol'
                  AND psh_oo.score_type = 'ohlson_o_score'
                  AND psh_oo.date = (
                      SELECT MAX(p2.date) FROM proprietary_scores_history p2
                      WHERE p2.symbol = ts.symbol AND p2.source = 'moneycontrol'
                        AND p2.score_type = 'ohlson_o_score'
                        AND p2.date <= ts.date
                  )
            LEFT JOIN proprietary_scores_history psh_gn
                   ON psh_gn.symbol = ts.symbol
                  AND psh_gn.source = 'moneycontrol'
                  AND psh_gn.score_type = 'graham_number'
                  AND psh_gn.date = (
                      SELECT MAX(p2.date) FROM proprietary_scores_history p2
                      WHERE p2.symbol = ts.symbol AND p2.source = 'moneycontrol'
                        AND p2.score_type = 'graham_number'
                        AND p2.date <= ts.date
                  )
            LEFT JOIN proprietary_scores_history psh_ds
                   ON psh_ds.symbol = ts.symbol
                  AND psh_ds.source = 'moneycontrol'
                  AND psh_ds.score_type = 'dupont_score'
                  AND psh_ds.date = (
                      SELECT MAX(p2.date) FROM proprietary_scores_history p2
                      WHERE p2.symbol = ts.symbol AND p2.source = 'moneycontrol'
                        AND p2.score_type = 'dupont_score'
                        AND p2.date <= ts.date
                  )
            LEFT JOIN (
                SELECT
                    MAX(CASE WHEN symbol='GIFT_NIFTY_CHG_PCT'   THEN close END) AS gift_nifty_pct,
                    MAX(CASE WHEN symbol='NIFTY_GEX'             THEN close END) AS nifty_gex,
                    MAX(CASE WHEN symbol='INDIA_10Y'             THEN close END) AS india_10y,
                    MAX(CASE WHEN symbol='INDIA_US_SPREAD'       THEN close END) AS india_us_spread,
                    MAX(CASE WHEN symbol='HIGH_IMPACT_EVENTS_3D' THEN close END) AS high_impact_3d,
                    MAX(CASE WHEN symbol='ASIA_SENTIMENT'        THEN close END) AS asia_sentiment,
                    MAX(CASE WHEN symbol='GLOBAL_RISK_SCORE'     THEN close END) AS global_risk,
                    MAX(CASE WHEN symbol='ADRS_BULLISH_PCT'      THEN close END) AS adrs_bullish_pct,
                    MAX(CASE WHEN symbol='USDINR'                THEN ret_1d  END) AS usdinr_ret_1d,
                    MAX(CASE WHEN symbol='NIKKEI'                THEN ret_1d  END) AS nikkei_ret_1d,
                    MAX(CASE WHEN symbol='HANGSENG'              THEN ret_1d  END) AS hangseng_ret_1d,
                    MAX(CASE WHEN symbol='MARKET_NP_GROWTH_YOY'  THEN close END) AS market_np_yoy,
                    MAX(CASE WHEN symbol='EARNINGS_BREADTH'       THEN close END) AS earnings_breadth_mkt,
                    MAX(CASE WHEN symbol='FII_NET_TODAY'           THEN close END) AS fii_net_today,
                    MAX(CASE WHEN symbol='INDIA_VIX'              THEN close END) AS india_vix,
                    MAX(CASE WHEN symbol='INDIA_MMI'              THEN close END) AS india_mmi,
                    MAX(CASE WHEN symbol='USDINR_CHG_PCT'          THEN close END) AS usdinr_chg_pct,
                    MAX(CASE WHEN symbol='NIFTY_BASIS_PCT'          THEN close END) AS nifty_basis_pct,
                    MAX(CASE WHEN symbol='NIFTY_CONTANGO'           THEN close END) AS nifty_contango
                FROM macro_asset_prices
                WHERE date::text = (SELECT MAX(date)::text FROM macro_asset_prices)
            ) macro_snap ON 1=1
            LEFT JOIN mc_sector_earnings mse ON mse.sector_name = (
                SELECT ns.sector FROM nse_stocks ns WHERE ns.symbol = ts.symbol LIMIT 1
            )
            LEFT JOIN LATERAL (
                SELECT sfs2.sector_pcr, sfs2.total_call_oi, sfs2.total_put_oi
                FROM sector_fo_sentiment sfs2
                JOIN nse_stocks ns2 ON ns2.sector = sfs2.sector AND ns2.symbol = ts.symbol
                ORDER BY sfs2.date DESC
                LIMIT 1
            ) sfs ON true
    """ + own_news_fallback_join('ts', 'date')
    return select_cols, joins


def load_training_data(label: str = 'triple_barrier') -> pd.DataFrame:
    """Load labeled training rows. `label`:
      - 'triple_barrier' → se.tb_label (vol-scaled first-touch label from signal_excursions).
                           THE DEFAULT, and the only economically meaningful one: barriers are
                           +2·ATR / -1·ATR with a ±0.15·ATR cost band, so a "win" means the trade
                           actually cleared its stop and its costs (exit_labeler.py).
      - 'horizon'        → so.outcome ∈ {WIN,LOSS}. Retained for reproducing historical runs
                           ONLY. For signal_source='technical' this is label_definition=
                           'path_barrier', a max-favourable-excursion rule: it books a win for a
                           name that merely traded through a level intraday and gave it all back,
                           which is why it reads an 88% win rate at h=15 and an average
                           "return" of +18.8%. A model trained on it predicts volatility, not
                           profit. Do not train on this.
    """
    # signal_source='technical' (2026-08): this whole query's feature set is a technical_signals
    # LEFT JOIN (rsi/adx/nifty_regime/etc.) -- without this filter, a confluence-sourced outcome
    # row sharing (symbol, signal_date) with an unrelated technical_signals row would be trained
    # on as if it graded that signal, exactly the mispairing bug documented for ml_calibration.py.
    if label == 'triple_barrier':
        label_select = "se.tb_label AS outcome"
        label_join = (
            "LEFT JOIN signal_excursions se "
            "ON se.symbol = so.symbol AND se.signal_date = so.signal_date "
            "AND se.horizon_days = so.horizon_days"
        )
        # so.outcome <> 'PENDING': the resolver leaves a row PENDING until its horizon has
        # elapsed on canonical bars, so a tb_label on it is one we refuse to grade (AF-20261001-41).
        label_where = ("se.tb_label IS NOT NULL AND so.signal_source = 'technical' "
                       "AND so.outcome <> 'PENDING'")
    else:
        label_select = "so.outcome"
        label_join = ""
        label_where = ("so.outcome IN ('WIN','LOSS','STOP_LOSS')\n          AND so.return_pct IS NOT NULL"
                       "\n          AND so.signal_source = 'technical'")

    if use_postgres():
        # vol_rank rides the same signal_excursions join that supplies the label (se), so it
        # only exists in the triple_barrier branch; the horizon branch (legacy, se never
        # joined) leaves the feature NULL→0.5 via build_features' default.
        vol_rank_select = "se.vol_rank AS vol_rank," if label == 'triple_barrier' else ""
        q = f"""
            SELECT so.symbol, so.signal_date, so.horizon_days, {label_select},
                   {vol_rank_select}
                   so.signal_score, so.signals_json, so.return_pct,
                   ts.rsi, ts.adx, ts.nifty_regime, ts.cmp, ts.sma200, ts.volume_ratio,
                   ts.fii_3d_net,
                   ts.above_sma200,
                   COALESCE(ts.news_sentiment_score, own_news.news_30d) AS news_sentiment_score,
                   ts.pcr_oi, ts.pcr_vol,
                   ts.fii_10d_net, ts.dii_3d_net,
                   ts.delivery_pct,
                   ts.sector_ret_5d, ts.sector_ret_21d,
                   ts.sector_global_corr_21d,
                   ts.iv_rank, ts.iv_skew, ts.call_wall_dist_pct, ts.put_wall_dist_pct, ts.near_expiry_gamma,
                   ts.rs_rank_21d, ts.rs_rank_63d,
                   ts.insider_buy_pct_90d,
                   ts.opening_range_break,
                   ts.vwap_deviation_pct,
                   ts.first_hour_vol_share,
                   ts.avwap_deviation_pct,
                   ts.oi_net_change_pct,
                   ts.eps_beat_last_q,
                   ts.eps_beat_streak_4q,
                   ts.eps_miss_streak_4q,
                   ts.eps_surprise_last_yr,
                   ts.eps_estimate_dispersion,
                   fs.ret_12m_ex1m,
                   mb.pct_above_200dma, mb.adv_decline_ratio, mb.net_highs_lows,
                   hfs.max_pain,
                   ts.mf_holding_pct, ts.mf_fund_count, ts.mf_chg_vs_prev,
                   ts.rollover_pct, ts.cost_of_carry_ann,
                   ts.block_deal_net_qty, ts.block_deal_value_cr,
                   ts.eps_ttm, ts.eps_growth_yoy, ts.eps_growth_qoq, ts.eps_acceleration,
                   ts.pe_ttm, ts.dvm_durability, ts.dvm_valuation, ts.dvm_momentum,
                   ts.pe_pct_rank_252d, ts.pe_vs_median_1yr, ts.pb_pct_rank_252d, ts.div_yield_ttm,
                   ts.ma_bull_frac, ts.osc_bull_frac, ts.adx_tl, ts.atr_pct_tl, ts.mfi_tl,
                   ts.pivot_dist_pct_tl, ts.delivery_avg_1m_tl, ts.beta_1y_tl,
                   ts.ret_1m_tl, ts.ret_3m_tl, ts.ret_6m_tl, ts.ret_1y_tl,
                   ts.analyst_upside_pct, ts.analyst_count, ts.analyst_buy_pct,
                   ts.roe_annual, ts.roce_annual, ts.ebitda_margin, ts.np_margin,
                   ts.promoter_pct, ts.fii_pct, ts.mf_pct, ts.pledge_pct,
                   ts.promoter_chg_qoq, ts.fii_chg_qoq, ts.mf_chg_qoq, ts.pledge_chg_qoq,
                   ts.rev_growth_yoy_q, ts.np_growth_yoy_q,
                   ts.days_since_dividend, ts.last_dividend_amt,
                   ts.days_to_ex_div, ts.days_to_board_meeting, ts.upcoming_div_pct,
                   COALESCE(ts.mc_52w_high_dist_pct, mp.dist_52w_high) AS mc_52w_high_dist_pct, COALESCE(ts.mc_52w_low_dist_pct, mp.dist_52w_low) AS mc_52w_low_dist_pct, COALESCE(ts.mc_days_from_52wh, mp.days_from_52wh) AS mc_days_from_52wh,
                   COALESCE(ts.mc_cagr_3y, mp.cagr_3y) AS mc_cagr_3y, COALESCE(ts.mc_cagr_5y, mp.cagr_5y) AS mc_cagr_5y, COALESCE(ts.mc_cagr_10y, mp.cagr_10y) AS mc_cagr_10y, COALESCE(ts.mc_ind_pe, mp.ind_pe) AS mc_ind_pe, COALESCE(ts.mc_pe_vs_ind, mp.pe_vs_ind) AS mc_pe_vs_ind,
                   COALESCE(ts.mc_consensus_pe, mp.consensus_pe) AS mc_consensus_pe, COALESCE(ts.mc_consensus_pb, mp.consensus_pb) AS mc_consensus_pb,
                   COALESCE(ts.mc_ma30_dist_pct, mp.ma30_dist_pct) AS mc_ma30_dist_pct, COALESCE(ts.mc_ma50_dist_pct, mp.ma50_dist_pct) AS mc_ma50_dist_pct, COALESCE(ts.mc_ma150_dist_pct, mp.ma150_dist_pct) AS mc_ma150_dist_pct, COALESCE(ts.mc_ma200_dist_pct, mp.ma200_dist_pct) AS mc_ma200_dist_pct,
                   COALESCE(ts.mc_del_pct_3d, mp.del_pct_3d) AS mc_del_pct_3d, COALESCE(ts.mc_del_pct_5d, mp.del_pct_5d) AS mc_del_pct_5d, COALESCE(ts.mc_del_pct_20d, mp.del_pct_20d) AS mc_del_pct_20d, ts.mc_del_acceleration,
                   COALESCE(ts.mc_vol_ratio, mp.vol_ratio) AS mc_vol_ratio, COALESCE(ts.mc_circuit_dist_pct, mp.circuit_dist_pct) AS mc_circuit_dist_pct, ts.mc_fno_eligible,
                   COALESCE(ts.mc_3d_return, mp.ret_3d) AS mc_3d_return, COALESCE(ts.mc_ytd_return, mp.ret_ytd) AS mc_ytd_return,
                   COALESCE(ts.mc_price_cash, mp.price_cash) AS mc_price_cash, COALESCE(ts.mc_consensus_eps, mp.consensus_eps) AS mc_consensus_eps, COALESCE(ts.mc_eps_vs_cons, mp.eps_vs_cons) AS mc_eps_vs_cons, COALESCE(ts.mc_pe_fwd_discount, mp.pe_fwd_discount) AS mc_pe_fwd_discount,
                   ts.mc_cp_bull_count, ts.mc_cp_bear_count, ts.mc_cp_net_score, ts.mc_cp_avg_target_pct,
                   ts.tl_vs_nifty_1m, ts.tl_vs_nifty_3m, ts.tl_vs_nifty_6m,
                   ts.tl_vs_ind_1m, ts.tl_vs_ind_3m,
                   ts.tl_seasonal_month_5y, ts.tl_dist_3m_high_pct, ts.tl_dist_3m_low_pct,
                   ts.nt_max_pain_dist_pct, ts.nt_oi_direction, ts.nt_pcr, ts.nt_option_volume_log,
                   ts.hv_10d, ts.hv_20d, ts.hv_30d, ts.hv_60d, ts.iv_hv_ratio,
                   ts.pead_score, ts.event_signal_score,
                   ts.eps_revision_3m_pct, ts.target_revision_3m_pct, ts.analyst_count_chg,
                   ts.rs_vs_sector_21d, ts.rs_vs_sector_63d,
                   ts.asm_flag, ts.gsm_stage,
                   ts.crude_corr_90d, ts.gold_corr_90d, ts.dxy_corr_90d, ts.sp500_corr_90d,
                   ts.mc_broker_buy_7d, ts.mc_broker_sell_7d, ts.mc_broker_upside,
                   ts.days_to_next_results, ts.earnings_category_yoy, ts.earnings_category_qoq,
                   ts.earnings_np_growth_yoy, ts.earnings_np_growth_qoq,
                   COALESCE(ts.mc_eps_vs_cons, mp.eps_vs_cons) AS mc_eps_vs_cons, ts.positive_turnaround, ts.negative_turnaround,
                   ts.earnings_shocker_flag, ts.earnings_shocker_gain,
                   ts.is_nifty50, ts.is_nifty100, ts.nifty_tier,
                   ts.pledge_chg_90d,
                   ts.iep_gap_pct, ts.preopen_imbalance,
                   ts.expected_move_pct, ts.stock_gex_proxy, ts.iv_term_slope,
                   ts.eps_surprise_q1, ts.eps_surprise_q2, ts.eps_beat_streak,
                   ts.eps_miss_after_streak, ts.rev_surprise_q1,
                   ts.fcf_yield_approx AS fcf_yield, ts.fcf_basis, ts.interest_coverage, ts.fcf_positive, ts.debt_coverage_risk,
                   ts.roce, ts.roce_trend, ts.quick_ratio, ts.ev_ebitda, ts.asset_turnover, ts.cfo_growth,
                   ts.interest_coverage_post_tax, ts.lt_de_ratio,
                   ts.nim, ts.cost_to_income, ts.int_income_earning_assets, ts.non_int_income_earning_assets,
                   ts.op_profit_earning_assets, ts.op_expense_earning_assets, ts.int_exp_earning_assets,
                   ts.capital_adequacy, ts.tier1_capital, ts.tier2_capital,
                   ts.gross_npa_pct, ts.net_npa_pct, ts.net_npa_to_advances, ts.num_branches,
                   ts.int_income_per_employee, ts.np_per_employee, ts.business_per_employee,
                   ts.int_income_per_branch, ts.np_per_branch,
                   ts.cfi_growth, ts.cff_growth,
                   ts.cfo_cagr_3y, ts.cfi_cagr_3y, ts.cff_cagr_3y, ts.cfo_cagr_5y, ts.cfi_cagr_5y, ts.cff_cagr_5y,
                   ts.mf_net_share_chg_pct, ts.mf_fund_count,
                   ts.mf_funds_adding, ts.mf_funds_trimming, ts.mf_add_trim_ratio,
                   ts.mf_avg_pct_assets, ts.mf_big_fund_flow, ts.mf_flow_vs_sector, ts.mf_flow_rank,
                   ts.delivery_trend_30d, ts.block_deal_flag, ts.block_deal_direction,
                   ts.short_interest_proxy,
                   ts.promoter_buy_90d_cr, ts.promoter_sell_90d_cr, ts.promoter_net_90d,
                    ts.ext_fii_holding_pct, ts.ext_dii_holding_pct, ts.ext_fii_qoq_chg, ts.ext_dii_qoq_chg,
                    ts.ext_t80_tech_score, ts.ext_t80_quality_rank, ts.ext_t80_valuation_rank, ts.ext_t80_financial_pts,
                    ts.ext_mojo_quality_rank, ts.ext_mojo_valuation_rank, ts.ext_mojo_financial_pts,
                    ts.ext_is_overall_score, ts.ext_is_percentile_rank, ts.ext_tt_score,
                   ts.insider_buy_flag, ts.insider_sell_flag,
                   ts.rating_upgrade_180d, ts.rating_downgrade_180d, ts.days_since_upgrade,
                   ts.mf_sector_flow_pct,
                   ts.receivables_days_ttm, ts.ccc_ttm, ts.ccc_trend,
                   ts.wc_deteriorating, ts.wc_improving,
                   ts.screener_bull_count, ts.screener_bear_count, ts.screener_cat_breadth,
                   ts.screener_tier1_count, ts.screener_momentum_score, ts.screener_streak_days,
                   ts.screener_name_signal, ts.screener_alpha_score,
                   macro_snap.gift_nifty_pct, macro_snap.nifty_gex,
                   macro_snap.india_10y, macro_snap.india_us_spread,
                   macro_snap.high_impact_3d, macro_snap.asia_sentiment, macro_snap.global_risk,
                   macro_snap.market_np_yoy, macro_snap.earnings_breadth_mkt,
                   macro_snap.fii_net_today,
                   macro_snap.usdinr_chg_pct, macro_snap.nifty_basis_pct, macro_snap.nifty_contango,
                   macro_snap.india_vix, macro_snap.india_mmi,
                   macro_snap.adrs_bullish_pct, macro_snap.usdinr_ret_1d,
                   macro_snap.nikkei_ret_1d, macro_snap.hangseng_ret_1d,
                   NULL::double precision AS sector_np_growth_yoy, NULL::double precision AS sector_np_growth_qoq,
                   NULL::double precision AS sector_rev_growth_yoy,
                   fh.fifty_two_week_high, fh.piotroski_f_score, fh.debt_to_equity,
                   fh.operating_margins, fh.return_on_equity, fh.revenue_growth,
                   fh.earnings_growth, fh.earnings_yield, fh.price_to_book, fh.market_cap,
                   aeh.n_analysts, aeh.buy_count, aeh.target_mean,
                   psh_az.score_value AS altman_z,
                   psh_oo.score_value AS ohlson_o,
                   psh_gn.score_value AS graham_number,
                   psh_ds.score_value AS dupont_score,
                   (SELECT COUNT(*) FROM credit_rating_events cre
                     WHERE cre.symbol = so.symbol
                       AND UPPER(cre.action) LIKE '%UPGRADE%'
                       AND cre.announcement_date::date >= (so.signal_date::date - interval '365 days')
                       AND cre.announcement_date::date <= so.signal_date::date) AS cr_upgrades,
                   (SELECT COUNT(*) FROM credit_rating_events cre
                     WHERE cre.symbol = so.symbol
                       AND UPPER(cre.action) LIKE '%DOWNGRADE%'
                       AND cre.announcement_date::date >= (so.signal_date::date - interval '365 days')
                       AND cre.announcement_date::date <= so.signal_date::date) AS cr_downgrades,
                   sfs.sector_pcr, sfs.total_call_oi AS sector_call_oi, sfs.total_put_oi AS sector_put_oi
            FROM signal_outcomes so
            LEFT JOIN LATERAL (
                SELECT * FROM technical_signals ts2
                WHERE ts2.symbol = so.symbol
                  AND ts2.date <= so.signal_date::date
                  -- 7 days, not 3: the window only has to tolerate market closures (a long
                  -- weekend plus an adjacent holiday exceeds 3 days and used to return NO
                  -- feature row at all). Column sparsity is handled upstream by
                  -- densify_feature_matrix.py, which forward-fills the enrichment columns
                  -- across the grid -- widening this window is not a substitute for that.
                  -- (Widened to 30 days on 2026-08-12 (ae3e369) against this exact warning,
                  -- with no test/measurement; reverted same day -- it would let a training
                  -- label match a technical-indicator snapshot up to a month stale, and 30
                  -- days doesn't even reach quarterly fundamentals' true cadence anyway. If
                  -- fundamentals staleness is a real problem, fix densify_feature_matrix.py.)
                  AND ts2.date >= (so.signal_date::date - interval '7 days')
                ORDER BY ts2.date DESC
                LIMIT 1
            ) ts ON TRUE
            -- mc_pricefeed_daily carries the SAME MoneyControl fields as the ts.mc_*
            -- columns above, but for every symbol on every trading day (2,243/date),
            -- where the ts.mc_* copies land on roughly 1 date in 20 -- so over the
            -- training panel those features were ~95% NULL and the model read them as a
            -- single imputed constant. COALESCEd, not replaced: where the ts copy has a
            -- value it still wins, so nothing that worked before changes.
            -- Same <= date + 7-day-floor point-in-time convention as the ts LATERAL
            -- above, deliberately -- one PIT rule for this query, not two.
            LEFT JOIN LATERAL (
                SELECT * FROM mc_pricefeed_daily mp2
                WHERE mp2.symbol = so.symbol
                  AND mp2.date <= so.signal_date
                  AND mp2.date >= (so.signal_date - interval '7 days')
                ORDER BY mp2.date DESC
                LIMIT 1
            ) mp ON TRUE
            {as_of_join_sql('fundamentals_history', 'fh', 'so', 'symbol', 'signal_date')}
            {as_of_join_sql('analyst_estimates_history', 'aeh', 'so', 'symbol', 'signal_date')}
            {own_news_fallback_join('so', 'signal_date')}
            LEFT JOIN proprietary_scores_history psh_az
                   ON psh_az.symbol = so.symbol
                  AND psh_az.source = 'moneycontrol'
                  AND psh_az.score_type = 'altman_z_score'
                  AND psh_az.date = (
                      SELECT MAX(p2.date) FROM proprietary_scores_history p2
                      WHERE p2.symbol = so.symbol AND p2.source = 'moneycontrol'
                        AND p2.score_type = 'altman_z_score'
                        AND p2.date <= so.signal_date
                  )
            LEFT JOIN proprietary_scores_history psh_oo
                   ON psh_oo.symbol = so.symbol
                  AND psh_oo.source = 'moneycontrol'
                  AND psh_oo.score_type = 'ohlson_o_score'
                  AND psh_oo.date = (
                      SELECT MAX(p2.date) FROM proprietary_scores_history p2
                      WHERE p2.symbol = so.symbol AND p2.source = 'moneycontrol'
                        AND p2.score_type = 'ohlson_o_score'
                        AND p2.date <= so.signal_date
                  )
            LEFT JOIN proprietary_scores_history psh_gn
                   ON psh_gn.symbol = so.symbol
                  AND psh_gn.source = 'moneycontrol'
                  AND psh_gn.score_type = 'graham_number'
                  AND psh_gn.date = (
                      SELECT MAX(p2.date) FROM proprietary_scores_history p2
                      WHERE p2.symbol = so.symbol AND p2.source = 'moneycontrol'
                        AND p2.score_type = 'graham_number'
                        AND p2.date <= so.signal_date
                  )
            LEFT JOIN proprietary_scores_history psh_ds
                   ON psh_ds.symbol = so.symbol
                  AND psh_ds.source = 'moneycontrol'
                  AND psh_ds.score_type = 'dupont_score'
                  AND psh_ds.date = (
                      SELECT MAX(p2.date) FROM proprietary_scores_history p2
                      WHERE p2.symbol = so.symbol AND p2.source = 'moneycontrol'
                        AND p2.score_type = 'dupont_score'
                        AND p2.date <= so.signal_date
                  )
            LEFT JOIN feature_store fs
                   ON fs.symbol = so.symbol AND fs.date = so.signal_date AND fs.timeframe = 'D'
            LEFT JOIN market_breadth mb ON mb.date = so.signal_date
            LEFT JOIN historical_fno_sentiment hfs
                   ON hfs.symbol = so.symbol AND hfs.date = so.signal_date
            LEFT JOIN (
                SELECT
                    date AS snap_date,
                    MAX(CASE WHEN symbol='GIFT_NIFTY_CHG_PCT'   THEN close END) AS gift_nifty_pct,
                    MAX(CASE WHEN symbol='NIFTY_GEX'             THEN close END) AS nifty_gex,
                    MAX(CASE WHEN symbol='INDIA_10Y'             THEN close END) AS india_10y,
                    MAX(CASE WHEN symbol='INDIA_US_SPREAD'       THEN close END) AS india_us_spread,
                    MAX(CASE WHEN symbol='HIGH_IMPACT_EVENTS_3D' THEN close END) AS high_impact_3d,
                    MAX(CASE WHEN symbol='ASIA_SENTIMENT'        THEN close END) AS asia_sentiment,
                    MAX(CASE WHEN symbol='GLOBAL_RISK_SCORE'     THEN close END) AS global_risk,
                    MAX(CASE WHEN symbol='ADRS_BULLISH_PCT'      THEN close END) AS adrs_bullish_pct,
                    MAX(CASE WHEN symbol='USDINR'                THEN ret_1d  END) AS usdinr_ret_1d,
                    MAX(CASE WHEN symbol='NIKKEI'                THEN ret_1d  END) AS nikkei_ret_1d,
                    MAX(CASE WHEN symbol='HANGSENG'              THEN ret_1d  END) AS hangseng_ret_1d,
                    MAX(CASE WHEN symbol='MARKET_NP_GROWTH_YOY'  THEN close END) AS market_np_yoy,
                    MAX(CASE WHEN symbol='EARNINGS_BREADTH'       THEN close END) AS earnings_breadth_mkt,
                    MAX(CASE WHEN symbol='FII_NET_TODAY'           THEN close END) AS fii_net_today,
                    MAX(CASE WHEN symbol='INDIA_VIX'              THEN close END) AS india_vix,
                    MAX(CASE WHEN symbol='INDIA_MMI'              THEN close END) AS india_mmi,
                    MAX(CASE WHEN symbol='USDINR_CHG_PCT'          THEN close END) AS usdinr_chg_pct,
                    MAX(CASE WHEN symbol='NIFTY_BASIS_PCT'          THEN close END) AS nifty_basis_pct,
                    MAX(CASE WHEN symbol='NIFTY_CONTANGO'           THEN close END) AS nifty_contango
                FROM macro_asset_prices
                GROUP BY date
            ) macro_snap ON macro_snap.snap_date = so.signal_date
            LEFT JOIN LATERAL (
                SELECT sfs2.sector_pcr, sfs2.total_call_oi, sfs2.total_put_oi
                FROM sector_fo_sentiment sfs2
                JOIN nse_stocks ns2 ON ns2.sector = sfs2.sector AND ns2.symbol = so.symbol
                WHERE sfs2.date <= so.signal_date::date
                ORDER BY sfs2.date DESC
                LIMIT 1
            ) sfs ON true
            {label_join}
            WHERE {label_where}
        """
    else:
        # SQLite compatible version
        # sector_fo_sentiment is created by run()'s startup DDL / sector_fo_proxy.py, not
        # db.ts's schema -- may not exist yet on a fresh SQLite DB. Unlike a missing column,
        # a missing TABLE makes a JOIN referencing it raise "no such table" regardless of
        # which columns are selected, so guard both the SELECT columns and the JOIN itself.
        _con = connect()
        try:
            _has_sfs = bool(_con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='sector_fo_sentiment'"
            ).fetchone())
        except Exception:
            _has_sfs = False
        finally:
            _con.close()
        # SQLite is decommissioned platform-wide (CLAUDE.md, 2026-08-19: use_postgres() returns
        # True unconditionally, including inside pytest), so this entire `else:` branch is
        # unreachable in every runtime AND every test — which is precisely why it must not carry
        # its own private copy of a feature definition. It did: a COALESCE fallback into
        # gdelt_sentiment, a source RETIRED on 2026-09-11 (throttled this host with HTTP 429 and
        # filled 0 technical_signals rows over the last 10 trading dates). test_own_news_fallback.py
        # was supposed to make that impossible, but it slices load_training_data() at `else:` and
        # only asserts on the Postgres half, so the retired fallback sat safely outside its own
        # guard for two weeks while the test stayed green and its docstring claimed GDELT was gone.
        # If this branch is ever revived, the fallback must be own_news_fallback_join()'s
        # definition (mean of news_symbol_link.sentiment_score over the prior 30d) — that helper
        # uses LEFT JOIN LATERAL + interval '30 days', so it cannot run on SQLite unchanged.
        news_sent_sel = "ts.news_sentiment_score"

        if _has_sfs:
            sfs_train_sel = "sfs.sector_pcr, sfs.total_call_oi AS sector_call_oi, sfs.total_put_oi AS sector_put_oi"
            sfs_train_join = """
            LEFT JOIN sector_fo_sentiment sfs
                   ON sfs.sector = (SELECT ns.sector FROM nse_stocks ns WHERE ns.symbol = so.symbol LIMIT 1)
                  AND sfs.date = (
                      SELECT MAX(sfs2.date) FROM sector_fo_sentiment sfs2
                      JOIN nse_stocks ns2 ON ns2.sector = sfs2.sector AND ns2.symbol = so.symbol
                      WHERE sfs2.date <= so.signal_date
                  )
            """
        else:
            sfs_train_sel = "NULL AS sector_pcr, NULL AS sector_call_oi, NULL AS sector_put_oi"
            sfs_train_join = ""

        q = f"""
            SELECT so.symbol, so.signal_date, so.horizon_days, {label_select},
                   so.signal_score, so.signals_json, so.return_pct,
                   ts.rsi, ts.adx, ts.nifty_regime, ts.cmp, ts.sma200, ts.volume_ratio,
                   ts.fii_3d_net,
                   ts.above_sma200,
                   {news_sent_sel},
                   ts.pcr_oi, ts.pcr_vol,
                   ts.fii_10d_net, ts.dii_3d_net,
                   ts.delivery_pct,
                   ts.sector_ret_5d, ts.sector_ret_21d,
                   ts.sector_global_corr_21d,
                   ts.iv_rank, ts.iv_skew, ts.call_wall_dist_pct, ts.put_wall_dist_pct, ts.near_expiry_gamma,
                   ts.rs_rank_21d, ts.rs_rank_63d,
                   ts.insider_buy_pct_90d,
                   ts.opening_range_break,
                   ts.vwap_deviation_pct,
                   ts.first_hour_vol_share,
                   ts.avwap_deviation_pct,
                   ts.oi_net_change_pct,
                   ts.eps_beat_last_q,
                   ts.eps_beat_streak_4q,
                   ts.eps_miss_streak_4q,
                   ts.eps_surprise_last_yr,
                   ts.eps_estimate_dispersion,
                   fs.ret_12m_ex1m,
                   mb.pct_above_200dma, mb.adv_decline_ratio, mb.net_highs_lows,
                   hfs.max_pain,
                   ts.mf_holding_pct, ts.mf_fund_count, ts.mf_chg_vs_prev,
                   ts.rollover_pct, ts.cost_of_carry_ann,
                   ts.block_deal_net_qty, ts.block_deal_value_cr,
                   ts.eps_ttm, ts.eps_growth_yoy, ts.eps_growth_qoq, ts.eps_acceleration,
                   ts.pe_ttm, ts.dvm_durability, ts.dvm_valuation, ts.dvm_momentum,
                   ts.pe_pct_rank_252d, ts.pe_vs_median_1yr, ts.pb_pct_rank_252d, ts.div_yield_ttm,
                   ts.ma_bull_frac, ts.osc_bull_frac, ts.adx_tl, ts.atr_pct_tl, ts.mfi_tl,
                   ts.pivot_dist_pct_tl, ts.delivery_avg_1m_tl, ts.beta_1y_tl,
                   ts.ret_1m_tl, ts.ret_3m_tl, ts.ret_6m_tl, ts.ret_1y_tl,
                   ts.analyst_upside_pct, ts.analyst_count, ts.analyst_buy_pct,
                   ts.roe_annual, ts.roce_annual, ts.ebitda_margin, ts.np_margin,
                   ts.promoter_pct, ts.fii_pct, ts.mf_pct, ts.pledge_pct,
                   ts.promoter_chg_qoq, ts.fii_chg_qoq, ts.mf_chg_qoq, ts.pledge_chg_qoq,
                   ts.rev_growth_yoy_q, ts.np_growth_yoy_q,
                   ts.days_since_dividend, ts.last_dividend_amt,
                   ts.days_to_ex_div, ts.days_to_board_meeting, ts.upcoming_div_pct,
                   ts.mc_52w_high_dist_pct, ts.mc_52w_low_dist_pct, ts.mc_days_from_52wh,
                   ts.mc_cagr_3y, ts.mc_cagr_5y, ts.mc_cagr_10y, ts.mc_ind_pe, ts.mc_pe_vs_ind,
                   ts.mc_consensus_pe, ts.mc_consensus_pb,
                   ts.mc_ma30_dist_pct, ts.mc_ma50_dist_pct, ts.mc_ma150_dist_pct, ts.mc_ma200_dist_pct,
                   ts.mc_del_pct_3d, ts.mc_del_pct_5d, ts.mc_del_pct_20d, ts.mc_del_acceleration,
                   ts.mc_vol_ratio, ts.mc_circuit_dist_pct, ts.mc_fno_eligible,
                   ts.mc_3d_return, ts.mc_ytd_return,
                   ts.mc_price_cash, ts.mc_consensus_eps, ts.mc_eps_vs_cons, ts.mc_pe_fwd_discount,
                   ts.mc_cp_bull_count, ts.mc_cp_bear_count, ts.mc_cp_net_score, ts.mc_cp_avg_target_pct,
                   ts.tl_vs_nifty_1m, ts.tl_vs_nifty_3m, ts.tl_vs_nifty_6m,
                   ts.tl_vs_ind_1m, ts.tl_vs_ind_3m,
                   ts.tl_seasonal_month_5y, ts.tl_dist_3m_high_pct, ts.tl_dist_3m_low_pct,
                   ts.nt_max_pain_dist_pct, ts.nt_oi_direction, ts.nt_pcr, ts.nt_option_volume_log,
                   ts.hv_10d, ts.hv_20d, ts.hv_30d, ts.hv_60d, ts.iv_hv_ratio,
                   ts.pead_score, ts.event_signal_score,
                   ts.eps_revision_3m_pct, ts.target_revision_3m_pct, ts.analyst_count_chg,
                   ts.rs_vs_sector_21d, ts.rs_vs_sector_63d,
                   ts.asm_flag, ts.gsm_stage,
                   ts.crude_corr_90d, ts.gold_corr_90d, ts.dxy_corr_90d, ts.sp500_corr_90d,
                   ts.mc_broker_buy_7d, ts.mc_broker_sell_7d, ts.mc_broker_upside,
                   ts.days_to_next_results, ts.earnings_category_yoy, ts.earnings_category_qoq,
                   ts.earnings_np_growth_yoy, ts.earnings_np_growth_qoq,
                   ts.mc_eps_vs_cons, ts.positive_turnaround, ts.negative_turnaround,
                   ts.earnings_shocker_flag, ts.earnings_shocker_gain,
                   ts.is_nifty50, ts.is_nifty100, ts.nifty_tier,
                   ts.pledge_chg_90d,
                   ts.iep_gap_pct, ts.preopen_imbalance,
                   ts.expected_move_pct, ts.stock_gex_proxy, ts.iv_term_slope,
                   ts.eps_surprise_q1, ts.eps_surprise_q2, ts.eps_beat_streak,
                   ts.eps_miss_after_streak, ts.rev_surprise_q1,
                   ts.fcf_yield_approx AS fcf_yield, ts.fcf_basis, ts.interest_coverage, ts.fcf_positive, ts.debt_coverage_risk,
                   ts.roce, ts.roce_trend, ts.quick_ratio, ts.ev_ebitda, ts.asset_turnover, ts.cfo_growth,
                   ts.interest_coverage_post_tax, ts.lt_de_ratio,
                   ts.nim, ts.cost_to_income, ts.int_income_earning_assets, ts.non_int_income_earning_assets,
                   ts.op_profit_earning_assets, ts.op_expense_earning_assets, ts.int_exp_earning_assets,
                   ts.capital_adequacy, ts.tier1_capital, ts.tier2_capital,
                   ts.gross_npa_pct, ts.net_npa_pct, ts.net_npa_to_advances, ts.num_branches,
                   ts.int_income_per_employee, ts.np_per_employee, ts.business_per_employee,
                   ts.int_income_per_branch, ts.np_per_branch,
                   ts.cfi_growth, ts.cff_growth,
                   ts.cfo_cagr_3y, ts.cfi_cagr_3y, ts.cff_cagr_3y, ts.cfo_cagr_5y, ts.cfi_cagr_5y, ts.cff_cagr_5y,
                   ts.mf_net_share_chg_pct, ts.mf_fund_count,
                   ts.mf_funds_adding, ts.mf_funds_trimming, ts.mf_add_trim_ratio,
                   ts.mf_avg_pct_assets, ts.mf_big_fund_flow, ts.mf_flow_vs_sector, ts.mf_flow_rank,
                   ts.delivery_trend_30d, ts.block_deal_flag, ts.block_deal_direction,
                   ts.short_interest_proxy,
                   ts.promoter_buy_90d_cr, ts.promoter_sell_90d_cr, ts.promoter_net_90d,
                    ts.ext_fii_holding_pct, ts.ext_dii_holding_pct, ts.ext_fii_qoq_chg, ts.ext_dii_qoq_chg,
                    ts.ext_t80_tech_score, ts.ext_t80_quality_rank, ts.ext_t80_valuation_rank, ts.ext_t80_financial_pts,
                    ts.ext_mojo_quality_rank, ts.ext_mojo_valuation_rank, ts.ext_mojo_financial_pts,
                    ts.ext_is_overall_score, ts.ext_is_percentile_rank, ts.ext_tt_score,
                   ts.insider_buy_flag, ts.insider_sell_flag,
                   ts.rating_upgrade_180d, ts.rating_downgrade_180d, ts.days_since_upgrade,
                   ts.mf_sector_flow_pct,
                   ts.receivables_days_ttm, ts.ccc_ttm, ts.ccc_trend,
                   ts.wc_deteriorating, ts.wc_improving,
                   ts.screener_bull_count, ts.screener_bear_count, ts.screener_cat_breadth,
                   ts.screener_tier1_count, ts.screener_momentum_score, ts.screener_streak_days,
                   ts.screener_name_signal, ts.screener_alpha_score,
                   macro_snap.gift_nifty_pct, macro_snap.nifty_gex,
                   macro_snap.india_10y, macro_snap.india_us_spread,
                   macro_snap.high_impact_3d, macro_snap.asia_sentiment, macro_snap.global_risk,
                   macro_snap.market_np_yoy, macro_snap.earnings_breadth_mkt,
                   macro_snap.fii_net_today,
                   macro_snap.usdinr_chg_pct, macro_snap.nifty_basis_pct, macro_snap.nifty_contango,
                   macro_snap.india_vix, macro_snap.india_mmi,
                   macro_snap.adrs_bullish_pct, macro_snap.usdinr_ret_1d,
                   macro_snap.nikkei_ret_1d, macro_snap.hangseng_ret_1d,
                   NULL::double precision AS sector_np_growth_yoy, NULL::double precision AS sector_np_growth_qoq,
                   NULL::double precision AS sector_rev_growth_yoy,
                   fh.fifty_two_week_high, fh.piotroski_f_score, fh.debt_to_equity,
                   fh.operating_margins, fh.return_on_equity, fh.revenue_growth,
                   fh.earnings_growth, fh.earnings_yield, fh.price_to_book, fh.market_cap,
                   aeh.n_analysts, aeh.buy_count, aeh.target_mean,
                   psh_az.score_value AS altman_z,
                   psh_oo.score_value AS ohlson_o,
                   psh_gn.score_value AS graham_number,
                   psh_ds.score_value AS dupont_score,
                   (SELECT COUNT(*) FROM credit_rating_events cre
                     WHERE cre.symbol = so.symbol
                       AND UPPER(cre.action) LIKE '%UPGRADE%'
                       AND date(cre.announcement_date) >= date(so.signal_date, '-365 days')
                       AND date(cre.announcement_date) <= date(so.signal_date)) AS cr_upgrades,
                   (SELECT COUNT(*) FROM credit_rating_events cre
                     WHERE cre.symbol = so.symbol
                       AND UPPER(cre.action) LIKE '%DOWNGRADE%'
                       AND date(cre.announcement_date) >= date(so.signal_date, '-365 days')
                       AND date(cre.announcement_date) <= date(so.signal_date)) AS cr_downgrades,
                   {sfs_train_sel}
            FROM signal_outcomes so
            LEFT JOIN technical_signals ts
                   ON ts.symbol = so.symbol
                  AND ts.date = (
                      SELECT MAX(ts2.date) FROM technical_signals ts2
                      WHERE ts2.symbol = so.symbol
                        AND ts2.date <= so.signal_date
                        -- see the Postgres branch: 7 days tolerates a holiday+weekend gap
                        AND ts2.date >= date(so.signal_date, '-7 days')
                  )
            {as_of_join_sql('fundamentals_history', 'fh', 'so', 'symbol', 'signal_date')}
            {as_of_join_sql('analyst_estimates_history', 'aeh', 'so', 'symbol', 'signal_date')}
            LEFT JOIN proprietary_scores_history psh_az
                   ON psh_az.symbol = so.symbol
                  AND psh_az.source = 'moneycontrol'
                  AND psh_az.score_type = 'altman_z_score'
                  AND psh_az.date = (
                      SELECT MAX(p2.date) FROM proprietary_scores_history p2
                      WHERE p2.symbol = so.symbol AND p2.source = 'moneycontrol'
                        AND p2.score_type = 'altman_z_score'
                        AND p2.date <= so.signal_date
                  )
            LEFT JOIN proprietary_scores_history psh_oo
                   ON psh_oo.symbol = so.symbol
                  AND psh_oo.source = 'moneycontrol'
                  AND psh_oo.score_type = 'ohlson_o_score'
                  AND psh_oo.date = (
                      SELECT MAX(p2.date) FROM proprietary_scores_history p2
                      WHERE p2.symbol = so.symbol AND p2.source = 'moneycontrol'
                        AND p2.score_type = 'ohlson_o_score'
                        AND p2.date <= so.signal_date
                  )
            LEFT JOIN proprietary_scores_history psh_gn
                   ON psh_gn.symbol = so.symbol
                  AND psh_gn.source = 'moneycontrol'
                  AND psh_gn.score_type = 'graham_number'
                  AND psh_gn.date = (
                      SELECT MAX(p2.date) FROM proprietary_scores_history p2
                      WHERE p2.symbol = so.symbol AND p2.source = 'moneycontrol'
                        AND p2.score_type = 'graham_number'
                        AND p2.date <= so.signal_date
                  )
            LEFT JOIN proprietary_scores_history psh_ds
                   ON psh_ds.symbol = so.symbol
                  AND psh_ds.source = 'moneycontrol'
                  AND psh_ds.score_type = 'dupont_score'
                  AND psh_ds.date = (
                      SELECT MAX(p2.date) FROM proprietary_scores_history p2
                      WHERE p2.symbol = so.symbol AND p2.source = 'moneycontrol'
                        AND p2.score_type = 'dupont_score'
                        AND p2.date <= so.signal_date
                  )
            LEFT JOIN feature_store fs
                   ON fs.symbol = so.symbol AND fs.date = so.signal_date AND fs.timeframe = 'D'
            LEFT JOIN market_breadth mb ON mb.date = so.signal_date
            LEFT JOIN historical_fno_sentiment hfs
                   ON hfs.symbol = so.symbol AND hfs.date = so.signal_date
            LEFT JOIN (
                SELECT
                    date AS snap_date,
                    MAX(CASE WHEN symbol='GIFT_NIFTY_CHG_PCT'   THEN close END) AS gift_nifty_pct,
                    MAX(CASE WHEN symbol='NIFTY_GEX'             THEN close END) AS nifty_gex,
                    MAX(CASE WHEN symbol='INDIA_10Y'             THEN close END) AS india_10y,
                    MAX(CASE WHEN symbol='INDIA_US_SPREAD'       THEN close END) AS india_us_spread,
                    MAX(CASE WHEN symbol='HIGH_IMPACT_EVENTS_3D' THEN close END) AS high_impact_3d,
                    MAX(CASE WHEN symbol='ASIA_SENTIMENT'        THEN close END) AS asia_sentiment,
                    MAX(CASE WHEN symbol='GLOBAL_RISK_SCORE'     THEN close END) AS global_risk,
                    MAX(CASE WHEN symbol='ADRS_BULLISH_PCT'      THEN close END) AS adrs_bullish_pct,
                    MAX(CASE WHEN symbol='USDINR'                THEN ret_1d  END) AS usdinr_ret_1d,
                    MAX(CASE WHEN symbol='NIKKEI'                THEN ret_1d  END) AS nikkei_ret_1d,
                    MAX(CASE WHEN symbol='HANGSENG'              THEN ret_1d  END) AS hangseng_ret_1d,
                    MAX(CASE WHEN symbol='MARKET_NP_GROWTH_YOY'  THEN close END) AS market_np_yoy,
                    MAX(CASE WHEN symbol='EARNINGS_BREADTH'       THEN close END) AS earnings_breadth_mkt,
                    MAX(CASE WHEN symbol='FII_NET_TODAY'           THEN close END) AS fii_net_today,
                    MAX(CASE WHEN symbol='INDIA_VIX'              THEN close END) AS india_vix,
                    MAX(CASE WHEN symbol='INDIA_MMI'              THEN close END) AS india_mmi,
                    MAX(CASE WHEN symbol='USDINR_CHG_PCT'          THEN close END) AS usdinr_chg_pct,
                    MAX(CASE WHEN symbol='NIFTY_BASIS_PCT'          THEN close END) AS nifty_basis_pct,
                    MAX(CASE WHEN symbol='NIFTY_CONTANGO'           THEN close END) AS nifty_contango
                FROM macro_asset_prices
                GROUP BY date
            ) macro_snap ON macro_snap.snap_date = so.signal_date
            {sfs_train_join}
            {label_join}
            WHERE {label_where}
        """
    df = read_df(q)
    if label == 'triple_barrier':
        df['outcome'] = pd.to_numeric(df['outcome'], errors='coerce').astype('Int64')
        df = df[df['outcome'].notna()].copy()
        df['outcome'] = df['outcome'].astype(int)
    else:
        df['outcome'] = df['outcome'].map({'WIN': 1, 'LOSS': 0, 'STOP_LOSS': 0})
    if 'days_to_next_earnings' not in df.columns:
        if 'days_to_next_results' in df.columns:
            df['days_to_next_earnings'] = df['days_to_next_results']
        else:
            df['days_to_next_earnings'] = 999
    if 'cr_upgrades' not in df.columns:
        df['cr_upgrades'] = 0
    if 'cr_downgrades' not in df.columns:
        df['cr_downgrades'] = 0
    return df


def _enrich_vol_rank(df: pd.DataFrame) -> pd.DataFrame:
    """Compute vol_rank (ATR percentile vs. trailing history) for each pending signal
    from stock_ohlcv prior bars — mirrors exit_labeler.compute_vol_rank's leak-free logic.

    At training time this feature comes from signal_excursions.vol_rank (populated by
    exit_labeler.py). Pending signals have no excursions row yet, so we recompute it
    on-the-fly here. Without this, the model scores every pending signal at the neutral
    default (0.5), blind to the dynamic-barrier regime it was trained to recognize.
    """
    if df.empty:
        return df

    # Deferred import: exit_labeler imports db_compat only, no circular dependency,
    # but keeping it local avoids pulling exit_labeler's module-level code at startup.
    from exit_labeler import compute_vol_rank as _vol_rank

    # Batch-fetch prior bars per symbol: ATR_WINDOW(14) + VOL_RANK_LOOKBACK(20) + buffer.
    # exit_labeler uses 36; we use the same ceiling so the series is directly comparable.
    PRIOR_BARS = 36
    vol_ranks = []
    for _, row in df.iterrows():
        symbol = row['symbol']
        signal_date = row['signal_date']
        prior = read_df(
            "SELECT high, low, close FROM stock_ohlcv "
            "WHERE symbol = ? AND date <= ? AND COALESCE(is_suspect,0) = 0 "
            "ORDER BY date DESC LIMIT ?",
            (symbol, signal_date, PRIOR_BARS),
        )
        if prior.empty:
            vol_ranks.append(0.5)
            continue
        prior_bars = list(prior[["high", "low", "close"]].itertuples(index=False, name=None))[::-1]
        vol_ranks.append(_vol_rank(prior_bars))

    df['vol_rank'] = vol_ranks
    return df


def load_pending_signals() -> pd.DataFrame:
    if use_postgres():
        q = f"""
            SELECT ts.symbol, ts.date AS signal_date, ts.signal_score, ts.signals_json,
                   ts.rsi, ts.adx, ts.nifty_regime, ts.cmp, ts.sma200, ts.volume_ratio,
                   ts.fii_3d_net,
                   ts.above_sma200,
                   COALESCE(ts.news_sentiment_score, own_news.news_30d) AS news_sentiment_score,
                   ts.pcr_oi, ts.pcr_vol,
                   ts.fii_10d_net, ts.dii_3d_net,
                   ts.delivery_pct,
                   ts.sector_ret_5d, ts.sector_ret_21d,
                   ts.sector_global_corr_21d,
                   ts.iv_rank, ts.iv_skew, ts.call_wall_dist_pct, ts.put_wall_dist_pct, ts.near_expiry_gamma,
                   ts.rs_rank_21d, ts.rs_rank_63d,
                   ts.insider_buy_pct_90d,
                   ts.opening_range_break,
                   ts.vwap_deviation_pct,
                   ts.first_hour_vol_share,
                   ts.avwap_deviation_pct,
                   ts.oi_net_change_pct,
                   ts.eps_beat_last_q,
                   ts.eps_beat_streak_4q,
                   ts.eps_miss_streak_4q,
                   ts.eps_surprise_last_yr,
                   ts.eps_estimate_dispersion,
                   fs.ret_12m_ex1m,
                   mb.pct_above_200dma, mb.adv_decline_ratio, mb.net_highs_lows,
                   hfs.max_pain,
                   ts.mf_holding_pct, ts.mf_fund_count, ts.mf_chg_vs_prev,
                   ts.rollover_pct, ts.cost_of_carry_ann,
                   ts.block_deal_net_qty, ts.block_deal_value_cr,
                   ts.eps_ttm, ts.eps_growth_yoy, ts.eps_growth_qoq, ts.eps_acceleration,
                   ts.pe_ttm, ts.dvm_durability, ts.dvm_valuation, ts.dvm_momentum,
                   ts.pe_pct_rank_252d, ts.pe_vs_median_1yr, ts.pb_pct_rank_252d, ts.div_yield_ttm,
                   ts.ma_bull_frac, ts.osc_bull_frac, ts.adx_tl, ts.atr_pct_tl, ts.mfi_tl,
                   ts.pivot_dist_pct_tl, ts.delivery_avg_1m_tl, ts.beta_1y_tl,
                   ts.ret_1m_tl, ts.ret_3m_tl, ts.ret_6m_tl, ts.ret_1y_tl,
                   ts.analyst_upside_pct, ts.analyst_count, ts.analyst_buy_pct,
                   ts.roe_annual, ts.roce_annual, ts.ebitda_margin, ts.np_margin,
                   ts.promoter_pct, ts.fii_pct, ts.mf_pct, ts.pledge_pct,
                   ts.promoter_chg_qoq, ts.fii_chg_qoq, ts.mf_chg_qoq, ts.pledge_chg_qoq,
                   ts.rev_growth_yoy_q, ts.np_growth_yoy_q,
                   ts.days_since_dividend, ts.last_dividend_amt,
                   ts.days_to_ex_div, ts.days_to_board_meeting, ts.upcoming_div_pct,
                   COALESCE(ts.mc_52w_high_dist_pct, mp.dist_52w_high) AS mc_52w_high_dist_pct, COALESCE(ts.mc_52w_low_dist_pct, mp.dist_52w_low) AS mc_52w_low_dist_pct, COALESCE(ts.mc_days_from_52wh, mp.days_from_52wh) AS mc_days_from_52wh,
                   COALESCE(ts.mc_cagr_3y, mp.cagr_3y) AS mc_cagr_3y, COALESCE(ts.mc_cagr_5y, mp.cagr_5y) AS mc_cagr_5y, COALESCE(ts.mc_cagr_10y, mp.cagr_10y) AS mc_cagr_10y, COALESCE(ts.mc_ind_pe, mp.ind_pe) AS mc_ind_pe, COALESCE(ts.mc_pe_vs_ind, mp.pe_vs_ind) AS mc_pe_vs_ind,
                   COALESCE(ts.mc_consensus_pe, mp.consensus_pe) AS mc_consensus_pe, COALESCE(ts.mc_consensus_pb, mp.consensus_pb) AS mc_consensus_pb,
                   COALESCE(ts.mc_ma30_dist_pct, mp.ma30_dist_pct) AS mc_ma30_dist_pct, COALESCE(ts.mc_ma50_dist_pct, mp.ma50_dist_pct) AS mc_ma50_dist_pct, COALESCE(ts.mc_ma150_dist_pct, mp.ma150_dist_pct) AS mc_ma150_dist_pct, COALESCE(ts.mc_ma200_dist_pct, mp.ma200_dist_pct) AS mc_ma200_dist_pct,
                   COALESCE(ts.mc_del_pct_3d, mp.del_pct_3d) AS mc_del_pct_3d, COALESCE(ts.mc_del_pct_5d, mp.del_pct_5d) AS mc_del_pct_5d, COALESCE(ts.mc_del_pct_20d, mp.del_pct_20d) AS mc_del_pct_20d, ts.mc_del_acceleration,
                   COALESCE(ts.mc_vol_ratio, mp.vol_ratio) AS mc_vol_ratio, COALESCE(ts.mc_circuit_dist_pct, mp.circuit_dist_pct) AS mc_circuit_dist_pct, ts.mc_fno_eligible,
                   COALESCE(ts.mc_3d_return, mp.ret_3d) AS mc_3d_return, COALESCE(ts.mc_ytd_return, mp.ret_ytd) AS mc_ytd_return,
                   COALESCE(ts.mc_price_cash, mp.price_cash) AS mc_price_cash, COALESCE(ts.mc_consensus_eps, mp.consensus_eps) AS mc_consensus_eps, COALESCE(ts.mc_eps_vs_cons, mp.eps_vs_cons) AS mc_eps_vs_cons, COALESCE(ts.mc_pe_fwd_discount, mp.pe_fwd_discount) AS mc_pe_fwd_discount,
                   ts.mc_cp_bull_count, ts.mc_cp_bear_count, ts.mc_cp_net_score, ts.mc_cp_avg_target_pct,
                   ts.tl_vs_nifty_1m, ts.tl_vs_nifty_3m, ts.tl_vs_nifty_6m,
                   ts.tl_vs_ind_1m, ts.tl_vs_ind_3m,
                   ts.tl_seasonal_month_5y, ts.tl_dist_3m_high_pct, ts.tl_dist_3m_low_pct,
                   ts.nt_max_pain_dist_pct, ts.nt_oi_direction, ts.nt_pcr, ts.nt_option_volume_log,
                   ts.hv_10d, ts.hv_20d, ts.hv_30d, ts.hv_60d, ts.iv_hv_ratio,
                   ts.pead_score, ts.event_signal_score,
                   ts.eps_revision_3m_pct, ts.target_revision_3m_pct, ts.analyst_count_chg,
                   ts.rs_vs_sector_21d, ts.rs_vs_sector_63d,
                   ts.asm_flag, ts.gsm_stage,
                   ts.crude_corr_90d, ts.gold_corr_90d, ts.dxy_corr_90d, ts.sp500_corr_90d,
                   ts.mc_broker_buy_7d, ts.mc_broker_sell_7d, ts.mc_broker_upside,
                   ts.days_to_next_results, ts.earnings_category_yoy, ts.earnings_category_qoq,
                   ts.earnings_np_growth_yoy, ts.earnings_np_growth_qoq,
                   COALESCE(ts.mc_eps_vs_cons, mp.eps_vs_cons) AS mc_eps_vs_cons, ts.positive_turnaround, ts.negative_turnaround,
                   ts.earnings_shocker_flag, ts.earnings_shocker_gain,
                   ts.is_nifty50, ts.is_nifty100, ts.nifty_tier,
                   ts.pledge_chg_90d,
                   ts.iep_gap_pct, ts.preopen_imbalance,
                   ts.expected_move_pct, ts.stock_gex_proxy, ts.iv_term_slope,
                   ts.eps_surprise_q1, ts.eps_surprise_q2, ts.eps_beat_streak,
                   ts.eps_miss_after_streak, ts.rev_surprise_q1,
                   ts.fcf_yield_approx AS fcf_yield, ts.fcf_basis, ts.interest_coverage, ts.fcf_positive, ts.debt_coverage_risk,
                   ts.roce, ts.roce_trend, ts.quick_ratio, ts.ev_ebitda, ts.asset_turnover, ts.cfo_growth,
                   ts.interest_coverage_post_tax, ts.lt_de_ratio,
                   ts.nim, ts.cost_to_income, ts.int_income_earning_assets, ts.non_int_income_earning_assets,
                   ts.op_profit_earning_assets, ts.op_expense_earning_assets, ts.int_exp_earning_assets,
                   ts.capital_adequacy, ts.tier1_capital, ts.tier2_capital,
                   ts.gross_npa_pct, ts.net_npa_pct, ts.net_npa_to_advances, ts.num_branches,
                   ts.int_income_per_employee, ts.np_per_employee, ts.business_per_employee,
                   ts.int_income_per_branch, ts.np_per_branch,
                   ts.cfi_growth, ts.cff_growth,
                   ts.cfo_cagr_3y, ts.cfi_cagr_3y, ts.cff_cagr_3y, ts.cfo_cagr_5y, ts.cfi_cagr_5y, ts.cff_cagr_5y,
                   ts.mf_net_share_chg_pct, ts.mf_fund_count,
                   ts.mf_funds_adding, ts.mf_funds_trimming, ts.mf_add_trim_ratio,
                   ts.mf_avg_pct_assets, ts.mf_big_fund_flow, ts.mf_flow_vs_sector, ts.mf_flow_rank,
                   ts.delivery_trend_30d, ts.block_deal_flag, ts.block_deal_direction,
                   ts.short_interest_proxy,
                   ts.promoter_buy_90d_cr, ts.promoter_sell_90d_cr, ts.promoter_net_90d,
                    ts.ext_fii_holding_pct, ts.ext_dii_holding_pct, ts.ext_fii_qoq_chg, ts.ext_dii_qoq_chg,
                    ts.ext_t80_tech_score, ts.ext_t80_quality_rank, ts.ext_t80_valuation_rank, ts.ext_t80_financial_pts,
                    ts.ext_mojo_quality_rank, ts.ext_mojo_valuation_rank, ts.ext_mojo_financial_pts,
                    ts.ext_is_overall_score, ts.ext_is_percentile_rank, ts.ext_tt_score,
                   ts.insider_buy_flag, ts.insider_sell_flag,
                   ts.rating_upgrade_180d, ts.rating_downgrade_180d, ts.days_since_upgrade,
                   ts.mf_sector_flow_pct,
                   ts.receivables_days_ttm, ts.ccc_ttm, ts.ccc_trend,
                   ts.wc_deteriorating, ts.wc_improving,
                   ts.screener_bull_count, ts.screener_bear_count, ts.screener_cat_breadth,
                   ts.screener_tier1_count, ts.screener_momentum_score, ts.screener_streak_days,
                   ts.screener_name_signal, ts.screener_alpha_score,
                   macro_snap.gift_nifty_pct, macro_snap.nifty_gex,
                   macro_snap.india_10y, macro_snap.india_us_spread,
                   macro_snap.high_impact_3d, macro_snap.asia_sentiment, macro_snap.global_risk,
                   macro_snap.market_np_yoy, macro_snap.earnings_breadth_mkt,
                   macro_snap.fii_net_today,
                   macro_snap.usdinr_chg_pct, macro_snap.nifty_basis_pct, macro_snap.nifty_contango,
                   macro_snap.india_vix, macro_snap.india_mmi,
                   macro_snap.adrs_bullish_pct, macro_snap.usdinr_ret_1d,
                   macro_snap.nikkei_ret_1d, macro_snap.hangseng_ret_1d,
                   mse.np_growth_yoy AS sector_np_growth_yoy, mse.np_growth_qoq AS sector_np_growth_qoq,
                   mse.rev_growth_yoy AS sector_rev_growth_yoy,
                   sf.fifty_two_week_high,
                   sf.piotroski_f_score, sf.debt_to_equity, sf.operating_margins,
                   sf.return_on_equity, sf.revenue_growth, sf.earnings_growth,
                   sf.earnings_yield, sf.price_to_book, sf.market_cap,
                   aeh.n_analysts, aeh.buy_count, aeh.target_mean,
                   psh_az.score_value AS altman_z,
                   psh_oo.score_value AS ohlson_o,
                   psh_gn.score_value AS graham_number,
                   psh_ds.score_value AS dupont_score,
                   -- AF-20260913-04: the 2026-08-30 fix added these to full_feature_score_sql(),
                   -- which only cs_ranker calls; this is the ensemble's own score query.
                   (SELECT COUNT(*) FROM credit_rating_events cre
                     WHERE cre.symbol = ts.symbol
                       AND UPPER(cre.action) LIKE '%UPGRADE%'
                       AND cre.announcement_date::date >= (ts.date::date - interval '365 days')
                       AND cre.announcement_date::date <= ts.date::date) AS cr_upgrades,
                   (SELECT COUNT(*) FROM credit_rating_events cre
                     WHERE cre.symbol = ts.symbol
                       AND UPPER(cre.action) LIKE '%DOWNGRADE%'
                       AND cre.announcement_date::date >= (ts.date::date - interval '365 days')
                       AND cre.announcement_date::date <= ts.date::date) AS cr_downgrades,
                   sfs.sector_pcr, sfs.total_call_oi AS sector_call_oi, sfs.total_put_oi AS sector_put_oi
            FROM technical_signals ts
            -- mc_pricefeed_daily carries the SAME MoneyControl fields as the ts.mc_*
            -- columns above, but for every symbol on every trading day (2,243/date),
            -- where the ts.mc_* copies land on roughly 1 date in 20 -- so over the
            -- training panel those features were ~95% NULL and the model read them as a
            -- single imputed constant. COALESCEd, not replaced: where the ts copy has a
            -- value it still wins, so nothing that worked before changes.
            -- Same <= date + 7-day-floor point-in-time convention as the ts LATERAL
            -- above, deliberately -- one PIT rule for this query, not two.
            LEFT JOIN LATERAL (
                SELECT * FROM mc_pricefeed_daily mp2
                WHERE mp2.symbol = ts.symbol
                  AND mp2.date <= ts.date
                  AND mp2.date >= (ts.date - interval '7 days')
                ORDER BY mp2.date DESC
                LIMIT 1
            ) mp ON TRUE
            LEFT JOIN stock_fundamentals sf ON sf.symbol = ts.symbol
            LEFT JOIN feature_store fs
                   ON fs.symbol = ts.symbol AND fs.date = ts.date AND fs.timeframe = 'D'
            LEFT JOIN market_breadth mb ON mb.date = ts.date
            LEFT JOIN historical_fno_sentiment hfs
                   ON hfs.symbol = ts.symbol AND hfs.date = ts.date
            -- Latest analyst snapshot on/before today
            {as_of_join_sql('analyst_estimates_history', 'aeh', 'ts', 'symbol', 'date', False)}
            LEFT JOIN proprietary_scores_history psh_az
                   ON psh_az.symbol = ts.symbol
                  AND psh_az.source = 'moneycontrol'
                  AND psh_az.score_type = 'altman_z_score'
                  AND psh_az.date = (
                      SELECT MAX(p2.date) FROM proprietary_scores_history p2
                      WHERE p2.symbol = ts.symbol AND p2.source = 'moneycontrol'
                        AND p2.score_type = 'altman_z_score'
                        AND p2.date <= ts.date
                  )
            LEFT JOIN proprietary_scores_history psh_oo
                   ON psh_oo.symbol = ts.symbol
                  AND psh_oo.source = 'moneycontrol'
                  AND psh_oo.score_type = 'ohlson_o_score'
                  AND psh_oo.date = (
                      SELECT MAX(p2.date) FROM proprietary_scores_history p2
                      WHERE p2.symbol = ts.symbol AND p2.source = 'moneycontrol'
                        AND p2.score_type = 'ohlson_o_score'
                        AND p2.date <= ts.date
                  )
            LEFT JOIN proprietary_scores_history psh_gn
                   ON psh_gn.symbol = ts.symbol
                  AND psh_gn.source = 'moneycontrol'
                  AND psh_gn.score_type = 'graham_number'
                  AND psh_gn.date = (
                      SELECT MAX(p2.date) FROM proprietary_scores_history p2
                      WHERE p2.symbol = ts.symbol AND p2.source = 'moneycontrol'
                        AND p2.score_type = 'graham_number'
                        AND p2.date <= ts.date
                  )
            LEFT JOIN proprietary_scores_history psh_ds
                   ON psh_ds.symbol = ts.symbol
                  AND psh_ds.source = 'moneycontrol'
                  AND psh_ds.score_type = 'dupont_score'
                  AND psh_ds.date = (
                      SELECT MAX(p2.date) FROM proprietary_scores_history p2
                      WHERE p2.symbol = ts.symbol AND p2.source = 'moneycontrol'
                        AND p2.score_type = 'dupont_score'
                        AND p2.date <= ts.date
                  )
            LEFT JOIN (
                SELECT
                    MAX(CASE WHEN symbol='GIFT_NIFTY_CHG_PCT'   THEN close END) AS gift_nifty_pct,
                    MAX(CASE WHEN symbol='NIFTY_GEX'             THEN close END) AS nifty_gex,
                    MAX(CASE WHEN symbol='INDIA_10Y'             THEN close END) AS india_10y,
                    MAX(CASE WHEN symbol='INDIA_US_SPREAD'       THEN close END) AS india_us_spread,
                    MAX(CASE WHEN symbol='HIGH_IMPACT_EVENTS_3D' THEN close END) AS high_impact_3d,
                    MAX(CASE WHEN symbol='ASIA_SENTIMENT'        THEN close END) AS asia_sentiment,
                    MAX(CASE WHEN symbol='GLOBAL_RISK_SCORE'     THEN close END) AS global_risk,
                    MAX(CASE WHEN symbol='ADRS_BULLISH_PCT'      THEN close END) AS adrs_bullish_pct,
                    MAX(CASE WHEN symbol='USDINR'                THEN ret_1d  END) AS usdinr_ret_1d,
                    MAX(CASE WHEN symbol='NIKKEI'                THEN ret_1d  END) AS nikkei_ret_1d,
                    MAX(CASE WHEN symbol='HANGSENG'              THEN ret_1d  END) AS hangseng_ret_1d,
                    MAX(CASE WHEN symbol='MARKET_NP_GROWTH_YOY'  THEN close END) AS market_np_yoy,
                    MAX(CASE WHEN symbol='EARNINGS_BREADTH'       THEN close END) AS earnings_breadth_mkt,
                    MAX(CASE WHEN symbol='FII_NET_TODAY'           THEN close END) AS fii_net_today,
                    MAX(CASE WHEN symbol='INDIA_VIX'              THEN close END) AS india_vix,
                    MAX(CASE WHEN symbol='INDIA_MMI'              THEN close END) AS india_mmi,
                    MAX(CASE WHEN symbol='USDINR_CHG_PCT'          THEN close END) AS usdinr_chg_pct,
                    MAX(CASE WHEN symbol='NIFTY_BASIS_PCT'          THEN close END) AS nifty_basis_pct,
                    MAX(CASE WHEN symbol='NIFTY_CONTANGO'           THEN close END) AS nifty_contango
                FROM macro_asset_prices
                WHERE date::text = (SELECT MAX(date)::text FROM macro_asset_prices)
            ) macro_snap ON 1=1
            LEFT JOIN mc_sector_earnings mse ON mse.sector_name = (
                SELECT ns.sector FROM nse_stocks ns WHERE ns.symbol = ts.symbol LIMIT 1
            )
            LEFT JOIN LATERAL (
                SELECT sfs2.sector_pcr, sfs2.total_call_oi, sfs2.total_put_oi
                FROM sector_fo_sentiment sfs2
                JOIN nse_stocks ns2 ON ns2.sector = sfs2.sector AND ns2.symbol = ts.symbol
                ORDER BY sfs2.date DESC
                LIMIT 1
            ) sfs ON true
            {own_news_fallback_join('ts', 'date')}
            WHERE ts.win_probability IS NULL
            -- Was `AND ts.signals_json IS NOT NULL` -- excluded every row the full-universe
            -- grid-ensurer (backfill_technical_features.py --full-today) writes, since those
            -- rows correctly have no signals_json (no specific pattern matched, just a
            -- feature-complete row for every liquid stock). Downstream feature building
            -- already treats a missing signals_json as '[]' (see sig_col fallback below),
            -- so the filter was never protecting against a real crash -- it silently
            -- collapsed scoring coverage to ~1-3%/day once the grid-ensurer landed
            -- (2026-07-11), since the vast majority of daily rows are now grid rows, not
            -- pattern-matched signal rows. Found + fixed 2026-07-18.
            ORDER BY ts.date DESC
            LIMIT 10000
        """
    else:
        # SQLite compatible version
        con = connect()
        cur = con.cursor()
        
        def get_existing_columns(table):
            try:
                cur.execute(f"PRAGMA table_info({table})")
                return {row[1].lower() for row in cur.fetchall()}
            except Exception:
                return set()
        
        ts_cols = get_existing_columns("technical_signals")
        sf_cols = get_existing_columns("stock_fundamentals")
        aeh_cols = get_existing_columns("analyst_estimates_history")
        psh_cols = get_existing_columns("proprietary_scores_history")
        fs_cols = get_existing_columns("feature_store")
        mb_cols = get_existing_columns("market_breadth")
        hfs_cols = get_existing_columns("historical_fno_sentiment")
        sfs_cols = get_existing_columns("sector_fo_sentiment")
        mse_cols = get_existing_columns("mc_sector_earnings")
        con.close()

        def ts_c(col, alias=None):
            out_alias = alias if alias else col
            return f"ts.{col}" if col.lower() in ts_cols else f"NULL AS {out_alias}"

        def sf_c(col, alias=None):
            out_alias = alias if alias else col
            return f"sf.{col}" if col.lower() in sf_cols else f"NULL AS {out_alias}"

        def aeh_c(col, alias=None):
            out_alias = alias if alias else col
            return f"aeh.{col}" if col.lower() in aeh_cols else f"NULL AS {out_alias}"

        def psh_az_c(col, alias=None):
            out_alias = alias if alias else col
            return f"psh_az.{col}" if col.lower() in psh_cols else f"NULL AS {out_alias}"

        def psh_oo_c(col, alias=None):
            out_alias = alias if alias else col
            return f"psh_oo.{col}" if col.lower() in psh_cols else f"NULL AS {out_alias}"

        def psh_gn_c(col, alias=None):
            out_alias = alias if alias else col
            return f"psh_gn.{col}" if col.lower() in psh_cols else f"NULL AS {out_alias}"

        def psh_ds_c(col, alias=None):
            out_alias = alias if alias else col
            return f"psh_ds.{col}" if col.lower() in psh_cols else f"NULL AS {out_alias}"

        def fs_c(col, alias=None):
            out_alias = alias if alias else col
            return f"fs.{col}" if col.lower() in fs_cols else f"NULL AS {out_alias}"

        def mb_c(col, alias=None):
            out_alias = alias if alias else col
            return f"mb.{col}" if col.lower() in mb_cols else f"NULL AS {out_alias}"

        def hfs_c(col, alias=None):
            out_alias = alias if alias else col
            return f"hfs.{col}" if col.lower() in hfs_cols else f"NULL AS {out_alias}"

        sfs_pcr_sel = "sfs.sector_pcr" if "sector_pcr" in sfs_cols else "NULL AS sector_pcr"
        sfs_call_sel = "sfs.total_call_oi AS sector_call_oi" if "total_call_oi" in sfs_cols else "NULL AS sector_call_oi"
        sfs_put_sel = "sfs.total_put_oi AS sector_put_oi" if "total_put_oi" in sfs_cols else "NULL AS sector_put_oi"
        # sector_fo_sentiment is created by run()'s startup DDL / sector_fo_proxy.py, not
        # db.ts's schema -- unlike the other joined tables, it may not exist yet on a fresh
        # SQLite DB, and unlike a missing column, a missing TABLE makes the JOIN itself raise
        # "no such table" regardless of which columns are selected from it. Drop the join
        # entirely when the table isn't there (sfs_pcr_sel/sfs_call_sel/sfs_put_sel above
        # already default to NULL for this same case, so the SELECT list stays consistent).
        sfs_join_sel = """
            LEFT JOIN sector_fo_sentiment sfs
                   ON sfs.sector = (SELECT ns.sector FROM nse_stocks ns WHERE ns.symbol = ts.symbol LIMIT 1)
                  AND sfs.date = (
                      SELECT MAX(sfs2.date) FROM sector_fo_sentiment sfs2
                      JOIN nse_stocks ns2 ON ns2.sector = sfs2.sector AND ns2.symbol = ts.symbol
                      WHERE sfs2.date <= ts.date
                  )
        """ if sfs_cols else ""

        sector_np_yoy_sel = "mse.np_growth_yoy AS sector_np_growth_yoy" if "np_growth_yoy" in mse_cols else "NULL AS sector_np_growth_yoy"
        sector_np_qoq_sel = "mse.np_growth_qoq AS sector_np_growth_qoq" if "np_growth_qoq" in mse_cols else "NULL AS sector_np_growth_qoq"
        sector_rev_yoy_sel = "mse.rev_growth_yoy AS sector_rev_growth_yoy" if "rev_growth_yoy" in mse_cols else "NULL AS sector_rev_growth_yoy"

        q = f"""
            SELECT ts.symbol, ts.date AS signal_date, {ts_c('signal_score')}, {ts_c('signals_json')},
                   {ts_c('rsi')}, {ts_c('adx')}, {ts_c('nifty_regime')}, {ts_c('cmp')}, {ts_c('sma200')}, {ts_c('volume_ratio')},
                   {ts_c('fii_3d_net')},
                   {ts_c('above_sma200')},
                   {ts_c('news_sentiment_score')},
                   {ts_c('pcr_oi')}, {ts_c('pcr_vol')},
                   {ts_c('fii_10d_net')}, {ts_c('dii_3d_net')},
                   {ts_c('delivery_pct')},
                   {ts_c('sector_ret_5d')}, {ts_c('sector_ret_21d')},
                   {ts_c('sector_global_corr_21d')},
                   {ts_c('iv_rank')}, {ts_c('iv_skew')},
                   {ts_c('rs_rank_21d')}, {ts_c('rs_rank_63d')},
                   {ts_c('insider_buy_pct_90d')},
                   {ts_c('opening_range_break')},
                   {ts_c('vwap_deviation_pct')},
                   {ts_c('first_hour_vol_share')},
                   {ts_c('avwap_deviation_pct')},
                   {ts_c('oi_net_change_pct')},
                   {ts_c('eps_beat_last_q')},
                   {ts_c('eps_beat_streak_4q')},
                   {ts_c('eps_miss_streak_4q')},
                   {ts_c('eps_surprise_last_yr')},
                   {ts_c('eps_estimate_dispersion')},
                   {fs_c('ret_12m_ex1m')},
                   {mb_c('pct_above_200dma')}, {mb_c('adv_decline_ratio')}, {mb_c('net_highs_lows')},
                   {hfs_c('max_pain')},
                   {ts_c('mf_holding_pct')}, {ts_c('mf_fund_count')}, {ts_c('mf_chg_vs_prev')},
                   {ts_c('rollover_pct')}, {ts_c('cost_of_carry_ann')},
                   {ts_c('block_deal_net_qty')}, {ts_c('block_deal_value_cr')},
                   {ts_c('eps_ttm')}, {ts_c('eps_growth_yoy')}, {ts_c('eps_growth_qoq')}, {ts_c('eps_acceleration')},
                   {ts_c('pe_ttm')}, {ts_c('dvm_durability')}, {ts_c('dvm_valuation')}, {ts_c('dvm_momentum')},
                   {ts_c('pe_pct_rank_252d')}, {ts_c('pe_vs_median_1yr')}, {ts_c('pb_pct_rank_252d')}, {ts_c('div_yield_ttm')},
                   {ts_c('ma_bull_frac')}, {ts_c('osc_bull_frac')}, {ts_c('adx_tl')}, {ts_c('atr_pct_tl')}, {ts_c('mfi_tl')},
                   {ts_c('pivot_dist_pct_tl')}, {ts_c('delivery_avg_1m_tl')}, {ts_c('beta_1y_tl')},
                   {ts_c('ret_1m_tl')}, {ts_c('ret_3m_tl')}, {ts_c('ret_6m_tl')}, {ts_c('ret_1y_tl')},
                   {ts_c('analyst_upside_pct')}, {ts_c('analyst_count')}, {ts_c('analyst_buy_pct')},
                   {ts_c('roe_annual')}, {ts_c('roce_annual')}, {ts_c('ebitda_margin')}, {ts_c('np_margin')},
                   {ts_c('promoter_pct')}, {ts_c('fii_pct')}, {ts_c('mf_pct')}, {ts_c('pledge_pct')},
                   {ts_c('promoter_chg_qoq')}, {ts_c('fii_chg_qoq')}, {ts_c('mf_chg_qoq')}, {ts_c('pledge_chg_qoq')},
                   {ts_c('rev_growth_yoy_q')}, {ts_c('np_growth_yoy_q')},
                   {ts_c('days_since_dividend')}, {ts_c('last_dividend_amt')},
                   {ts_c('days_to_ex_div')}, {ts_c('days_to_board_meeting')}, {ts_c('upcoming_div_pct')},
                   {ts_c('mc_52w_high_dist_pct')}, {ts_c('mc_52w_low_dist_pct')}, {ts_c('mc_days_from_52wh')},
                   {ts_c('mc_cagr_3y')}, {ts_c('mc_cagr_5y')}, {ts_c('mc_cagr_10y')}, {ts_c('mc_ind_pe')}, {ts_c('mc_pe_vs_ind')},
                   {ts_c('mc_consensus_pe')}, {ts_c('mc_consensus_pb')},
                   {ts_c('mc_ma30_dist_pct')}, {ts_c('mc_ma50_dist_pct')}, {ts_c('mc_ma150_dist_pct')}, {ts_c('mc_ma200_dist_pct')},
                   {ts_c('mc_del_pct_3d')}, {ts_c('mc_del_pct_5d')}, {ts_c('mc_del_pct_20d')}, {ts_c('mc_del_acceleration')},
                   {ts_c('mc_vol_ratio')}, {ts_c('mc_circuit_dist_pct')}, {ts_c('mc_fno_eligible')},
                   {ts_c('mc_3d_return')}, {ts_c('mc_ytd_return')},
                   {ts_c('mc_price_cash')}, {ts_c('mc_consensus_eps')}, {ts_c('mc_eps_vs_cons')}, {ts_c('mc_pe_fwd_discount')},
                   {ts_c('mc_cp_bull_count')}, {ts_c('mc_cp_bear_count')}, {ts_c('mc_cp_net_score')}, {ts_c('mc_cp_avg_target_pct')},
                   {ts_c('tl_vs_nifty_1m')}, {ts_c('tl_vs_nifty_3m')}, {ts_c('tl_vs_nifty_6m')},
                   {ts_c('tl_vs_ind_1m')}, {ts_c('tl_vs_ind_3m')},
                   {ts_c('tl_seasonal_month_5y')}, {ts_c('tl_dist_3m_high_pct')}, {ts_c('tl_dist_3m_low_pct')},
                   {ts_c('nt_max_pain_dist_pct')}, {ts_c('nt_oi_direction')}, {ts_c('nt_pcr')}, {ts_c('nt_option_volume_log')},
                   {ts_c('hv_10d')}, {ts_c('hv_20d')}, {ts_c('hv_30d')}, {ts_c('hv_60d')}, {ts_c('iv_hv_ratio')},
                   {ts_c('pead_score')}, {ts_c('event_signal_score')},
                   {ts_c('eps_revision_3m_pct')}, {ts_c('target_revision_3m_pct')}, {ts_c('analyst_count_chg')},
                   {ts_c('rs_vs_sector_21d')}, {ts_c('rs_vs_sector_63d')},
                   {ts_c('asm_flag')}, {ts_c('gsm_stage')},
                   {ts_c('crude_corr_90d')}, {ts_c('gold_corr_90d')}, {ts_c('dxy_corr_90d')}, {ts_c('sp500_corr_90d')},
                   {ts_c('mc_broker_buy_7d')}, {ts_c('mc_broker_sell_7d')}, {ts_c('mc_broker_upside')},
                   {ts_c('days_to_next_results')}, {ts_c('earnings_category_yoy')}, {ts_c('earnings_category_qoq')},
                   {ts_c('earnings_np_growth_yoy')}, {ts_c('earnings_np_growth_qoq')},
                   {ts_c('mc_eps_vs_cons')}, {ts_c('positive_turnaround')}, {ts_c('negative_turnaround')},
                   {ts_c('earnings_shocker_flag')}, {ts_c('earnings_shocker_gain')},
                   {ts_c('is_nifty50')}, {ts_c('is_nifty100')}, {ts_c('nifty_tier')},
                   {ts_c('pledge_chg_90d')},
                   {ts_c('iep_gap_pct')}, {ts_c('preopen_imbalance')},
                   {ts_c('expected_move_pct')}, {ts_c('stock_gex_proxy')}, {ts_c('iv_term_slope')},
                   {ts_c('eps_surprise_q1')}, {ts_c('eps_surprise_q2')}, {ts_c('eps_beat_streak')},
                   {ts_c('eps_miss_after_streak')}, {ts_c('rev_surprise_q1')},
                   {ts_c('fcf_yield_approx', 'fcf_yield')}, {ts_c('fcf_basis')}, {ts_c('interest_coverage')}, {ts_c('fcf_positive')}, {ts_c('debt_coverage_risk')},
                   {ts_c('roce')}, {ts_c('roce_trend')}, {ts_c('quick_ratio')}, {ts_c('ev_ebitda')}, {ts_c('asset_turnover')}, {ts_c('cfo_growth')},
                   {ts_c('interest_coverage_post_tax')}, {ts_c('lt_de_ratio')},
                   {ts_c('nim')}, {ts_c('cost_to_income')}, {ts_c('int_income_earning_assets')}, {ts_c('non_int_income_earning_assets')},
                   {ts_c('op_profit_earning_assets')}, {ts_c('op_expense_earning_assets')}, {ts_c('int_exp_earning_assets')},
                   {ts_c('capital_adequacy')}, {ts_c('tier1_capital')}, {ts_c('tier2_capital')},
                   {ts_c('gross_npa_pct')}, {ts_c('net_npa_pct')}, {ts_c('net_npa_to_advances')}, {ts_c('num_branches')},
                   {ts_c('int_income_per_employee')}, {ts_c('np_per_employee')}, {ts_c('business_per_employee')},
                   {ts_c('int_income_per_branch')}, {ts_c('np_per_branch')},
                   {ts_c('cfi_growth')}, {ts_c('cff_growth')},
                   {ts_c('cfo_cagr_3y')}, {ts_c('cfi_cagr_3y')}, {ts_c('cff_cagr_3y')}, {ts_c('cfo_cagr_5y')}, {ts_c('cfi_cagr_5y')}, {ts_c('cff_cagr_5y')},
                   {ts_c('mf_net_share_chg_pct')}, {ts_c('mf_fund_count')},
                   {ts_c('mf_funds_adding')}, {ts_c('mf_funds_trimming')}, {ts_c('mf_add_trim_ratio')},
                   {ts_c('mf_avg_pct_assets')}, {ts_c('mf_big_fund_flow')}, {ts_c('mf_flow_vs_sector')}, {ts_c('mf_flow_rank')},
                   {ts_c('delivery_trend_30d')}, {ts_c('block_deal_flag')}, {ts_c('block_deal_direction')},
                   {ts_c('short_interest_proxy')},
                   {ts_c('promoter_buy_90d_cr')}, {ts_c('promoter_sell_90d_cr')}, {ts_c('promoter_net_90d')},
                   {ts_c('ext_fii_holding_pct')}, {ts_c('ext_dii_holding_pct')}, {ts_c('ext_fii_qoq_chg')}, {ts_c('ext_dii_qoq_chg')},
                   {ts_c('ext_t80_tech_score')}, {ts_c('ext_t80_quality_rank')}, {ts_c('ext_t80_valuation_rank')}, {ts_c('ext_t80_financial_pts')},
                   {ts_c('ext_mojo_quality_rank')}, {ts_c('ext_mojo_valuation_rank')}, {ts_c('ext_mojo_financial_pts')},
                   {ts_c('ext_is_overall_score')}, {ts_c('ext_is_percentile_rank')}, {ts_c('ext_tt_score')},
                   {ts_c('insider_buy_flag')}, {ts_c('insider_sell_flag')},
                   {ts_c('rating_upgrade_180d')}, {ts_c('rating_downgrade_180d')}, {ts_c('days_since_upgrade')},
                   {ts_c('mf_sector_flow_pct')},
                   {ts_c('receivables_days_ttm')}, {ts_c('ccc_ttm')}, {ts_c('ccc_trend')},
                   {ts_c('wc_deteriorating')}, {ts_c('wc_improving')},
                   {ts_c('screener_bull_count')}, {ts_c('screener_bear_count')}, {ts_c('screener_cat_breadth')},
                   {ts_c('screener_tier1_count')}, {ts_c('screener_momentum_score')}, {ts_c('screener_streak_days')},
                   {ts_c('screener_name_signal')}, {ts_c('screener_alpha_score')},
                   macro_snap.gift_nifty_pct, macro_snap.nifty_gex,
                   macro_snap.india_10y, macro_snap.india_us_spread,
                   macro_snap.high_impact_3d, macro_snap.asia_sentiment, macro_snap.global_risk,
                   macro_snap.market_np_yoy, macro_snap.earnings_breadth_mkt,
                   macro_snap.fii_net_today,
                   macro_snap.usdinr_chg_pct, macro_snap.nifty_basis_pct, macro_snap.nifty_contango,
                   macro_snap.india_vix, macro_snap.india_mmi,
                   macro_snap.adrs_bullish_pct, macro_snap.usdinr_ret_1d,
                   macro_snap.nikkei_ret_1d, macro_snap.hangseng_ret_1d,
                   {sector_np_yoy_sel}, {sector_np_qoq_sel},
                   {sector_rev_yoy_sel},
                   {sf_c('fifty_two_week_high')},
                   {sf_c('piotroski_f_score')}, {sf_c('debt_to_equity')}, {sf_c('operating_margins')},
                   {sf_c('return_on_equity')}, {sf_c('revenue_growth')}, {sf_c('earnings_growth')},
                   {sf_c('earnings_yield')}, {sf_c('price_to_book')}, {sf_c('market_cap')},
                   {aeh_c('n_analysts')}, {aeh_c('buy_count')}, {aeh_c('target_mean')},
                   {psh_az_c('score_value', 'altman_z')},
                   {psh_oo_c('score_value', 'ohlson_o')},
                   {psh_gn_c('score_value', 'graham_number')},
                   {psh_ds_c('score_value', 'dupont_score')},
                   {sfs_pcr_sel}, {sfs_call_sel}, {sfs_put_sel}
            FROM technical_signals ts
            LEFT JOIN stock_fundamentals sf ON sf.symbol = ts.symbol
            LEFT JOIN feature_store fs
                   ON fs.symbol = ts.symbol AND fs.date = ts.date AND fs.timeframe = 'D'
            LEFT JOIN market_breadth mb ON mb.date = ts.date
            LEFT JOIN historical_fno_sentiment hfs
                   ON hfs.symbol = ts.symbol AND hfs.date = ts.date
            {as_of_join_sql('analyst_estimates_history', 'aeh', 'ts', 'symbol', 'date', False)}
            LEFT JOIN proprietary_scores_history psh_az
                   ON psh_az.symbol = ts.symbol
                  AND psh_az.source = 'moneycontrol'
                  AND psh_az.score_type = 'altman_z_score'
                  AND psh_az.date = (
                      SELECT MAX(p2.date) FROM proprietary_scores_history p2
                      WHERE p2.symbol = ts.symbol AND p2.source = 'moneycontrol'
                        AND p2.score_type = 'altman_z_score'
                        AND p2.date <= ts.date
                  )
            LEFT JOIN proprietary_scores_history psh_oo
                   ON psh_oo.symbol = ts.symbol
                  AND psh_oo.source = 'moneycontrol'
                  AND psh_oo.score_type = 'ohlson_o_score'
                  AND psh_oo.date = (
                      SELECT MAX(p2.date) FROM proprietary_scores_history p2
                      WHERE p2.symbol = ts.symbol AND p2.source = 'moneycontrol'
                        AND p2.score_type = 'ohlson_o_score'
                        AND p2.date <= ts.date
                  )
            LEFT JOIN proprietary_scores_history psh_gn
                   ON psh_gn.symbol = ts.symbol
                  AND psh_gn.source = 'moneycontrol'
                  AND psh_gn.score_type = 'graham_number'
                  AND psh_gn.date = (
                      SELECT MAX(p2.date) FROM proprietary_scores_history p2
                      WHERE p2.symbol = ts.symbol AND p2.source = 'moneycontrol'
                        AND p2.score_type = 'graham_number'
                        AND p2.date <= ts.date
                  )
            LEFT JOIN proprietary_scores_history psh_ds
                   ON psh_ds.symbol = ts.symbol
                  AND psh_ds.source = 'moneycontrol'
                  AND psh_ds.score_type = 'dupont_score'
                  AND psh_ds.date = (
                      SELECT MAX(p2.date) FROM proprietary_scores_history p2
                      WHERE p2.symbol = ts.symbol AND p2.source = 'moneycontrol'
                        AND p2.score_type = 'dupont_score'
                        AND p2.date <= ts.date
                  )
            LEFT JOIN (
                SELECT
                    MAX(CASE WHEN symbol='GIFT_NIFTY_CHG_PCT'   THEN close END) AS gift_nifty_pct,
                    MAX(CASE WHEN symbol='NIFTY_GEX'             THEN close END) AS nifty_gex,
                    MAX(CASE WHEN symbol='INDIA_10Y'             THEN close END) AS india_10y,
                    MAX(CASE WHEN symbol='INDIA_US_SPREAD'       THEN close END) AS india_us_spread,
                    MAX(CASE WHEN symbol='HIGH_IMPACT_EVENTS_3D' THEN close END) AS high_impact_3d,
                    MAX(CASE WHEN symbol='ASIA_SENTIMENT'        THEN close END) AS asia_sentiment,
                    MAX(CASE WHEN symbol='GLOBAL_RISK_SCORE'     THEN close END) AS global_risk,
                    MAX(CASE WHEN symbol='ADRS_BULLISH_PCT'      THEN close END) AS adrs_bullish_pct,
                    MAX(CASE WHEN symbol='USDINR'                THEN ret_1d  END) AS usdinr_ret_1d,
                    MAX(CASE WHEN symbol='NIKKEI'                THEN ret_1d  END) AS nikkei_ret_1d,
                    MAX(CASE WHEN symbol='HANGSENG'              THEN ret_1d  END) AS hangseng_ret_1d,
                    MAX(CASE WHEN symbol='MARKET_NP_GROWTH_YOY'  THEN close END) AS market_np_yoy,
                    MAX(CASE WHEN symbol='EARNINGS_BREADTH'       THEN close END) AS earnings_breadth_mkt,
                    MAX(CASE WHEN symbol='FII_NET_TODAY'           THEN close END) AS fii_net_today,
                    MAX(CASE WHEN symbol='INDIA_VIX'              THEN close END) AS india_vix,
                    MAX(CASE WHEN symbol='INDIA_MMI'              THEN close END) AS india_mmi,
                    MAX(CASE WHEN symbol='USDINR_CHG_PCT'          THEN close END) AS usdinr_chg_pct,
                    MAX(CASE WHEN symbol='NIFTY_BASIS_PCT'          THEN close END) AS nifty_basis_pct,
                    MAX(CASE WHEN symbol='NIFTY_CONTANGO'           THEN close END) AS nifty_contango
                FROM macro_asset_prices
                WHERE date = (SELECT MAX(date) FROM macro_asset_prices)
            ) macro_snap ON 1=1
            LEFT JOIN mc_sector_earnings mse ON mse.sector_name = (
                SELECT ns.sector FROM nse_stocks ns WHERE ns.symbol = ts.symbol LIMIT 1
            )
            {sfs_join_sel}
            WHERE ts.win_probability IS NULL
            -- See matching comment in the Postgres branch above -- same fix, same reason.
            ORDER BY ts.date DESC
            LIMIT 10000
        """
    df = read_df(q)
    df['horizon_days'] = 15
    return _enrich_vol_rank(df)


# ── Model Building ────────────────────────────────────────────────────────────

_LIGHTGBM_DEVICE_CACHE: dict[str, str] = {}


def _truthy_env(name: str) -> bool:
    return os.getenv(name, '').strip().lower() in {'1', 'true', 'yes', 'y', 'on'}


def _torch_cuda_available() -> bool:
    try:
        import torch
        return bool(torch.cuda.is_available())
    except ImportError:
        return False


def _probe_lightgbm_device(device: str) -> bool:
    """Fit a tiny LightGBM model while suppressing native stderr from failed CUDA builds."""
    if device in _LIGHTGBM_DEVICE_CACHE:
        return _LIGHTGBM_DEVICE_CACHE[device] == device

    try:
        from lightgbm import LGBMClassifier
        import numpy as np
        with open(os.devnull, 'w') as devnull:
            old_stderr = os.dup(2)
            try:
                os.dup2(devnull.fileno(), 2)
                probe = LGBMClassifier(n_estimators=1, device=device, verbose=-1)
                probe.fit(np.array([[0], [1]]), np.array([0, 1]))
            finally:
                os.dup2(old_stderr, 2)
                os.close(old_stderr)
        _LIGHTGBM_DEVICE_CACHE[device] = device
        return True
    except Exception:
        _LIGHTGBM_DEVICE_CACHE[device] = 'cpu'
        return False


def _lightgbm_device(requested: str | None = None) -> str:
    """Return a LightGBM device that is safe for the installed wheel."""
    requested = (requested or os.getenv('ML_ENSEMBLE_LIGHTGBM_DEVICE') or 'cpu').strip().lower()
    if requested in {'', 'auto'}:
        requested = 'cuda' if _truthy_env('ML_ENSEMBLE_ENABLE_LGBM_CUDA') else 'cpu'
    if requested == 'cpu':
        return 'cpu'
    if requested == 'cuda' and not _torch_cuda_available():
        print("[Ensemble] LightGBM CUDA requested but torch sees no CUDA GPU; using CPU.")
        return 'cpu'
    if requested in {'cuda', 'gpu'} and _probe_lightgbm_device(requested):
        return requested
    print(f"[Ensemble] LightGBM {requested!r} device unavailable in this build; using CPU.")
    return 'cpu'


def _xgboost_device() -> str:
    """Return the preferred XGBoost device."""
    if _truthy_env('ML_ENSEMBLE_FORCE_CPU'):
        return 'cpu'
    return 'cuda' if _torch_cuda_available() else 'cpu'


def _base_models(scale_pos_weight: float = 1.0, tuned_params: dict | None = None, *, cv):
    # No default: an int here silently means sklearn's StratifiedKFold inside
    # CalibratedClassifierCV, which shuffles time order -- the exact embargo-violating bug this
    # file's own outer TimeSeriesSplit exists to prevent (recurring-bugs.md, "An int passed as
    # cv= ... silently means StratifiedKFold"). The one real call site already passes a real
    # TimeSeriesSplit; a bare int default here was a latent trap for any future call site that
    # forgot to, with nothing to catch it. Keyword-only + no default makes an omission a loud
    # TypeError instead of a silent wrong split.
    from sklearn.ensemble import RandomForestClassifier, ExtraTreesClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.calibration import CalibratedClassifierCV
    from lightgbm import LGBMClassifier
    from xgboost import XGBClassifier

    tp = tuned_params or {}
    lgbm_device = _lightgbm_device()
    xgb_device = _xgboost_device()

    lgbm_params = {
        'n_estimators': 300, 'max_depth': 4, 'learning_rate': 0.04,
        'subsample': 0.8, 'min_child_samples': 5, 'random_state': 42,
        'device': lgbm_device, 'verbose': -1, 'class_weight': 'balanced',
    }
    lgbm_params.update(tp.get('lgbm', {}))
    lgbm_params['device'] = _lightgbm_device(str(lgbm_params.get('device', 'cpu')))
    lgbm = CalibratedClassifierCV(
        LGBMClassifier(**lgbm_params),
        method='isotonic', cv=cv,
    )

    xgb_params = {
        'n_estimators': 300, 'max_depth': 4, 'learning_rate': 0.04,
        'subsample': 0.8, 'random_state': 42, 'scale_pos_weight': scale_pos_weight,
        'device': xgb_device, 'eval_metric': 'logloss', 'verbosity': 0,
    }
    xgb_params.update(tp.get('xgb', {}))
    if _truthy_env('ML_ENSEMBLE_FORCE_CPU') or (
        str(xgb_params.get('device', 'cpu')).startswith('cuda') and not _torch_cuda_available()
    ):
        xgb_params['device'] = 'cpu'
    xgb_model = CalibratedClassifierCV(
        XGBClassifier(**xgb_params),
        method='isotonic', cv=cv,
    )

    rf = CalibratedClassifierCV(
        RandomForestClassifier(
            n_estimators=300, max_depth=6, min_samples_leaf=5,
            n_jobs=-1, random_state=42, class_weight='balanced',
        ),
        method='isotonic', cv=cv,
    )
    et = CalibratedClassifierCV(
        ExtraTreesClassifier(
            n_estimators=300, max_depth=6, min_samples_leaf=5,
            n_jobs=-1, random_state=42, class_weight='balanced',
        ),
        method='isotonic', cv=cv,
    )
    lr = CalibratedClassifierCV(
        LogisticRegression(C=1.0, max_iter=1000, random_state=42),
        method='sigmoid', cv=cv,
    )

    models = [('lgbm', lgbm), ('xgb', xgb_model), ('rf', rf), ('et', et), ('lr', lr)]

    try:
        from catboost import CatBoostClassifier
        cb_params = {
            'iterations': 300, 'depth': 4, 'learning_rate': 0.04,
            'subsample': 0.8, 'random_seed': 42, 'verbose': False,
            'thread_count': -1, 'auto_class_weights': 'Balanced',
        }
        cb_params.update(tp.get('catboost', {}))
        cb = CalibratedClassifierCV(
            CatBoostClassifier(**cb_params),
            method='isotonic', cv=cv,
        )
        models.append(('catboost', cb))
        print("[Ensemble] CatBoostClassifier successfully integrated into base model stack.")
    except ImportError:
        pass

    return models


def tune_hyperparameters(X: pd.DataFrame, y: pd.Series, weights: np.ndarray | None,
                          spw: float, embargo: int, n_splits: int = 5, n_trials: int = 20,
                          dates: pd.Series | None = None,
                          horizon_days: int | None = None) -> dict:
    """Run Optuna Bayesian hyperparameter search to find best parameters for LightGBM, XGBoost, and CatBoost."""
    import optuna
    from sklearn.model_selection import TimeSeriesSplit
    from sklearn.metrics import roc_auc_score
    from lightgbm import LGBMClassifier
    from xgboost import XGBClassifier

    optuna.logging.set_verbosity(optuna.logging.WARNING)

    if dates is not None and len(dates) == len(X) and pd.Series(dates).nunique() > 2:
        skf = make_purged_group_time_series_split(
            dates,
            horizon_days=horizon_days if horizon_days is not None else max(1, embargo),
            n_splits=n_splits,
        )
    else:
        effective_embargo = min(embargo, len(X) // 10)
        n_eff = n_splits
        if effective_embargo > 0:
            n_eff = max(2, min(n_splits, len(X) // max(1, effective_embargo + 1) - 1))
        skf = TimeSeriesSplit(n_splits=n_eff, gap=effective_embargo)
    sw = weights if weights is not None else None

    def objective(trial):
        lgbm_lr = trial.suggest_float('lgbm_lr', 0.01, 0.1, log=True)
        lgbm_depth = trial.suggest_int('lgbm_depth', 3, 6)
        lgbm_sub = trial.suggest_float('lgbm_sub', 0.6, 0.9)

        xgb_lr = trial.suggest_float('xgb_lr', 0.01, 0.1, log=True)
        xgb_depth = trial.suggest_int('xgb_depth', 3, 6)
        xgb_sub = trial.suggest_float('xgb_sub', 0.6, 0.9)

        scores = []
        for train_idx, val_idx in skf.split(X, y):
            X_tr, y_tr = X.iloc[train_idx], y.iloc[train_idx]
            X_val, y_val = X.iloc[val_idx], y.iloc[val_idx]
            sw_tr = sw[train_idx] if sw is not None else None

            m_lgbm = LGBMClassifier(
                n_estimators=100, max_depth=lgbm_depth, learning_rate=lgbm_lr,
                subsample=lgbm_sub, random_state=42, verbose=-1, class_weight='balanced'
            )
            m_lgbm.fit(X_tr, y_tr, sample_weight=sw_tr)
            p_lgbm = m_lgbm.predict_proba(X_val)[:, 1]

            m_xgb = XGBClassifier(
                n_estimators=100, max_depth=xgb_depth, learning_rate=xgb_lr,
                subsample=xgb_sub, random_state=42, scale_pos_weight=spw,
                eval_metric='logloss', verbosity=0
            )
            m_xgb.fit(X_tr, y_tr, sample_weight=sw_tr)
            p_xgb = m_xgb.predict_proba(X_val)[:, 1]

            p_blend = 0.5 * p_lgbm + 0.5 * p_xgb
            if y_val.nunique() > 1:
                scores.append(roc_auc_score(y_val, p_blend))
            else:
                scores.append(0.5)
        return float(np.mean(scores))

    print(f"[Ensemble] Running hyperparameter tuning with Optuna ({n_trials} trials)...")
    study = optuna.create_study(direction='maximize')
    study.optimize(objective, n_trials=n_trials)

    best = study.best_params
    print(f"[Ensemble] Best trial validation AUC: {study.best_value:.4f}")
    print(f"[Ensemble] Best tuned params: {best}")

    return {
        'lgbm': {
            'learning_rate': best['lgbm_lr'],
            'max_depth': best['lgbm_depth'],
            'subsample': best['lgbm_sub'],
        },
        'xgb': {
            'learning_rate': best['xgb_lr'],
            'max_depth': best['xgb_depth'],
            'subsample': best['xgb_sub'],
        },
        'catboost': {
            'learning_rate': best['lgbm_lr'],
            'depth': best['lgbm_depth'],
            'subsample': best['lgbm_sub'],
        }
    }


def average_uniqueness(start_days, horizons) -> list:
    """López de Prado average uniqueness per label. A label spans [start, start+horizon)
    days; concurrency at a day = number of spans covering it; uniqueness = mean(1/concurrency)
    over the span. Overlapping (crowded) periods — where outcomes share the same forward
    market window and are thus correlated — get lower weight, so the non-IID overcounting
    that inflates CV-vs-holdout is corrected. Returns weights aligned to input order."""
    n = len(start_days)
    starts = [int(s) for s in start_days]
    ends = [starts[i] + max(1, int(horizons[i])) for i in range(n)]
    conc: dict[int, int] = {}
    for i in range(n):
        for d in range(starts[i], ends[i]):
            conc[d] = conc.get(d, 0) + 1
    out = []
    for i in range(n):
        span = ends[i] - starts[i]
        out.append(sum(1.0 / conc[d] for d in range(starts[i], ends[i])) / span)
    return out


def feature_matrix_coverage_report(X: pd.DataFrame) -> dict:
    """Cheap per-feature training diagnostics after build_features().

    build_features() intentionally emits neutral defaults for scoring continuity.
    Training needs a second gate so fully-defaulted or numerically-degenerate columns do
    not become split candidates just because they are present in the schema.
    """
    clean = X.replace([np.inf, -np.inf], np.nan)
    report = {}
    for col in clean.columns:
        s = clean[col]
        report[col] = {
            'non_null_pct': float(s.notna().mean()) if len(s) else 0.0,
            'distinct_values': int(s.nunique(dropna=True)),
            'std': float(s.std(skipna=True)) if s.notna().any() else 0.0,
        }
    return report


RETIRED_SOURCE_RECENT_SESSIONS = 20
RETIRED_SOURCE_MIN_DATE_COVERAGE = 0.90
_NOT_SOURCE_COLUMNS = {'outcome', 'signal_date', 'horizon_days', 'symbol', 'label', 'id'}


def drop_retired_source_features(
    df: pd.DataFrame,
    X: pd.DataFrame,
    *,
    date_col: str = 'signal_date',
    recent_sessions: int = RETIRED_SOURCE_RECENT_SESSIONS,
    min_date_coverage: float = RETIRED_SOURCE_MIN_DATE_COVERAGE,
) -> tuple[pd.DataFrame, dict]:
    """Drop features whose raw source column has stopped being written (train/serve skew).

    drop_untrainable_features() judges the training matrix as a whole, so a feature whose producer
    was retired still looks healthy there: old rows carry real values, new rows get build_features'
    fill default, and every row scored after the retirement sees only that default. pead_score is
    the live case (its nightly job was retired 2026-08-20; ml_ensemble kept pead_score and
    pead_x_event as features). A raw column counts as retired when it was written on at least
    `min_date_coverage` of the sessions in its active span -- a daily producer, unlike quarterly
    event columns that go quiet between results seasons -- and is NULL on every row of the last
    `recent_sessions` sessions. The engineered features that depend on it are found by rebuilding
    with that column blanked; any feature that changes is dropped.
    """
    report: dict = {'retired_sources': {}, 'dropped': []}
    if date_col not in df.columns or len(df) != len(X):
        return X, report
    dates = pd.to_datetime(df[date_col], errors='coerce')
    sessions = np.sort(dates.dropna().unique())
    if len(sessions) < recent_sessions * 2:
        return X, report
    recent = dates >= sessions[-recent_sessions]

    retired = []
    for col in df.columns:
        if col in _NOT_SOURCE_COLUMNS or not pd.api.types.is_numeric_dtype(df[col]):
            continue
        if df.loc[recent, col].notna().any():
            continue
        written = dates[~recent & df[col].notna()]
        if written.empty:
            continue
        span = [d for d in sessions if written.min() <= d <= written.max()]
        if len(span) < 10:
            continue
        coverage = written.nunique() / len(span)
        if coverage >= min_date_coverage:
            retired.append(col)
            report['retired_sources'][col] = {
                'last_written': str(written.max().date()), 'date_coverage': round(float(coverage), 3)}
    if not retired:
        return X, report

    blanked = build_features(df.assign(**{c: np.nan for c in retired}))
    drop = [c for c in X.columns if c in blanked.columns and not np.allclose(
        pd.to_numeric(X[c], errors='coerce').to_numpy(dtype=float),
        pd.to_numeric(blanked[c], errors='coerce').to_numpy(dtype=float), equal_nan=True)]
    report['dropped'] = drop
    return X.drop(columns=drop), report


def drop_untrainable_features(
    X: pd.DataFrame,
    *,
    min_non_null_pct: float = 0.98,
    min_distinct_values: int = 2,
    min_std: float = 1e-12,
    min_remaining_features: int = 10,
) -> tuple[pd.DataFrame, dict]:
    """Drop hollow engineered features for training while preserving score-time defaults."""
    report = feature_matrix_coverage_report(X)
    dropped: dict[str, str] = {}
    for col, stats in report.items():
        if stats['non_null_pct'] < min_non_null_pct:
            dropped[col] = f"non_null_pct={stats['non_null_pct']:.3f}"
        elif stats['distinct_values'] < min_distinct_values:
            dropped[col] = f"distinct_values={stats['distinct_values']}"
        elif abs(stats['std']) <= min_std:
            dropped[col] = f"std={stats['std']:.3g}"

    keep = [c for c in X.columns if c not in dropped]
    if len(keep) < min_remaining_features:
        return X, {
            'enabled': False,
            'reason': f"only {len(keep)} features would remain",
            'dropped': {},
            'kept_count': len(X.columns),
            'original_count': len(X.columns),
            'coverage': report,
        }

    return X[keep].copy(), {
        'enabled': True,
        'dropped': dropped,
        'kept_count': len(keep),
        'original_count': len(X.columns),
        'coverage': report,
    }


def _fit_stack(X: pd.DataFrame, y: pd.Series, spw: float, embargo: int, n_splits: int = 5,
               sample_weight=None, tuned_params: dict | None = None,
               dates: pd.Series | None = None, horizon_days: int | None = None):
    """
    Fit OOF-stacked base models + meta-learner on (X, y), purging `embargo` samples
    between each train/validation fold so overlapping forward-return windows cannot
    leak across the boundary. Returns (fitted_base, meta, oof_auc, oof_acc, importances).
    Assumes X is already sorted chronologically.
    """
    from sklearn.model_selection import TimeSeriesSplit
    from sklearn.base import clone as _sklearn_clone
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import Pipeline
    from sklearn.metrics import roc_auc_score

    sw = np.asarray(sample_weight, dtype=float) if sample_weight is not None else None
    if dates is not None and len(dates) == len(X) and pd.Series(dates).nunique() > 2:
        skf = make_purged_group_time_series_split(
            dates,
            horizon_days=horizon_days if horizon_days is not None else max(1, embargo),
            n_splits=n_splits,
        )
    else:
        effective_embargo = min(embargo, len(X) // 10)
        n_eff = n_splits
        if effective_embargo > 0:
            n_eff = max(2, min(n_splits, len(X) // max(1, effective_embargo + 1) - 1))
        skf = TimeSeriesSplit(n_splits=n_eff, gap=effective_embargo)
    base = _base_models(scale_pos_weight=spw, tuned_params=tuned_params, cv=skf)

    oof     = np.zeros((len(X), len(base)))
    covered = np.zeros(len(X), dtype=bool)
    fitted  = []

    for j, (name, model) in enumerate(base):
        print(f"[Ensemble]   Training base model: {name}...")
        oof_preds = np.zeros(len(X))
        for train_idx, val_idx in skf.split(X, y):
            m_clone = _sklearn_clone(base[j][1].estimator)
            m_clone.fit(X.iloc[train_idx], y.iloc[train_idx],
                        **({'sample_weight': sw[train_idx]} if sw is not None else {}))
            oof_preds[val_idx] = m_clone.predict_proba(X.iloc[val_idx])[:, 1]
            covered[val_idx] = True
        oof[:, j] = oof_preds
        model.fit(X, y, **({'sample_weight': sw} if sw is not None else {}))   # full calibrated fit
        fitted.append((name, model))

    meta = Pipeline([
        ('scaler', StandardScaler()),
        ('lr', LogisticRegression(C=0.5, max_iter=500, random_state=42)),
    ])
    yc = y[covered]
    meta.fit(oof[covered], yc,
             **({'lr__sample_weight': sw[covered]} if sw is not None else {}))
    meta_proba = meta.predict_proba(oof[covered])[:, 1]
    auc = roc_auc_score(yc, meta_proba) if yc.nunique() > 1 else 0.5
    acc = float(((meta_proba > 0.5) == yc).mean())

    imp = None
    try:
        gb_cal = fitted[0][1]  # CalibratedClassifierCV for LGBM
        if hasattr(gb_cal, 'calibrated_classifiers_') and gb_cal.calibrated_classifiers_:
            inner = gb_cal.calibrated_classifiers_[0].estimator
            imp = getattr(inner, 'feature_importances_', None)
    except Exception:
        pass

    return fitted, meta, float(auc), acc, imp


def _compute_holdout_split(X: pd.DataFrame, dates: pd.Series | None, embargo: int,
                            min_samples: int = 30) -> tuple[int, int, int]:
    """Date-based test/val holdout boundary (Finding #18, 2026-07-28 audit fix): the exact
    split train_ensemble() uses to carve out its honest held-out test window, factored out
    so callers that need to know "where does the held-out window start" BEFORE training —
    e.g. tune_hyperparameters, which must never see rows from the later-reported test/val
    period — can compute the identical boundary instead of re-deriving their own and risking
    drift from this function's own logic.

    Returns (tr_end, n_test, n_val). n_test/n_val are 0 when there isn't enough distinct-date
    coverage for a meaningful holdout — in that case tr_end == len(X) (train on everything,
    matching train_ensemble's own no-holdout fallback, where there's no test window to leak
    into anyway).
    """
    MIN_SPLIT_DAYS = 15
    unique_dates = sorted(pd.Series(list(dates)).dropna().unique()) if dates is not None and len(dates) == len(X) else []
    if len(unique_dates) >= (2 * MIN_SPLIT_DAYS + 5):
        n_test_days = max(MIN_SPLIT_DAYS, int(len(unique_dates) * 0.10))
        n_val_days  = max(MIN_SPLIT_DAYS, int(len(unique_dates) * 0.10))
        test_start_date = unique_dates[-n_test_days]
        val_start_date  = unique_dates[-(n_test_days + n_val_days)]
        date_arr = pd.Series(list(dates)).reset_index(drop=True)
        n_test = int((date_arr >= test_start_date).sum())
        n_val  = int(((date_arr >= val_start_date) & (date_arr < test_start_date)).sum())
    else:
        n_test = int(len(X) * 0.10)
        n_val  = int(len(X) * 0.10)
    if n_test >= 10 and n_val >= 10 and (len(X) - n_test - n_val - embargo) >= max(min_samples, 100):
        tr_end = len(X) - n_test - n_val - embargo
    else:
        tr_end, n_test, n_val = len(X), 0, 0
    return tr_end, n_test, n_val


def train_ensemble(X: pd.DataFrame, y: pd.Series, dates: pd.Series | None = None,
                   horizon_days: int = 15, min_samples: int = 30, tuned_params: dict | None = None):
    validate_feature_inputs(X.columns)
    from sklearn.metrics import roc_auc_score, precision_score, recall_score, f1_score

    print(f"[Ensemble] Training on {len(X)} samples  (win_rate={y.mean():.1%})")
    spw = float((y == 0).sum()) / max(1, (y == 1).sum())

    # Embargo in samples ≈ one horizon's worth of rows. Prevents overlapping forward
    # windows leaking across train/val/test boundaries (purged walk-forward).
    embargo = 0
    if dates is not None and dates.nunique() > 1:
        samples_per_day = max(1.0, len(X) / dates.nunique())
        raw_embargo = int(samples_per_day * horizon_days)
        # Cap embargo so TimeSeriesSplit(n_splits=2, gap=embargo) is always feasible:
        # sklearn requires n_splits * (test_size + gap) < n_samples.
        # Use at most len(X)//6 so 2 folds still fit with room for a train set.
        embargo = min(raw_embargo, len(X) // 6, len(X) // 10)

    # Sample weights: López de Prado average uniqueness — down-weight overlapping/crowded
    # label windows (correlated outcomes) so they aren't overcounted as independent. Directly
    # targets the CV-vs-holdout overfit gap. Weights align row-for-row with the sorted X.
    weights = None
    if dates is not None and len(dates) == len(X):
        starts = pd.to_datetime(pd.Series(list(dates)), errors='coerce')
        starts = starts.map(lambda d: d.toordinal() if pd.notna(d) else 0).to_numpy()
        horizons = pd.to_numeric(X['horizon_days'], errors='coerce').fillna(horizon_days).astype(int).to_numpy()
        weights = np.asarray(average_uniqueness(starts, horizons), dtype=float)

    # Regime-balance: the training window can be heavily skewed toward one regime (2026-07
    # data was ~94% SIDEWAYS/HIGH_VOL vs 0% BULL, 2% BEAR — see model_registry notes around
    # id=83). Left alone, BULL/BEAR examples get drowned out and the model overfits to
    # whichever regime dominates the window, which is what widened the cv/test AUC gap
    # starting 2026-07-14. Inverse-frequency weight per encoded regime bucket (REGIME_MAP's
    # 5-value ordinal — since Finding #19's fix, HIGH_VOL/CRASH each get their own bucket
    # here too, no longer silently merged into SIDEWAYS's), applied multiplicatively with the
    # average-uniqueness weight above — these correct different biases (overlapping labels vs
    # regime imbalance), not the same one.
    if 'regime' in X.columns:
        regime_counts = X['regime'].value_counts()
        if len(regime_counts) > 1:
            regime_weight_map = (len(X) / (len(regime_counts) * regime_counts)).to_dict()
            regime_weights = X['regime'].map(regime_weight_map).fillna(1.0).to_numpy()
            # Clip so a near-empty regime bucket doesn't get an extreme, unstable weight.
            regime_weights = np.clip(regime_weights, 0.2, 5.0)
            weights = (weights if weights is not None else np.ones(len(X))) * regime_weights

    # Asymmetric false-breakout penalty: a false positive (predict WIN → actual LOSS) costs
    # more than a false negative (predict LOSS → actual WIN) because capital is deployed and
    # lost vs. merely preserved. Upweight LOSS samples so the model requires stronger evidence
    # before predicting a WIN, reducing false breakouts at the cost of some missed winners.
    # Applied multiplicatively with the two weights above — it corrects a different bias
    # (asymmetric misclassification cost), not overlapping labels or regime imbalance.
    try:
        from asymmetric_loss import compute_asymmetric_weights_with_neutral
        asym_weights = compute_asymmetric_weights_with_neutral(
            y,
            false_breakout_penalty=2.0,
            neutral_weight=0.5,
            positive_label=1,
            neutral_label=0,
        )
        weights = (weights if weights is not None else np.ones(len(X))) * asym_weights
    except Exception:
        pass  # asymmetric loss is optional; training continues without it

    X, feature_filter_report = drop_untrainable_features(X)
    dropped_count = len(feature_filter_report.get('dropped', {}))
    if dropped_count:
        print(f"[Ensemble]   Dropped {dropped_count} untrainable/constant features "
              f"({feature_filter_report['kept_count']}/{feature_filter_report['original_count']} kept).")

    # ── Honest held-out test: last 10% for reporting, prior 10% for threshold selection ──
    # Threshold is found on a dedicated val split (rows [tr_end : tr_end+n_val]), NOT the
    # test set. This keeps F1/Recall metrics unbiased on the held-out test window.
    # NOTE: threshold is found on a separate val split; F1/Recall metrics are honest.
    #
    # n_test/n_val are ROW counts fed to positional slicing below — but sized from unique
    # TRADING DAYS, not raw row percentage. Cross-sectional data (many symbols/day) means a
    # blind "last 10% of rows" split can collapse to almost no calendar coverage whenever
    # row density varies across dates (confirmed live: a 10%-of-rows split landed on exactly
    # 2 trading days out of ~40 in the full history, immediately after a multi-week gap in
    # resolved outcomes — that measures single-day/regime noise, not true held-out
    # generalization, and produced a held-out AUC ~0.20 below the CV/OOF estimate on the very
    # same model). Falls back to the old row-based heuristic when there aren't enough
    # distinct dates to form a meaningful date-based split.
    test = {'auc': None, 'precision': None, 'recall': None, 'f1': None, 'n': 0}
    tr_end, n_test, n_val = _compute_holdout_split(X, dates, embargo, min_samples)
    if n_test >= 10 and n_val >= 10:
        train_dates = dates.iloc[:tr_end] if dates is not None and len(dates) == len(X) else None
        fb, mt, _, _, _ = _fit_stack(X.iloc[:tr_end], y.iloc[:tr_end], spw, embargo,
                                     sample_weight=(weights[:tr_end] if weights is not None else None),
                                     tuned_params=tuned_params,
                                     dates=train_dates,
                                     horizon_days=horizon_days)
        # Threshold selection on val split (not reused for reporting)
        X_val, y_val = X.iloc[tr_end : tr_end + n_val], y.iloc[tr_end : tr_end + n_val]
        val_proba = mt.predict_proba(
            np.column_stack([m.predict_proba(X_val)[:, 1] for _, m in fb])
        )[:, 1]
        best_t = 0.5
        if y_val.nunique() > 1:
            from sklearn.metrics import f1_score as f1_fn
            thresholds = np.arange(0.25, 0.70, 0.01)
            best_f1 = 0.0
            for t in thresholds:
                p = (val_proba >= t).astype(int)
                f = f1_fn(y_val, p, zero_division=0)
                if f > best_f1:
                    best_f1, best_t = f, t
        # Report metrics on the held-out test set using the val-derived threshold
        X_te, y_te = X.iloc[len(X) - n_test:], y.iloc[len(X) - n_test:]
        te_proba = mt.predict_proba(
            np.column_stack([m.predict_proba(X_te)[:, 1] for _, m in fb])
        )[:, 1]
        if y_te.nunique() > 1:
            te_pred = (te_proba >= best_t).astype(int)
            test = {
                'auc':               float(roc_auc_score(y_te, te_proba)),
                'precision':         float(precision_score(y_te, te_pred, zero_division=0)),
                'recall':            float(recall_score(y_te, te_pred, zero_division=0)),
                'f1':                float(f1_score(y_te, te_pred, zero_division=0)),
                'n':                 int(n_test),
                'optimal_threshold': float(best_t),
            }
            te_days = dates.iloc[len(X) - n_test:].nunique() if dates is not None else '?'
            print(f"[Ensemble]   HELD-OUT TEST (last {n_test} rows / {te_days} trading days, "
                  f"threshold from val {n_val}, embargo={embargo}): "
                  f"AUC={test['auc']:.4f} P={test['precision']:.3f} "
                  f"R={test['recall']:.3f} F1={test['f1']:.3f} "
                  f"threshold={best_t:.2f} (val-derived, unbiased)")
    else:
        print(f"[Ensemble]   Insufficient data for a held-out test (n={len(X)}); reporting CV only.")

    # ── Production model: refit on ALL data; CV metric is the purged-OOF AUC ──
    # After a tuned run by hand cv_auc is flattered: tuning saw most of these rows, and the promotion gate
    # compares cv_auc. So the weekly job does not tune (AF-20261230-33).
    fitted, meta, auc, acc, imp = _fit_stack(
        X, y, spw, embargo, sample_weight=weights, tuned_params=tuned_params, dates=dates, horizon_days=horizon_days
    )
    print(f"[Ensemble]   Stacking purged-OOF AUC={auc:.4f}  Accuracy={acc:.4f}  (embargo={embargo})")

    return {
        'base_models':        fitted,
        'meta':               meta,
        'feature_names':      list(X.columns),
        'feature_importances': imp.tolist() if imp is not None else None,
        'cv_auc':             float(auc),
        'cv_accuracy':        acc,
        'test_auc':           test['auc'],
        'test_precision':     test['precision'],
        'test_recall':        test['recall'],
        'test_f1':            test['f1'],
        'test_samples':       test['n'],
        'optimal_threshold':  test.get('optimal_threshold', 0.45),
        'embargo':            embargo,
        'n_samples':          len(X),
        'feature_filter':     feature_filter_report,
        # was naive datetime.datetime.now().isoformat() -- on this box (local clock IST) that
        # silently stored wall-clock IST into model_registry.trained_at (TIMESTAMPTZ, session
        # TimeZone=UTC), ~5.5h ahead of true UTC. See db_compat.now_utc_iso().
        'trained_at':         now_utc_iso(),
    }


def _align_model_features(X: pd.DataFrame, feature_names) -> pd.DataFrame:
    names = list(feature_names)
    validate_feature_inputs(names)
    if len(set(names)) != len(names) or not X.columns.is_unique:
        raise ValueError("Duplicate model inputs")
    missing = sorted(set(names) - set(X.columns))
    if missing:
        raise ValueError(f"Missing model inputs: {missing}; rebuild/replay the model contract, not zero-fill")
    return X.loc[:, names].astype(np.float32)


def predict_proba_ensemble(ensemble: dict, X: pd.DataFrame) -> np.ndarray:
    if "feature_names" in ensemble:
        X = _align_model_features(X, ensemble["feature_names"])
    else:
        validate_feature_inputs(X.columns)
    base_probs = np.column_stack([
        m.predict_proba(X)[:, 1] for _, m in ensemble['base_models']
    ])
    return ensemble['meta'].predict_proba(base_probs)[:, 1]


# ── Model Registry ────────────────────────────────────────────────────────────

def register_model(conn: ConnWrapper, ensemble: dict, activate: bool = True,
                   model_path: str | None = None, notes: str | None = None) -> int:
    version = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    top_feats = []
    if ensemble.get('feature_importances') and ensemble.get('feature_names'):
        pairs = sorted(
            zip(ensemble['feature_names'], ensemble['feature_importances']),
            key=lambda x: -x[1],
        )[:15]
        top_feats = [{'feature': f, 'importance': round(i, 6)} for f, i in pairs]

    cur = conn.cursor()
    if activate:
        cur.execute("""
            UPDATE model_registry SET is_active = 0
            WHERE model_name = 'ensemble' AND is_active = 1
        """)
    cur.execute("""
        INSERT INTO model_registry
            (model_name, model_version, model_type, trained_at,
             training_samples, cv_roc_auc, cv_accuracy,
             test_roc_auc, precision_score, recall_score, f1_score,
             feature_count, top_features_json, model_path, is_active, horizon_days, notes)
        VALUES ('ensemble', ?, 'Stacking Ensemble', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 15, ?)
        RETURNING id
    """, (
        version,
        ensemble['trained_at'],
        ensemble['n_samples'],
        ensemble['cv_auc'],
        ensemble['cv_accuracy'],
        ensemble.get('test_auc'),
        ensemble.get('test_precision'),
        ensemble.get('test_recall'),
        ensemble.get('test_f1'),
        len(ensemble['feature_names']),
        json.dumps(top_feats),
        model_path or ENSEMBLE_PATH,
        1 if activate else 0,
        notes or f"label={ensemble.get('label', 'horizon')}",
    ))
    model_id = cur.fetchone()[0]

    # Feature importance log
    if top_feats:
        for rank, ft in enumerate(top_feats, 1):
            cur.execute("""
                INSERT INTO feature_importance_log (model_id, model_name, computed_at, feature_name, importance, rank_position)
                VALUES (?, 'ensemble', ?, ?, ?, ?)
            """, (model_id, ensemble['trained_at'], ft['feature'], ft['importance'], rank))

    conn.commit()
    print(f"[Ensemble] Registered as model_id={model_id} version={version}")
    return model_id


# ── Saving / Loading ──────────────────────────────────────────────────────────

def save_ensemble(ensemble: dict):
    os.makedirs(MODELS_DIR, exist_ok=True)
    with open(ENSEMBLE_PATH, 'wb') as f:
        pickle.dump(ensemble, f, protocol=pickle.HIGHEST_PROTOCOL)
    print(f"[Ensemble] Saved to {ENSEMBLE_PATH}")


# A candidate stuck behind a stale baseline forever (e.g. the baseline's CV AUC was inflated by
# a leak that's since been fixed, so nothing can ever clear PROMOTION_MARGIN over it again) gets
# auto-adopted once the baseline has gone unbeaten this long. This is a safety valve, not a
# relaxation of the bar itself — it only fires after sustained, repeated rejection. Thresholds
# and the age/rejection-count math now live in model_promotion.py (2026-08-06) -- cs_ranker.py
# and confluence_ml_engine.py had no equivalent safety valve at all, which is exactly how the
# same "baseline predates a leak fix, nothing can ever beat it again" deadlock recurred for them
# with no way to self-heal; see that module's staleness_override_applies() docstring.
STALENESS_MAX_DAYS = DEFAULT_STALENESS_MAX_DAYS
STALENESS_MAX_REJECTIONS = DEFAULT_STALENESS_MAX_REJECTIONS
# A candidate's true held-out AUC is allowed to sit below baseline's by at most this much even
# if its CV AUC clears the promotion bar — protects against promoting a model whose CV score
# looks fine but that doesn't actually generalize (the cv/test gap seen 2026-07-14 onward).
TEST_AUC_TOLERANCE = 0.03


def _active_baseline(conn: ConnWrapper) -> dict | None:
    """id/cv_roc_auc/test_roc_auc/trained_at of the currently active ensemble, or None."""
    try:
        row = conn.execute(
            "SELECT id, cv_roc_auc, test_roc_auc, trained_at, notes FROM model_registry "
            "WHERE model_name = 'ensemble' AND is_active = 1 ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if not row:
            return None
        # The label is recorded only in the free-text notes ("label=triple_barrier; ..."), so it
        # has to be parsed back out. Rows predating label tracking are all horizon-label runs.
        m = re.search(r'label=([A-Za-z_]+)', row[4] or '')
        return {
            'id': row[0],
            'cv_auc': float(row[1]) if row[1] is not None else None,
            'test_auc': float(row[2]) if row[2] is not None else None,
            'trained_at': row[3],
            'label': m.group(1) if m else 'horizon',
        }
    except Exception:
        conn.rollback()
        return None


def promote_or_register(conn: ConnWrapper, ensemble: dict) -> int:
    """Gate activation behind a promotion bar so a retrain can't silently replace a good live
    model with a worse one (the ensemble.pkl auto-activate incident). The new model must beat the
    active model's purged-OOF CV AUC by >= PROMOTION_MARGIN AND not regress true held-out
    (test_roc_auc) by more than TEST_AUC_TOLERANCE. On promotion the current live pkl is backed up
    (timestamped) before being overwritten; a rejected model is written to CANDIDATE_PATH and
    registered inactive so the run stays auditable and the candidate is inspectable. With no active
    baseline (first train) the model is promoted to bootstrap scoring.

    STALENESS OVERRIDE: if the active baseline has gone unbeaten for >= STALENESS_MAX_DAYS across
    >= STALENESS_MAX_REJECTIONS rejected candidates, the current candidate is promoted anyway even
    though it didn't clear the bar. This exists because a baseline's CV AUC can become permanently
    unreproducible (e.g. it was trained before a data leak was fixed) — without this, every future
    retrain rejects forever and the registry looks like accuracy is "stuck", when actually nothing
    can ever beat a number that was never real. See model_registry id=26 (cv_auc=0.7570, promoted
    2026-07-03, 19+ consecutive rejections through 2026-07-16 after the shareholding/fundamentals
    leak fix dropped the honest ceiling to ~0.70-0.73)."""
    new_cv_auc = float(ensemble.get('cv_auc') or 0.0)
    new_test_auc = ensemble.get('test_auc')
    new_label = ensemble.get('label', 'horizon')
    baseline = _active_baseline(conn)

    # Two ways a baseline's CV AUC stops being evidence about anything. Both are checked BEFORE
    # the CV comparison decides, because in both cases the comparison itself is the bug:
    #
    #  (a) The baseline was trained on a DIFFERENT label. CV AUC is only comparable within one
    #      target -- the triple-barrier label is a genuinely harder question than the horizon
    #      label (real vol-scaled barriers and a cost band, ~36% base rate, vs. an MFE-flavoured
    #      WIN/LOSS at ~88%), so its honest ceiling is lower. Gating a triple_barrier candidate
    #      on a horizon baseline's number rejects it forever by construction, not on merit.
    #  (b) The baseline's LIVE edge, graded against realized forward returns, is no better than
    #      chance. Then its CV number measures overfit, not skill, and defending the incumbent
    #      with it is exactly backwards. See live_edge_is_unproven() in model_promotion.py.
    label_changed = baseline is not None and baseline['label'] != new_label
    baseline_leaked = baseline is not None and trained_on_leaked_data('ensemble', baseline['trained_at'])
    edge = live_edge_verdict(conn, LIVE_EDGE_TABLE, LIVE_EDGE_COLUMN)
    edge_unproven, edge_reason = live_edge_is_unproven(edge)

    # A candidate whose own CV AUC is NaN must never ride either override into production: with
    # the CV comparison bypassed there is nothing else left to catch it, and `float(nan or 0.0)`
    # is NaN, not 0.0 (NaN is truthy -- this codebase's own recurring `float(x or 0)` trap).
    candidate_scored = math.isfinite(new_cv_auc)
    baseline_untrustworthy = (label_changed or edge_unproven) and candidate_scored

    clears_cv_bar = clears_promotion_bar(new_cv_auc, baseline['cv_auc'] if baseline else None, PROMOTION_MARGIN)
    # Only enforce the test-AUC gate when both sides have a real reading to compare.
    clears_test_gate = (
        baseline is None or baseline['test_auc'] is None or new_test_auc is None
        or float(new_test_auc) >= baseline['test_auc'] - TEST_AUC_TOLERANCE
    )
    clears_bar = clears_cv_bar and clears_test_gate

    staleness_override = False
    age_days = 0.0
    rejections = 0
    if baseline is not None and not clears_bar:
        rejections = rejections_since(conn, 'ensemble', baseline['id'])
        staleness_override, age_days = staleness_override_applies(
            baseline['trained_at'], rejections, STALENESS_MAX_DAYS, STALENESS_MAX_REJECTIONS)

    # REALIZED edge decides, not self-reported CV. The incumbent once held the best cv_roc_auc
    # of all 59 candidates (0.7664) while grading 0.493-0.535 against realized forward returns;
    # a gate reading only the candidate's own number cannot see that, and the better the overfit
    # the harder it defends it. clears_cv_bar/clears_test_gate remain NECESSARY (a candidate must
    # not be worse) but are no longer SUFFICIENT. See model_promotion.promotion_decision.
    decision = promotion_decision(
        candidate_cv=new_cv_auc,
        baseline_cv=baseline['cv_auc'] if baseline else None,
        clears_cv_bar=clears_cv_bar,
        clears_test_gate=clears_test_gate,
        label_changed=label_changed,
        edge=edge,
        staleness_override=staleness_override,
        has_baseline=baseline is not None,
        baseline_leaked=baseline_leaked,
    )
    if not decision.promote:
        try:
            with open(CANDIDATE_PATH, 'wb') as f:
                pickle.dump(ensemble, f, protocol=pickle.HIGHEST_PROTOCOL)
        except Exception as e:
            print(f"[Ensemble] Could not save candidate: {e}", file=sys.stderr)
        reasons = [decision.reason]
        if not clears_cv_bar and baseline is not None:
            reasons.append(f"cv_auc={new_cv_auc:.4f} < active {baseline['cv_auc']:.4f}+{PROMOTION_MARGIN}")
        if not clears_test_gate and baseline is not None:
            reasons.append(f"test_auc={new_test_auc} < active {baseline['test_auc']:.4f}-{TEST_AUC_TOLERANCE}")
        note = (f"label={new_label}; REJECTED " + "; ".join(reasons) +
                f" (baseline stale {age_days:.1f}d, {rejections} rejections so far; "
                f"baseline live edge: {edge_reason})")
        mid = register_model(conn, ensemble, activate=False, model_path=CANDIDATE_PATH, notes=note)
        print(f"[Ensemble] NOT promoted: {'; '.join(reasons)}. Live model kept; candidate at "
              f"{CANDIDATE_PATH}, registered inactive id={mid}.")
        return mid

    if os.path.exists(ENSEMBLE_PATH):
        backup = f"{ENSEMBLE_PATH}.{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.bak"
        try:
            shutil.copy2(ENSEMBLE_PATH, backup)
            print(f"[Ensemble] Backed up current model to {backup}")
        except Exception as e:
            print(f"[Ensemble] Backup failed (continuing): {e}", file=sys.stderr)
    save_ensemble(ensemble)
    if baseline is None:
        reason = "bootstrap (no active baseline)"
    elif baseline_leaked:
        reason = (f"LEAKED BASELINE — id={baseline['id']} was trained on data from after the signal "
                   f"date, so its cv_auc={baseline['cv_auc']} is not a bar; adopting candidate "
                   f"cv_auc={new_cv_auc:.4f}")
    elif label_changed and baseline_untrustworthy:
        reason = (f"LABEL CHANGED — baseline id={baseline['id']} was trained on "
                   f"label={baseline['label']}, candidate on label={new_label}; CV AUCs are not "
                   f"comparable across targets, so the CV bar is not applied "
                   f"(candidate cv_auc={new_cv_auc:.4f})")
    elif edge_unproven and baseline_untrustworthy:
        reason = (f"LIVE EDGE OVERRIDE — baseline id={baseline['id']} cv_auc="
                   f"{baseline['cv_auc']:.4f} is not defensible: {edge_reason}; adopting "
                   f"candidate cv_auc={new_cv_auc:.4f}")
    elif staleness_override:
        reason = (f"STALENESS OVERRIDE — baseline id={baseline['id']} unbeaten {age_days:.1f}d "
                   f"across {rejections} rejections; adopting best-available candidate "
                   f"cv_auc={new_cv_auc:.4f} (baseline {baseline['cv_auc']:.4f})")
    else:
        reason = f"cv_auc {new_cv_auc:.4f} >= active {baseline['cv_auc']:.4f}+{PROMOTION_MARGIN}"
    print(f"[Ensemble] Promoted: {reason}")
    return register_model(conn, ensemble, activate=True,
                          notes=f"label={new_label}; PROMOTED {reason}")


_ENSEMBLE_CACHE: dict | None = None
_ENSEMBLE_MTIME: float = 0.0


def load_ensemble() -> dict | None:
    global _ENSEMBLE_CACHE, _ENSEMBLE_MTIME
    if not os.path.exists(ENSEMBLE_PATH):
        _ENSEMBLE_CACHE = None
        _ENSEMBLE_MTIME = 0.0
        return None
    mtime = os.path.getmtime(ENSEMBLE_PATH)
    if _ENSEMBLE_CACHE is not None and mtime == _ENSEMBLE_MTIME:
        return _ENSEMBLE_CACHE
    with open(ENSEMBLE_PATH, 'rb') as f:
        _ENSEMBLE_CACHE = pickle.load(f)
    _ENSEMBLE_MTIME = mtime
    return _ENSEMBLE_CACHE


# ── Regime Detection + Conditional Scoring ───────────────────────────────────

def _get_current_regime(con) -> str:
    """Read current market regime from app_settings or derive from macro data."""
    # Try app_settings first (written by technical-signals scan pipeline)
    try:
        row = con.execute(
            "SELECT value FROM app_settings WHERE key = 'current_regime'"
        ).fetchone()
        if row:
            return row[0]  # 'BULL', 'BEAR', or 'SIDEWAYS'
    except Exception as _e:
        print(f"[ml_ensemble] app_settings current_regime read failed: {type(_e).__name__}: {_e}", file=sys.stderr)
    # Also accept the existing key name used by regime_threshold()
    try:
        row = con.execute(
            "SELECT value FROM app_settings WHERE key = 'current_nifty_regime'"
        ).fetchone()
        if row and row[0] in ('BULL', 'BEAR', 'SIDEWAYS'):
            return row[0]
    except Exception as _e:
        print(f"[ml_ensemble] app_settings current_nifty_regime read failed: {type(_e).__name__}: {_e}", file=sys.stderr)
    # Fallback: derive from recent GIFT Nifty + India VIX
    try:
        row = con.execute("""
            SELECT
                MAX(CASE WHEN symbol='GIFT_NIFTY_CHG_PCT' THEN close END) AS gift,
                MAX(CASE WHEN symbol='INDIA_VIX'          THEN close END) AS vix
            FROM macro_asset_prices
            WHERE date >= date('now', '-5 days')
        """).fetchone()
        if row and row[0] is not None:
            gift = float(row[0]) if row[0] is not None else 0.0
            vix  = float(row[1]) if row[1] is not None else 15.0
            if gift > 0.3 and vix < 15:
                return 'BULL'
            elif gift < -0.5 or vix > 25:
                return 'BEAR'
    except Exception as _e:
        print(f"[ml_ensemble] macro regime fallback read failed, defaulting to SIDEWAYS: {type(_e).__name__}: {_e}", file=sys.stderr)
    return 'SIDEWAYS'


def _apply_regime_adjustment(df_scores: pd.DataFrame, regime: str) -> pd.DataFrame:
    """Adjust win_probability based on market regime.

    The base ensemble was trained on all-regime data. This layer applies a
    calibrated multiplier post-hoc to reflect regime-specific signal success rates:
      BULL    — boost high-conviction signals with RS + FII confirmation
      BEAR    — dampen weak signals; require higher baseline confidence
      SIDEWAYS — no adjustment (ensemble probabilities used as-is)
    win_probability is capped at 0.95 to preserve gatekeeping integrity.
    """
    if regime == 'BULL':
        # In bull markets momentum and breakout signals perform better when
        # supported by sector RS leadership and FII buying flow.
        bull_mask = (
            (df_scores.get('rs_vs_sector_21d', pd.Series(0.0, index=df_scores.index)) > 0.05) &
            (df_scores.get('fii_buying',        pd.Series(0.0, index=df_scores.index)) > 0.5)
        )
        df_scores.loc[bull_mask, 'win_probability'] = (
            df_scores.loc[bull_mask, 'win_probability'] * 1.08
        ).clip(upper=0.95)
    elif regime == 'BEAR':
        # In bear markets require higher confidence; dampen weak signals harder.
        df_scores['win_probability'] = df_scores['win_probability'].apply(
            lambda p: p * 0.85 if p < 0.55 else p * 0.95
        )
    # SIDEWAYS: no adjustment
    return df_scores


# ── Score Pending Signals ─────────────────────────────────────────────────────

def score_pending(conn: ConnWrapper, ensemble: dict) -> int:
    df = load_pending_signals()
    if df.empty:
        print("[Ensemble] No pending signals to score.")
        return 0

    print(f"[Ensemble] Scoring {len(df)} pending signals...")
    X = build_features(df)

    X = _align_model_features(X, ensemble['feature_names'])

    probs = predict_proba_ensemble(ensemble, X)
    threshold = ensemble.get('optimal_threshold', 0.45)
    print(f"[Ensemble] Using optimal_threshold={threshold:.2f} for win_probability gate.")

    # ── Regime-conditional probability adjustment ──────────────────────────────
    regime = _get_current_regime(conn)
    df_scores = pd.DataFrame({
        'win_probability':  probs,
        'rs_vs_sector_21d': X.get('rs_vs_sector_21d', pd.Series(0.0, index=X.index)).values,
        'fii_buying':       X.get('fii_buying',        pd.Series(0.0, index=X.index)).values,
        'date':             df['signal_date'].values,
    }, index=X.index)
    df_scores = _apply_regime_adjustment(df_scores, regime)

    # ── Cross-sectional rank-scaling per day ──
    # Apply a gentle boost/penalty of up to +/- 7.5% based on cross-sectional rank.
    # Uses groupby.rank/transform directly (not groupby.apply) — apply() on a func that
    # returns a per-group Series is ambiguous when the groupby has exactly one group (e.g.
    # all pending signals share one signal_date, the common case), and can come back as a
    # DataFrame instead of an index-aligned Series, breaking the single-column assignment.
    grp = df_scores.groupby('date')['win_probability']
    ranks = grp.rank(pct=True)
    median_prob = grp.transform('median')
    group_size = grp.transform('size')
    df_scores['win_probability'] = np.where(
        group_size <= 1,
        df_scores['win_probability'],
        median_prob + (ranks - 0.5) * 0.15,
    )
    probs = df_scores['win_probability'].clip(0, 0.95).values
    print(f"[Ensemble] Regime={regime}; regime-conditional and cross-sectional rank scaling applied.")

    cur = conn.cursor()
    # Write NULL (not NaN) for any non-finite probability: Postgres stores float('nan')
    # as a value that passes IS NOT NULL, which then crashes calibration's roc_auc/isotonic
    # and silently corrupts the ranker's bet_size_from_probability. NULL is the honest
    # "unscored" marker every downstream reader already handles.
    # win_probability_scored_at stamps THIS column's write time (migration 1787050000000).
    # technical_signals.updated_at moves whenever any of ~300 columns changes and ~15 enrichment
    # jobs touch these rows daily, so it is a row-level upper bound that cannot establish when
    # win_probability specifically landed -- the only fact that decides whether the value was
    # knowable at a given entry time. Its absence is what let the 2026-08-15 grading read as a
    # genuine forward edge (IC +0.0364, t=+2.58) when this scorer only runs weekly, and the
    # result had to be retracted. CURRENT_TIMESTAMP, not now(): valid on both dialects.
    cur.executemany(
        "UPDATE technical_signals SET win_probability = ?, win_probability_scored_at = CURRENT_TIMESTAMP "
        "WHERE symbol = ? AND date = ?",
        [(round(float(prob), 4) if np.isfinite(prob) else None, row['symbol'], row['signal_date'])
         for (_, row), prob in zip(df.iterrows(), probs)],
    )
    updated = len(df)
    conn.commit()

    # Propagate win_probability to active recommendation_log entries + apply regime-adaptive gate
    _propagate_and_gate_recommendation_log(conn)

    return updated


def _row_threshold(regime, default_threshold: float) -> float:
    """Per-row regime-adaptive threshold: use the row's OWN stamped nifty_regime (the regime
    that was active when this recommendation was created), not just today's current regime
    applied uniformly to every ACTIVE row regardless of age. A row created during BEAR
    (threshold 0.36) was previously judged against whatever regime happens to be current today
    (e.g. BULL, threshold 0.40) once that changed -- a temporal mismatch, not a deliberate
    design choice. _REGIME_THRESHOLDS is keyed on the same 3-class taxonomy (BULL/SIDEWAYS/BEAR)
    recommendation_log.nifty_regime already stores, so a direct lookup is correct here with no
    HIGH_VOL/CRASH collapsing needed -- those values never appear in this column."""
    if regime is None:
        return default_threshold
    return _REGIME_THRESHOLDS.get(regime, default_threshold)


def _propagate_and_gate_recommendation_log(conn: ConnWrapper) -> None:
    """Propagate the latest win_probability from technical_signals onto active
    recommendation_log rows (preferring calibrated_win_probability -- the raw stacking output
    is known to be overconfident/non-monotonic, see ml_calibration.py), then expire rows whose
    probability falls below the regime-adaptive threshold -- each row judged against the
    threshold for the regime it was actually created in (see _row_threshold), falling back to
    today's current regime only for rows with no stamped nifty_regime.

    When app_settings.edge_adjustment_enabled='true', the gate additionally abstains (falls back
    to the same date-only cutoff rule NULL-probability rows already use) in regimes with no
    proven live discrimination for win_probability, instead of gating on a probability that
    carries no information there. See ml_calibration.regime_edge_weight. Defaults OFF."""
    cols = _table_columns(conn, 'recommendation_log')
    if 'win_probability' not in cols:
        return
    conn.execute("""
        UPDATE recommendation_log
        SET win_probability = (
            SELECT COALESCE(ts.calibrated_win_probability, ts.win_probability)
            FROM technical_signals ts
            WHERE ts.symbol = recommendation_log.symbol
              -- ts.date is a native DATE (2026-08-25 migration); recommendation_log.signal_date
              -- is TEXT -- compare like-for-like or PG raises "operator does not exist: date = text",
              -- which surfaces as the /api/score-pending HTTP 500.
              AND recommendation_log.signal_date = ts.date
            LIMIT 1
        )
        WHERE source = 'technical_scan'
          AND status = 'ACTIVE'
          AND date(signal_date) >= date('now', '-14 days')
    """)
    conn.commit()  # the gates below commit only when they expire a row
    default_threshold = regime_threshold(conn)   # fallback for rows with no stamped nifty_regime
    # trading-day-exempt: not a lookback -- this is an AGE THRESHOLD passed to the expiry
    # gates, used as `if signal_date < cutoff_date: expire`. An empty trading day just means
    # marginally fewer recommendation_log rows expire this run, self-correcting the next.
    cutoff_date = (datetime.date.today() - datetime.timedelta(days=2)).isoformat()

    from ml_calibration import is_edge_adjustment_enabled
    if is_edge_adjustment_enabled(conn):
        n = _apply_regime_expiry_gate(conn, default_threshold, cutoff_date)
        print(f"[Ensemble] regime-aware win_probability gate applied (per-signal regime "
              f"threshold, default {default_threshold:.2f}); {n} rows expired (edge-adjusted).")
    else:
        n = _apply_plain_expiry_gate(conn, default_threshold, cutoff_date)
        print(f"[Ensemble] win_probability gate applied (per-signal regime threshold, default "
              f"{default_threshold:.2f}); {n} rows expired; NULL signals older than 2 days "
              f"also expired.")


def _apply_plain_expiry_gate(conn: ConnWrapper, default_threshold: float, cutoff_date: str) -> int:
    """Legacy (non-edge-adjusted) expiry gate, using each row's OWN stamped nifty_regime for its
    threshold (see _row_threshold) instead of a single current-regime threshold applied to every
    row. Returns rows expired."""
    rows = conn.execute("""
        SELECT id, signal_date, win_probability, nifty_regime FROM recommendation_log
        WHERE status = 'ACTIVE' AND source = 'technical_scan'
    """).fetchall()
    expire_ids = []
    for r in rows:
        wp = r['win_probability']
        if wp is None:
            if str(r['signal_date']) < cutoff_date:
                expire_ids.append(r['id'])
            continue
        threshold = _row_threshold(r['nifty_regime'], default_threshold)
        if float(wp) < threshold:
            expire_ids.append(r['id'])
    if expire_ids:
        conn.executemany("UPDATE recommendation_log SET status='EXPIRED' WHERE id=?",
                          [(i,) for i in expire_ids])
        conn.commit()
    return len(expire_ids)


def _apply_regime_expiry_gate(conn: ConnWrapper, default_threshold: float, cutoff_date: str) -> int:
    """Per-row expiry gate that abstains (routes to the date-cutoff fallback already used for
    NULL win_probability) in regimes with no proven live edge for win_probability, instead of
    gating on a probability that has been shrunk toward noise there. Also uses each row's OWN
    stamped nifty_regime for its threshold (see _row_threshold). Returns rows expired."""
    from ml_calibration import regime_edge_weight, load_regime_edge_status
    edge_status = load_regime_edge_status(conn)
    rows = conn.execute("""
        SELECT id, signal_date, win_probability, nifty_regime FROM recommendation_log
        WHERE status = 'ACTIVE' AND source = 'technical_scan'
    """).fetchall()
    expire_ids = []
    for r in rows:
        wp = r['win_probability']
        if wp is None:
            if str(r['signal_date']) < cutoff_date:
                expire_ids.append(r['id'])
            continue
        threshold = _row_threshold(r['nifty_regime'], default_threshold)
        w = regime_edge_weight(r['nifty_regime'], edge_status)
        if w <= 0.0:
            # No live discriminative edge in this regime -- acting on wp here is worse than not
            # acting. Fall back to the same date-only rule NULL rows already use.
            if str(r['signal_date']) < cutoff_date:
                expire_ids.append(r['id'])
        else:
            adj = 0.5 + w * (float(wp) - 0.5)
            if adj < threshold:
                expire_ids.append(r['id'])
    if expire_ids:
        conn.executemany("UPDATE recommendation_log SET status='EXPIRED' WHERE id=?",
                          [(i,) for i in expire_ids])
        conn.commit()
    return len(expire_ids)


# ── Drift detection ───────────────────────────────────────────────────────────

def check_drift(conn: ConnWrapper, auc_drop_threshold: float = 0.04,
                window_days: int = 30) -> bool:
    """Return True (and log a warning) when recent live accuracy has drifted
    more than `auc_drop_threshold` below the trained CV AUC.

    Uses signal_outcomes resolved in the last `window_days` days as a proxy for
    live performance: fraction of WIN outcomes among resolved signals ≈ precision.
    Compares against the active model's cv_roc_auc from model_registry.
    """
    row = conn.execute("""
        SELECT cv_roc_auc FROM model_registry
        WHERE model_name = 'ensemble' AND is_active = 1
        ORDER BY trained_at DESC LIMIT 1
    """).fetchone()
    if not row:
        return False
    trained_auc = float(row[0])

    # signal_source='technical' (2026-08): the ensemble is trained only on technical-sourced
    # rows (see load_training_data's label_where) -- comparing against a pooled win-rate across
    # both sources would produce a spurious drift signal, not a real one.
    live = conn.execute(f"""
        SELECT
            COUNT(*) as total,
            SUM(CASE WHEN outcome = 'WIN' THEN 1 ELSE 0 END) as wins
        FROM signal_outcomes
        WHERE computed_at >= date('now', '-{window_days} days')
          AND outcome IN ('WIN', 'LOSS', 'STOP_LOSS')
          AND signal_source = 'technical'
    """).fetchone()

    if not live or not live[0] or live[0] < 20:
        return False  # too few resolved signals to judge

    live_win_rate = float(live[1]) / float(live[0])
    # Calibrated AUC ≈ 0.5 + 0.5*precision at our operating point; a 4pt AUC
    # drop is roughly a 4pt win-rate drop at this calibration.
    estimated_auc = 0.5 + 0.5 * live_win_rate
    drift = trained_auc - estimated_auc

    if drift >= auc_drop_threshold:
        print(
            f"[Ensemble] DRIFT DETECTED: trained_auc={trained_auc:.3f} "
            f"live_est_auc={estimated_auc:.3f} (drop={drift:.3f} over {window_days}d, "
            f"n={live[0]}). Triggering retrain."
        )
        return True

    print(f"[Ensemble] Drift check OK: trained={trained_auc:.3f} live_est={estimated_auc:.3f} "
          f"(n={live[0]}, window={window_days}d)")
    return False


# ── Main ──────────────────────────────────────────────────────────────────────

def run(do_train: bool = True, do_score: bool = True,
        retrain_full: bool = False, min_samples: int = 30,
        label: str = 'triple_barrier', do_tune: bool = False, dry_run: bool = False):
    try:
        from lightgbm import LGBMClassifier  # noqa: F401 — verify dependency at startup
    except ImportError:
        print("[Ensemble] lightgbm not installed. Run: pip install lightgbm", file=sys.stderr)
        sys.exit(1)

    conn = connect()
    try:
        # Ensure optional tables exist so LEFT JOINs don't fail
        for ddl in [
            """CREATE TABLE IF NOT EXISTS mc_sector_earnings (
                sector_name TEXT PRIMARY KEY,
                market_np_yoy DOUBLE PRECISION,
                earnings_breadth DOUBLE PRECISION,
                updated_at TEXT
            )""",
            """CREATE TABLE IF NOT EXISTS feature_store (
                symbol TEXT, date DATE, timeframe TEXT,
                PRIMARY KEY (symbol, date, timeframe)
            )""",
            """CREATE TABLE IF NOT EXISTS market_regimes (
                date TEXT PRIMARY KEY, regime TEXT, regime_prob DOUBLE PRECISION,
                backfilled BOOLEAN NOT NULL DEFAULT FALSE
            )""",
            """CREATE TABLE IF NOT EXISTS historical_fno_sentiment (
                symbol TEXT, date TEXT, PRIMARY KEY (symbol, date)
            )""",
            """CREATE TABLE IF NOT EXISTS sector_fo_sentiment (
                sector TEXT NOT NULL, date DATE NOT NULL,
                sector_pcr REAL, total_call_oi BIGINT, total_put_oi BIGINT, symbol_count INTEGER,
                PRIMARY KEY (sector, date)
            )""",
        ]:
            try: conn.execute(ddl); conn.commit()
            except Exception: conn.rollback()

        if do_train:
            if retrain_full or not os.path.exists(ENSEMBLE_PATH):
                print("[Ensemble] Training from scratch...")
            else:
                print("[Ensemble] Retraining (incremental — same architecture)...")

            df = load_training_data(label=label)
            df = df.sort_values('signal_date').reset_index(drop=True)
            if len(df) < min_samples:
                print(f"[Ensemble] Need {min_samples} samples, have {len(df)}. Skipping train.")
                do_train = False
            else:
                X = build_features(df)
                X, _retired = drop_retired_source_features(df, X)
                if _retired['dropped']:
                    print(f"[Ensemble]   Dropped {len(_retired['dropped'])} features from retired sources "
                          f"{sorted(_retired['retired_sources'])}: {_retired['dropped']}")
                y = df['outcome'].astype(int)
                _hz = int(pd.to_numeric(df['horizon_days'], errors='coerce').median() or 15)

                tuned_params = None
                if do_tune:
                    spw = float((y == 0).sum()) / max(1, (y == 1).sum())
                    embargo = 0
                    if df['signal_date'].nunique() > 1:
                        samples_per_day = max(1.0, len(X) / df['signal_date'].nunique())
                        embargo = int(min(len(X) // 10, samples_per_day * _hz))
                    weights = None
                    if len(df['signal_date']) == len(X):
                        starts = pd.to_datetime(pd.Series(list(df['signal_date'])), errors='coerce')
                        starts = starts.map(lambda d: d.toordinal() if pd.notna(d) else 0).to_numpy()
                        horizons = pd.to_numeric(X['horizon_days'], errors='coerce').fillna(_hz).astype(int).to_numpy()
                        weights = np.asarray(average_uniqueness(starts, horizons), dtype=float)

                    # Finding #18 (2026-07-28 audit): tuning must never see rows from the same
                    # held-out test/val window train_ensemble() later reports metrics on. Carve
                    # out the identical date-based boundary FIRST (same helper train_ensemble
                    # itself uses) and tune only inside it — otherwise Optuna's internal
                    # TimeSeriesSplit folds overlap the calendar dates later reported as "held-out".
                    tune_tr_end, _, _ = _compute_holdout_split(X, df['signal_date'], embargo, min_samples)
                    X_tune = X.iloc[:tune_tr_end]
                    y_tune = y.iloc[:tune_tr_end]
                    weights_tune = weights[:tune_tr_end] if weights is not None else None

                    try:
                        tuned_dates = df['signal_date'].iloc[:tune_tr_end]
                        tuned_params = tune_hyperparameters(
                            X_tune, y_tune, weights_tune, spw, embargo, n_trials=30,
                            dates=tuned_dates, horizon_days=_hz,
                        )
                    except Exception as e:
                        print(f"[Ensemble] Tuning failed: {e}. Falling back to default parameters.", file=sys.stderr)

                ensemble = train_ensemble(X, y, dates=df['signal_date'],
                                          horizon_days=_hz, min_samples=min_samples,
                                          tuned_params=tuned_params)
                ensemble['label'] = label
                if dry_run:
                    print(f"[Ensemble] Dry-run: would evaluate trained ensemble against the promotion bar (save+activate only if it clears it). Skipping write.")
                else:
                    promote_or_register(conn, ensemble)

        if do_score:
            # Auto-retrain if live performance has drifted >4 AUC pts below trained value
            if not do_train and check_drift(conn):
                print("[Ensemble] Auto-retraining due to drift...")
                df = load_training_data(label=label)
                df = df.sort_values('signal_date').reset_index(drop=True)
                if len(df) >= min_samples:
                    X = build_features(df)
                    X, _retired = drop_retired_source_features(df, X)
                    if _retired['dropped']:
                        print(f"[Ensemble]   Dropped {len(_retired['dropped'])} features from retired sources "
                              f"{sorted(_retired['retired_sources'])}: {_retired['dropped']}")
                    y = df['outcome'].astype(int)
                    _hz = int(pd.to_numeric(df['horizon_days'], errors='coerce').median() or 15)
                    ensemble_new = train_ensemble(X, y, dates=df['signal_date'],
                                                  horizon_days=_hz, min_samples=min_samples)
                    ensemble_new['label'] = label
                    if dry_run:
                        print(f"[Ensemble] Dry-run: would evaluate drift-retrained ensemble against the promotion bar (save+activate only if it clears it). Skipping write.")
                    else:
                        promote_or_register(conn, ensemble_new)

            ensemble = load_ensemble()
            if ensemble is None:
                print("[Ensemble] No saved model — run with --train first.")
            elif dry_run:
                print("[Ensemble] Dry-run: would score pending signals and update win_probability. Skipping write.")
            else:
                n = score_pending(conn, ensemble)
                print(f"[Ensemble] Scored {n} signals.")

    finally:
        conn.close()

    print("[Ensemble] Done.")


INCREMENTAL_REGRESSION_TOLERANCE = 0.02  # matches online_learner.py's ONLINE_REGRESSION_TOLERANCE


def incremental_gate_passes(pre_auc: float, post_auc: float,
                             tolerance: float = INCREMENTAL_REGRESSION_TOLERANCE) -> bool:
    """True if the updated model's held-out AUC didn't regress beyond tolerance vs. pre-update."""
    return post_auc >= pre_auc - tolerance


def incremental_update_predictions_are_finite(preds) -> bool:
    """True if every warm-started prediction is finite. Extracted from incremental_update() for
    testability, same reason incremental_gate_passes() is a standalone function above -- the AUC
    gate alone can't catch weight/output divergence (recurring-bugs.md's BiLSTM-NaN class)."""
    return bool(np.isfinite(preds).all())


def incremental_update(n_days: int = 3, n_rounds: int = 20, dry_run: bool = False,
                       label: str = 'triple_barrier') -> bool:
    """Warm-start LGBM on last `n_days` of new resolved outcomes. Returns True if applied.

    `label` MUST match what the live model was trained on. It previously hardcoded the horizon
    label while the weekly retrain's default moved to triple_barrier -- warm-starting a
    triple-barrier booster on horizon-label rows teaches it the opposite target a few hundred
    rounds at a time, silently, with the held-out gate below comparing both sides on the same
    wrong label so it cannot detect the mismatch.

    Gated (2026-08-14, ml-promotion-gate-review finding): unlike the weekly --train path, which
    routes through promote_or_register(), this used to overwrite the live ENSEMBLE_PATH
    unconditionally -- no held-out AUC, no baseline comparison. A bad n_days batch (mislabeled
    outcomes, a feature regression) would permanently degrade the model used for every
    subsequent day's scoring with no detection or rollback. Now carves the most recent slice of
    the incremental batch out as a held-out set, trains only on the rest, and discards the
    updated booster (keeps the prior one on disk) if held-out AUC regresses beyond
    INCREMENTAL_REGRESSION_TOLERANCE versus the pre-update model on the same holdout.
    """
    if not os.path.exists(ENSEMBLE_PATH):
        print("[Ensemble] No saved model — run --train first.")
        return False

    try:
        import lightgbm as lgb
    except ImportError:
        print("[Ensemble] lightgbm not installed.", file=sys.stderr)
        return False

    cutoff = (datetime.datetime.now() - datetime.timedelta(days=n_days)).strftime('%Y-%m-%d')
    # Bug-fix: join on ts.date <= so.signal_date (take latest available row on or before the
    # signal date) to avoid look-ahead bias when the scanner writes same-day indicator rows.
    # The Postgres path uses a LATERAL JOIN with the same semantics; this SQLite correlated
    # subquery mirrors that behaviour for the SQLite training-data fallback.
    #
    # 2026-08-26: this query was executed UNCONDITIONALLY and died on Postgres with
    # `operator does not exist: date <= text` -- technical_signals.date became a native DATE
    # in the 08-25 migration while signal_outcomes.signal_date stayed TEXT. Branch on
    # use_postgres() exactly like load_training_data() does.
    # 2026-09-03 (AF-20260831-04): signal_outcomes.signal_date is now ALSO native DATE, so
    # the ::text cast this comment used to describe is gone -- both sides are DATE = DATE
    # directly. SQLite-heritage fixtures build from the same live-Postgres-mirrored
    # db/schema.postgres.sql, so they're DATE too; no cast needed on either side anymore.
    if use_postgres():
        q = """
            SELECT so.symbol, so.signal_date, so.horizon_days, {label_select},
                   so.signal_score, so.signals_json,
                   ts.rsi, ts.adx, ts.nifty_regime, ts.cmp, ts.sma200, ts.volume_ratio,
                   ts.fii_3d_net, ts.above_sma200, ts.pcr_oi, ts.pcr_vol,
                   ts.fii_10d_net, ts.dii_3d_net, ts.delivery_pct,
                   ts.sector_ret_5d, ts.sector_ret_21d,
                   ts.iv_rank, ts.iv_skew, ts.call_wall_dist_pct, ts.put_wall_dist_pct, ts.near_expiry_gamma, ts.rs_rank_21d, ts.rs_rank_63d,
                   ts.insider_buy_pct_90d,
                   ts.opening_range_break, ts.vwap_deviation_pct, ts.first_hour_vol_share
            FROM signal_outcomes so
            LEFT JOIN technical_signals ts
                   ON ts.symbol = so.symbol
                  AND ts.date = (
                      SELECT MAX(ts2.date) FROM technical_signals ts2
                      WHERE ts2.symbol = so.symbol
                        AND ts2.date <= so.signal_date
                  )
            {label_join}
            WHERE {label_where}
              AND so.signal_date >= ?
              AND so.signal_source = 'technical'
            ORDER BY so.signal_date ASC
        """
    else:
        q = """
            SELECT so.symbol, so.signal_date, so.horizon_days, {label_select},
                   {vol_rank_select}
                   so.signal_score, so.signals_json,
                   ts.rsi, ts.adx, ts.nifty_regime, ts.cmp, ts.sma200, ts.volume_ratio,
                   ts.fii_3d_net, ts.above_sma200, ts.pcr_oi, ts.pcr_vol,
                   ts.fii_10d_net, ts.dii_3d_net, ts.delivery_pct,
                   ts.sector_ret_5d, ts.sector_ret_21d,
                   ts.iv_rank, ts.iv_skew, ts.call_wall_dist_pct, ts.put_wall_dist_pct, ts.near_expiry_gamma, ts.rs_rank_21d, ts.rs_rank_63d,
                   ts.insider_buy_pct_90d,
                   ts.opening_range_break, ts.vwap_deviation_pct, ts.first_hour_vol_share
            FROM signal_outcomes so
            LEFT JOIN technical_signals ts
                   ON ts.symbol = so.symbol
                  AND ts.date = (
                      SELECT MAX(ts2.date) FROM technical_signals ts2
                      WHERE ts2.symbol = so.symbol
                        AND ts2.date <= so.signal_date
                  )
            {label_join}
            WHERE {label_where}
              AND so.signal_date >= ?
              AND so.signal_source = 'technical'
            ORDER BY so.signal_date ASC
        """
    if label == 'triple_barrier':
        q = q.format(
            label_select="se.tb_label AS outcome",
            label_join=("LEFT JOIN signal_excursions se ON se.symbol = so.symbol "
                        "AND se.signal_date = so.signal_date "
                        "AND se.horizon_days = so.horizon_days"),
            label_where="se.tb_label IS NOT NULL",
            vol_rank_select="se.vol_rank AS vol_rank,",
        )
    else:
        q = q.format(label_select="so.outcome", label_join="",
                     label_where="so.outcome IN ('WIN','LOSS','STOP_LOSS')",
                     vol_rank_select="")
    df = read_df(q, (cutoff,))
    # Need enough rows for both a real incremental-training slice AND a held-out gate slice --
    # the old threshold (5) left no room for a holdout at all, which is exactly how this used to
    # apply every batch unconditionally.
    if len(df) < 8:
        print(f"[Ensemble] Only {len(df)} new outcomes — skipping incremental (need >=8 for a held-out gate).")
        return False

    print(f"[Ensemble] Incremental: {len(df)} outcomes from last {n_days}d (label={label})")
    if label == 'triple_barrier':
        df = df[df['outcome'].notna()].copy()
        y = pd.to_numeric(df['outcome'], errors='coerce').astype(int).values
    else:
        y = (df['outcome'] == 'WIN').astype(int).values
    X = build_features(df)

    with open(ENSEMBLE_PATH, 'rb') as f:
        ensemble = pickle.load(f)

    # `getattr(est, 'estimator', est)` returns CalibratedClassifierCV's constructor-time
    # PROTOTYPE, which is never fitted -- sklearn clones-and-fits it internally -- so it has no
    # `booster_` and this loop found nothing on every run. The fitted boosters live one level
    # down, one PER CV FOLD. The correct access is already used elsewhere in this file (see the
    # `calibrated_classifiers_[0].estimator` read in the promotion path). Fixed 2026-08-16.
    lgbm_model = None
    lgbm_name  = None
    n_folds    = 0
    for est_name, est in ensemble.get('base_models', []):
        inner = getattr(est, 'estimator', est)
        folds = getattr(est, 'calibrated_classifiers_', None)
        if folds:
            # As many independently-fitted boosters as `cv=` folds, not one.
            fitted = [getattr(f, 'estimator', None) for f in folds]
            fitted = [m for m in fitted if hasattr(m, 'booster_')]
            if fitted:
                lgbm_model, lgbm_name, n_folds = fitted[0], est_name, len(fitted)
                break
        if hasattr(inner, 'booster_'):          # bare, uncalibrated estimator
            lgbm_model, lgbm_name, n_folds = inner, est_name, 1
            break

    if lgbm_model is None:
        print("[Ensemble] No LGBM model found in saved ensemble.")
        return False

    # The detection above was broken since this function was added, so the warm-start has been
    # a silent no-op in production the whole time -- it has NEVER run against the live model.
    # Turning it on is a real modelling change to a live trading signal, not a lookup fix:
    # warm-starting shifts the score distribution each fold's calibrator was fitted against, so
    # whether to refit `calibrators_` afterwards is an open question, and `n_folds` of them
    # exist rather than one. Per .claude/rules/measurement.md and the verify-gate mandate that
    # covers this file, it needs backtest evidence BEFORE it starts writing.
    #
    # So the gate is now EXPLICIT and defaults off, rather than the previous accidental gate of
    # "the introspection silently fails". The difference matters: this now says out loud what it
    # found and why it stopped, instead of claiming there was no model.
    if os.environ.get('ML_INCREMENTAL_WARMSTART') != '1':
        print(
            f"[Ensemble] Found fitted LGBM '{lgbm_name}' ({n_folds} calibrated fold(s)). "
            f"Warm-start is GATED OFF pending backtest evidence -- set "
            f"ML_INCREMENTAL_WARMSTART=1 to enable. No model written."
        )
        return False

    if dry_run:
        print(f"[Ensemble] Dry-run: would run {n_rounds} rounds on {len(df)} samples.")
        return True

    feature_names = ensemble.get('feature_names', list(X.columns))
    X_aligned = _align_model_features(X, feature_names)

    # Held-out gate: carve the most recent slice out of training (df/X/y are already sorted by
    # signal_date ASC from the query), train only on what's left, and discard the update rather
    # than commit it if held-out AUC regresses beyond tolerance versus the PRE-update model on
    # the same holdout. Skip gating (apply ungated, prior behavior) only if the holdout doesn't
    # have both outcome classes -- AUC is undefined there, not evidence of anything.
    n = len(df)
    holdout_n = max(3, int(n * 0.2))
    train_n = n - holdout_n
    X_train, y_train = X_aligned.iloc[:train_n], y[:train_n]
    X_hold,  y_hold   = X_aligned.iloc[train_n:], y[train_n:]

    can_gate = train_n >= 3 and len(set(y_hold)) > 1
    pre_auc = None
    if can_gate:
        from sklearn.metrics import roc_auc_score
        pre_pred = lgbm_model.booster_.predict(X_hold)
        pre_auc = roc_auc_score(y_hold, pre_pred)

    ds = lgb.Dataset(X_train if can_gate else X_aligned, label=y_train if can_gate else y, free_raw_data=False)
    lgbm_train_params = dict(lgbm_model.get_params())
    lgbm_train_params['device'] = _lightgbm_device(str(lgbm_train_params.get('device', 'cpu')))
    new_booster = lgb.train(
        lgbm_train_params,
        ds,
        num_boost_round=n_rounds,
        init_model=lgbm_model.booster_,
        callbacks=[lgb.log_evaluation(period=-1)],
    )

    # Artifact-level check (ml-promotion-gate-review, 2026-08-19): the AUC gate below only
    # catches accuracy regression, not weight/output divergence -- the exact bug class that left
    # 15 of 18 BiLSTM versions ~100% NaN in dl_trainer.py while its own metric-only gate stayed
    # silent (see recurring-bugs.md, "a metric-based promotion gate cannot catch weight
    # divergence or output saturation").
    if not incremental_update_predictions_are_finite(new_booster.predict(X_aligned)):
        print("[Ensemble] Incremental update REJECTED: warm-started booster produced "
              "non-finite predictions. Live model left unchanged.")
        return False

    if can_gate:
        post_auc = roc_auc_score(y_hold, new_booster.predict(X_hold))
        if not incremental_gate_passes(pre_auc, post_auc):
            print(f"[Ensemble] Incremental update REJECTED: held-out AUC {pre_auc:.4f} -> {post_auc:.4f} "
                  f"(regressed beyond {INCREMENTAL_REGRESSION_TOLERANCE} tolerance on {holdout_n} held-out rows). "
                  f"Live model left unchanged.")
            return False
        print(f"[Ensemble] Held-out AUC {pre_auc:.4f} -> {post_auc:.4f} on {holdout_n} rows, applying.")
    else:
        print(f"[Ensemble] Held-out gate skipped (holdout lacks both classes or batch too small) -- applying ungated.")

    lgbm_model.booster_ = new_booster

    # Same backup-before-overwrite promote_or_register() already does for the weekly --train
    # path -- this incremental path writes to the same live ENSEMBLE_PATH but had no backup at
    # all (found live-verifying the gate, 2026-08-15). A bad write here (pickle corruption, an
    # edge case the held-out gate's AUC check doesn't catch) had no rollback path before this.
    if os.path.exists(ENSEMBLE_PATH):
        backup = f"{ENSEMBLE_PATH}.{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.bak"
        try:
            shutil.copy2(ENSEMBLE_PATH, backup)
            print(f"[Ensemble] Backed up current model to {backup}")
        except Exception as e:
            print(f"[Ensemble] Backup failed (continuing): {e}", file=sys.stderr)

    with open(ENSEMBLE_PATH, 'wb') as f:
        pickle.dump(ensemble, f, protocol=pickle.HIGHEST_PROTOCOL)

    print(f"[Ensemble] Incremental complete: +{n_rounds} rounds.")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ML Ensemble Signal Confidence Scorer")
    parser.add_argument("--train",       action="store_true", help="Train ensemble model")
    parser.add_argument("--score",       action="store_true", help="Score pending signals")
    parser.add_argument("--tune",        action="store_true", help="Tune model hyperparameters with Optuna")
    parser.add_argument("--retrain-full",action="store_true", help="Discard saved model and retrain")
    parser.add_argument("--check-drift", action="store_true", help="Check live vs trained AUC drift only")
    parser.add_argument("--incremental", action="store_true", help="Warm-start LGBM on last 3d outcomes")
    parser.add_argument("--incr-days",   type=int, default=3)
    parser.add_argument("--incr-rounds", type=int, default=20)
    parser.add_argument("--dry-run",     action="store_true")
    parser.add_argument("--min-samples", type=int, default=30)
    parser.add_argument("--label", choices=['horizon', 'triple_barrier'], default='triple_barrier',
                        help="Training label: triple-barrier (default, cost-aware) or the "
                             "legacy fixed-horizon WIN/LOSS -- see load_training_data()")
    args = parser.parse_args()

    if args.incremental:
        incremental_update(n_days=args.incr_days, n_rounds=args.incr_rounds,
                           dry_run=args.dry_run, label=args.label)
        sys.exit(0)

    if args.check_drift:
        conn = connect()
        try:
            check_drift(conn)
        finally:
            conn.close()
        sys.exit(0)

    do_train = args.train or args.retrain_full or args.tune or (not args.score)
    do_score = args.score or (not args.train and not args.retrain_full and not args.tune)

    run(do_train=do_train, do_score=do_score,
        retrain_full=args.retrain_full, min_samples=args.min_samples, label=args.label,
        do_tune=args.tune, dry_run=args.dry_run)
    # All work is committed. A native teardown crash after this line (0xC0000409, five times since
    # 2026-09-10, AF-20261107-06) is reported by the runner as COMPLETED BEFORE EXIT, not a failed run.
    print("[BSI] COMPLETE", flush=True)
