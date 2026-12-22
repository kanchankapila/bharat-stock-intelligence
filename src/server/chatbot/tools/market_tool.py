"""
Market-level tools for the chatbot — covering live DB tables:
  market_regimes, market_sentiment_snapshots, macro_asset_prices,
  confluence_signals, technical_signals, unified_recommendations,
  quant_scores, fii_dii_flow, signal_outcomes, strategy_performance
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Add src/server to import path for db_compat
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from db_compat import connect as db_connect

# DB_PATH is handled centrally by db_compat via USE_POSTGRES env var.
# Dead SQLite-era parameter, NOT a live file path. Every chatbot tool's `_connect(db_path)`
# ignores its argument and returns db_compat.connect() (Postgres) -- see tests/chatbot/conftest.py,
# which documents the same no-op. Retained only because ~30 agent.py call sites and the chatbot
# test suite still thread the argument; the old "database.sqlite" default made a decommissioned
# file look load-bearing and nearly caused it to be treated as live (AF-20260910-14).
DB_PATH = os.getenv("DB_PATH", "<unused:postgres-only>")

# Maps user-typed sector names to patterns that work across both DB sector schemas.
# Tuple: (confluence_pattern, news_pattern) — both used with LIKE '%...%'
_SECTOR_ALIASES: dict[str, tuple[str, str]] = {
    "it":         ("Information Technology", "IT"),
    "tech":       ("Information Technology", "IT"),
    "banking":    ("Financials", "Banking"),
    "finance":    ("Financials", "Banking"),
    "financial":  ("Financials", "Banking"),
    "pharma":     ("Healthcare", "Pharmaceutical"),
    "health":     ("Healthcare", "Pharmaceutical"),
    "fmcg":       ("Consumer Staples", "FMCG"),
    "auto":       ("Consumer Discretionary", "Automobiles"),
    "automobile": ("Consumer Discretionary", "Automobiles"),
    "realty":     ("Real Estate", "Realty"),
    "metal":      ("Materials", "Metals"),
    "energy":     ("Energy", "Oil"),
    "oil":        ("Energy", "Oil"),
    "power":      ("Utilities", "Power"),
    "infra":      ("Industrials", "Infrastructure"),
    "media":      ("Communication Services", "Media"),
}


def _sector_patterns(sector: str) -> tuple[str, str]:
    """Return (confluence_pattern, news_pattern) for a sector query."""
    key = sector.lower().strip()
    if key in _SECTOR_ALIASES:
        return _SECTOR_ALIASES[key]
    # Default: use the same string for both
    return (sector, sector)


def _connect(db_path: str = None):
    return db_connect()


def _swallowed(exc: Exception) -> None:
    """Tools degrade gracefully by dropping a section, but a dropped section must be visible.

    AF-20260925-05: three tools returned empty/partial answers for weeks because SQLite-only SQL
    failed on Postgres inside a bare `except Exception: pass`. Names the failing function and line
    on stderr; one short line (a psycopg2 repr embeds the whole statement)."""
    f = sys._getframe(1)
    first = (str(exc).splitlines() or [""])[0][:200]
    print(f"[market_tool] {f.f_code.co_name}:{f.f_lineno} section skipped: "
          f"{type(exc).__name__}: {first}", file=sys.stderr)


# confluence_signals is a hypertable (7-day chunks, compressed after 30 days, 90-day retention)
# refreshed every ~30 min. A whole-table MAX(computed_at) GROUP BY symbol decompresses every old
# chunk: measured >290s and unfinished on live data (AF-20260925-05). A symbol with no row in the
# last few days is not "current" confluence anyway, so bound the lookup to the newest chunks.
_CONFLUENCE_LATEST_WINDOW_DAYS = 3


def _round_rows(rows, digits: dict) -> list[dict]:
    """dict-ify rows, rounding named columns to plain floats. Postgres ROUND(double, int) does not
    exist and ROUND(numeric, int) returns Decimal, which the LLM-facing JSON cannot carry."""
    out = []
    for r in rows:
        d = dict(r)
        for k, n in digits.items():
            if d.get(k) is not None:
                d[k] = round(float(d[k]), n)
        out.append(d)
    return out


def _confluence_cutoff() -> str:
    return (datetime.now(timezone.utc) - timedelta(days=_CONFLUENCE_LATEST_WINDOW_DAYS)).isoformat()


# ─── Market Pulse ─────────────────────────────────────────────────────────────

def get_market_pulse(db_path: str = DB_PATH) -> dict:
    """
    Current market regime, sentiment score, and macro asset moves.
    Sources: market_regimes, market_sentiment_snapshots, macro_asset_prices
    Data freshness: updated every 30-60 min during market hours.
    """
    db = _connect(db_path)
    result: dict = {}

    try:
        row = db.execute(
            "SELECT regime, regime_prob, date, features_json "
            "FROM market_regimes ORDER BY date DESC LIMIT 1"
        ).fetchone()
        if row:
            features = {}
            try:
                features = json.loads(row["features_json"] or "{}")
            except Exception:
                pass
            result["regime"] = {
                "current": row["regime"],
                "probability": round(row["regime_prob"], 3) if row["regime_prob"] else None,
                "date": row["date"],
                "fii_5d_net_norm": features.get("fii_5d_net_norm"),
                "advance_decline": features.get("advance_decline"),
                "nifty_5d_return": features.get("nifty_5d_return"),
                "vix": features.get("vix"),
            }
    except Exception as exc:
        _swallowed(exc)

    try:
        row = db.execute(
            "SELECT overall_score, overall_label, bullish_count, bearish_count, "
            "neutral_count, nifty_bias, global_cue, global_score, key_themes_json, snapshot_at "
            "FROM market_sentiment_snapshots ORDER BY snapshot_at DESC LIMIT 1"
        ).fetchone()
        if row:
            themes = []
            try:
                themes = json.loads(row["key_themes_json"] or "[]")
            except Exception:
                pass
            result["sentiment"] = {
                "score": row["overall_score"],
                "label": row["overall_label"],
                "bullish_count": row["bullish_count"],
                "bearish_count": row["bearish_count"],
                "neutral_count": row["neutral_count"],
                "nifty_bias": row["nifty_bias"],
                "global_cue": row["global_cue"],
                "global_score": row["global_score"],
                "key_themes": themes[:5],
                "as_of": row["snapshot_at"],
            }
    except Exception as exc:
        _swallowed(exc)

    try:
        rows = db.execute(
            "SELECT * FROM macro_asset_prices "
            "WHERE date = (SELECT MAX(date) FROM macro_asset_prices)"
        ).fetchall()
        if rows:
            result["macro"] = [dict(r) for r in rows]
    except Exception as exc:
        _swallowed(exc)

    db.close()
    return result


# ─── Confluence / Screener Conviction ─────────────────────────────────────────

def get_top_confluence_stocks(
    min_confluence: float = 65.0,
    conviction: str | None = None,
    sector: str | None = None,
    limit: int = 20,
    db_path: str = DB_PATH,
) -> list[dict]:
    """
    Top stocks ranked by screener confluence score with full signal context.
    Source: confluence_signals, nse_stocks. Recomputed every 30 min in two OFF-HOURS windows
    (IST 06:00-07:30 and 17:00-23:30, 7 days a week) and deliberately skipped during market hours,
    so mid-session the newest row is the pre-open run. Only the last few days are considered.
    Includes: entry/target/SL zones, RSI, trade reasoning, screener names.
    """
    db = _connect(db_path)
    rows = []

    try:
        # The cutoff bounds BOTH the latest-per-symbol subquery (first `?`) and the outer cs scan:
        # without the outer bound Timescale still walks every chunk to join on computed_at.
        where = ["cs.computed_at >= ?", "cs.confluence_score >= ?"]
        cutoff = _confluence_cutoff()
        params: list = [cutoff, cutoff, min_confluence]

        if conviction:
            where.append("cs.conviction_level = ?")
            params.append(conviction.upper())

        if sector:
            conf_pat, _ = _sector_patterns(sector)
            where.append("(cs.sector LIKE ? OR ns.sector LIKE ?)")
            params += [f"%{conf_pat}%", f"%{conf_pat}%"]

        params.append(limit)

        sql = f"""
            SELECT
                cs.symbol,
                COALESCE(ns.name, cs.symbol) AS name,
                COALESCE(cs.sector, ns.sector) AS sector,
                ns.industry,
                cs.confluence_score,
                cs.conviction_level,
                cs.active_screener_count,
                cs.bullish_screener_count,
                cs.bearish_screener_count,
                cs.screener_names_json,
                cs.trend_alignment_score,
                cs.sector_strength_score,
                cs.fundamental_score,
                cs.rsi,
                cs.suggested_timeframe,
                cs.entry_zone_low,
                cs.entry_zone_high,
                cs.stop_loss,
                cs.target_1,
                cs.target_2,
                cs.risk_reward,
                cs.trade_reasoning,
                cs.computed_at
            FROM confluence_signals cs
            JOIN (
                SELECT symbol, MAX(computed_at) AS max_at
                FROM confluence_signals
                WHERE computed_at >= ?
                GROUP BY symbol
            ) latest ON cs.symbol = latest.symbol AND cs.computed_at = latest.max_at
            LEFT JOIN nse_stocks ns ON cs.symbol = ns.symbol
            WHERE {' AND '.join(where)}
            ORDER BY cs.confluence_score DESC
            LIMIT ?
        """

        for row in db.execute(sql, params).fetchall():
            d = dict(row)
            try:
                d["screener_names"] = json.loads(d.pop("screener_names_json") or "[]")[:8]
            except Exception:
                d["screener_names"] = []
            rows.append(d)
    except Exception as exc:
        _swallowed(exc)

    db.close()
    return rows


# ─── Stock Signals (live tables) ──────────────────────────────────────────────

def get_stock_signals(symbol: str, days: int = 7, db_path: str = DB_PATH) -> dict:
    """
    All recent signals for a symbol from live tables:
      unified_signals (today's cross-source signals),
      technical_signals (RSI, MACD, SMA status),
      confluence_signals (screener conviction score).
    """
    db = _connect(db_path)
    sym = symbol.upper()
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    result: dict = {"symbol": sym}

    # unified_signals (primary — live)
    try:
        rows = db.execute(
            "SELECT signal_date, signal_source, signal_type, entry_price, "
            "target_price, stop_loss, confidence_score, reasoning "
            "FROM unified_signals "
            "WHERE symbol = ? AND signal_date >= ? "
            "ORDER BY signal_date DESC LIMIT 10",
            (sym, cutoff),
        ).fetchall()
        result["unified_signals"] = [dict(r) for r in rows]
    except Exception:
        result["unified_signals"] = []

    # technical_signals (RSI, MACD, SMA)
    try:
        rows = db.execute(
            "SELECT date, signal_score, rsi, sma50, sma200, macd, macd_signal, bb_width, signals_json "
            "FROM technical_signals WHERE symbol = ? ORDER BY date DESC LIMIT 5",
            (sym,),
        ).fetchall()
        technical = []
        for r in rows:
            d = dict(r)
            try:
                d["signals"] = json.loads(d.pop("signals_json") or "[]")
            except Exception:
                d.pop("signals_json", None)
            technical.append(d)
        result["technical_signals"] = technical
    except Exception:
        result["technical_signals"] = []

    # confluence score + trade reasoning + entry/target/SL
    # (ai_conclusion deliberately not selected here or in the two sibling queries above/below:
    #  no code path anywhere writes that column, so it is 100% NULL in production and only
    #  added a dead key to the dict handed to the LLM.)
    try:
        row = db.execute(
            "SELECT confluence_score, conviction_level, active_screener_count, "
            "bullish_screener_count, bearish_screener_count, "
            "screener_names_json, rsi, trend_alignment_score, "
            "entry_zone_low, entry_zone_high, stop_loss, target_1, target_2, target_3, "
            "risk_reward, trade_reasoning, suggested_timeframe, computed_at "
            "FROM confluence_signals WHERE symbol = ? ORDER BY computed_at DESC LIMIT 1",
            (sym,),
        ).fetchone()
        if row:
            d = dict(row)
            try:
                d["screener_names"] = json.loads(d.pop("screener_names_json") or "[]")[:8]
            except Exception:
                d.pop("screener_names_json", None)
            result["confluence"] = d
    except Exception as exc:
        _swallowed(exc)

    db.close()
    return result


# ─── FII / DII Flows ──────────────────────────────────────────────────────────

def get_fii_dii_sentiment(days: int = 20, db_path: str = DB_PATH) -> dict:
    """
    FII/DII net flows from the DB. Includes a staleness flag.
    Source: fii_dii_flow table.
    Note: data may lag up to 1 week; for fresh data run fii_dii_fetcher.py.
    """
    db = _connect(db_path)
    result: dict = {}

    try:
        rows = db.execute(
            "SELECT date, fii_buy, fii_sell, fii_net, dii_buy, dii_sell, dii_net "
            "FROM fii_dii_flow "
            "WHERE fii_net IS NOT NULL "
            "ORDER BY date DESC LIMIT ?",
            (days,),
        ).fetchall()

        if rows:
            data = [dict(r) for r in rows]
            latest_date = data[0]["date"]
            days_stale = (datetime.now().date() - datetime.fromisoformat(latest_date).date()).days

            fii_nets = [r["fii_net"] for r in data if r["fii_net"] is not None]
            dii_nets = [r["dii_net"] for r in data if r["dii_net"] is not None]

            result = {
                "flows": data[:10],
                "latest_date": latest_date,
                "days_stale": days_stale,
                "stale_warning": days_stale > 5,
                "fii_5d_net": round(sum(fii_nets[:5]), 2) if fii_nets else None,
                "dii_5d_net": round(sum(dii_nets[:5]), 2) if dii_nets else None,
                "fii_trend": (
                    "Accumulation" if fii_nets and sum(fii_nets[:5]) > 0 else "Distribution"
                ) if fii_nets else "Unknown",
                "dii_trend": (
                    "Accumulation" if dii_nets and sum(dii_nets[:5]) > 0 else "Distribution"
                ) if dii_nets else "Unknown",
            }
        else:
            result = {"error": "No FII/DII data in DB", "flows": []}
    except Exception as e:
        result = {"error": str(e), "flows": []}

    db.close()
    return result


# ─── Sector Momentum ──────────────────────────────────────────────────────────

def get_sector_momentum(sector: str | None = None, limit: int = 12, db_path: str = DB_PATH) -> dict:
    """
    Sector analysis from three sources:
    1. confluence_signals — top stocks per sector with conviction scores
    2. news_sentiment_items — sector news sentiment (well-labelled sector column)
    3. quant_scores — avg momentum scores per sector (filtered to known sectors)
    If sector is given, returns a focused view for that sector.
    """
    db = _connect(db_path)
    result: dict = {}

    # ── Sector news sentiment ─────────────────────────────────────────────────
    try:
        cutoff = (datetime.now() - timedelta(days=14)).strftime("%Y-%m-%d")
        if sector:
            _, news_pat = _sector_patterns(sector)
            rows = db.execute(
                "SELECT sentiment, AVG(sentiment_score) AS sentiment_score, COUNT(*) AS cnt "
                "FROM news_sentiment_items "
                "WHERE sector LIKE ? AND published_at >= ? "
                "GROUP BY sentiment",
                (f"%{news_pat}%", cutoff),
            ).fetchall()
        else:
            rows = db.execute(
                "SELECT sector, "
                "COUNT(*) AS total_news, "
                "AVG(sentiment_score) AS avg_sentiment, "
                "SUM(CASE WHEN sentiment='BULLISH' THEN 1 ELSE 0 END) AS bullish, "
                "SUM(CASE WHEN sentiment='BEARISH' THEN 1 ELSE 0 END) AS bearish "
                "FROM news_sentiment_items "
                "WHERE published_at >= ? AND sector != '' AND sector IS NOT NULL "
                "GROUP BY sector HAVING COUNT(*) >= 3 "
                "ORDER BY avg_sentiment DESC LIMIT ?",
                (cutoff, limit),
            ).fetchall()
        result["sector_news_sentiment"] = _round_rows(
            rows, {"avg_sentiment": 3, "sentiment_score": 3})
    except Exception as exc:
        _swallowed(exc)

    # ── Top stocks by confluence within sector ────────────────────────────────
    try:
        if sector:
            conf_pat, _ = _sector_patterns(sector)
            rows = db.execute(
                """SELECT cs.symbol, COALESCE(ns.name, cs.symbol) AS name,
                    cs.confluence_score, cs.conviction_level,
                    cs.active_screener_count, cs.rsi,
                    cs.entry_zone_low, cs.target_1, cs.stop_loss,
                    cs.trade_reasoning
                FROM confluence_signals cs
                JOIN (SELECT symbol, MAX(computed_at) AS max_at FROM confluence_signals
                      WHERE computed_at >= ? GROUP BY symbol) m
                    ON cs.symbol = m.symbol AND cs.computed_at = m.max_at
                LEFT JOIN nse_stocks ns ON cs.symbol = ns.symbol
                WHERE cs.computed_at >= ? AND (cs.sector LIKE ? OR ns.sector LIKE ?)
                ORDER BY cs.confluence_score DESC LIMIT ?""",
                (_confluence_cutoff(), _confluence_cutoff(), f"%{conf_pat}%", f"%{conf_pat}%", limit),
            ).fetchall()
            result["top_stocks"] = [dict(r) for r in rows]
    except Exception as exc:
        _swallowed(exc)

    # ── Quant momentum by sector (known sectors only) ─────────────────────────
    try:
        rows = db.execute(
            """SELECT ns.sector,
                COUNT(*) AS stock_count,
                AVG(qs.return_1m) AS avg_return_1m,
                AVG(qs.return_3m) AS avg_return_3m,
                AVG(qs.momentum_score) AS avg_momentum_score,
                SUM(CASE WHEN qs.above_sma200=1 THEN 1 ELSE 0 END) AS above_sma200_count
            FROM quant_scores qs
            JOIN nse_stocks ns ON qs.symbol = ns.symbol
            WHERE ns.sector != 'Unknown' AND ns.sector != '' AND ns.sector IS NOT NULL
            GROUP BY ns.sector HAVING COUNT(*) >= 2
            ORDER BY avg_momentum_score DESC LIMIT ?""",
            (limit,),
        ).fetchall()
        if rows:
            result["quant_momentum_by_sector"] = _round_rows(
                rows, {"avg_return_1m": 2, "avg_return_3m": 2, "avg_momentum_score": 1})
    except Exception as exc:
        _swallowed(exc)

    db.close()
    return result


# ─── Signal Accuracy ──────────────────────────────────────────────────────────

# strategy_performance keeps the row of every earlier run whose group had a different most common regime
# (AF-20261222-14), so every reader takes the newest run only.
_LATEST_RUN = ("last_computed = (SELECT MAX(l.last_computed) FROM strategy_performance l "
               "WHERE l.segment = strategy_performance.segment AND l.horizon_days = strategy_performance.horizon_days)")


def get_signal_accuracy(db_path: str = DB_PATH) -> dict:
    """
    Overall signal win rates and breakdowns by signal type and regime.
    Sources: signal_outcomes, strategy_performance, signal_type_weights.
    """
    db = _connect(db_path)
    result: dict = {}

    # Overall outcome distribution. signal_source='technical' (2026-08): confluence-sourced
    # rows use a different, incompatible labeling methodology (a fixed +/-2% terminal barrier
    # vs. technical's path-based ~15% band) -- blending both into one "win rate" would report a
    # number that doesn't mean anything coherent, matching every other signal-accuracy consumer
    # in this codebase's choice to scope to the platform's primary trade-signal concept.
    try:
        rows = db.execute(
            "SELECT outcome, COUNT(*) AS cnt FROM signal_outcomes "
            "WHERE signal_source = 'technical' "
            "GROUP BY outcome"
        ).fetchall()
        total = sum(r["cnt"] for r in rows)
        result["overall"] = {
            r["outcome"]: {"count": r["cnt"], "pct": round(r["cnt"] / total * 100, 1)}
            for r in rows
        }
        result["total_resolved"] = total
    except Exception as exc:
        _swallowed(exc)

    # By signal type (top performers)
    try:
        rows = db.execute(
            "SELECT strategy_name, segment, horizon_days, "
            "win_rate, avg_return_pct, total_signals, profit_factor, sharpe_ratio "
            "FROM strategy_performance "
            f"WHERE segment <> 'overall' AND total_signals >= 10 AND {_LATEST_RUN} "
            "ORDER BY win_rate DESC, profit_factor DESC LIMIT 15"
        ).fetchall()
        result["top_strategies"] = [dict(r) for r in rows]
    except Exception as exc:
        _swallowed(exc)

    # By market regime
    try:
        rows = db.execute(
            "SELECT segment_value AS market_regime, horizon_days, ROUND(CAST(win_rate AS numeric), 3) AS avg_win_rate, "
            "ROUND(CAST(avg_return_pct AS numeric), 3) AS avg_return_pct, total_signals AS total_samples "
            "FROM strategy_performance "
            f"WHERE segment = 'nifty_regime' AND segment_value <> 'UNKNOWN' AND total_signals >= 5 AND {_LATEST_RUN} "
            "ORDER BY horizon_days, avg_win_rate DESC"
        ).fetchall()
        result["by_regime"] = [dict(r) for r in rows]
    except Exception as exc:
        _swallowed(exc)

    # Latest active model. model_registry's columns are cv_roc_auc / cv_accuracy / trained_at (the
    # old auc / accuracy / created_at never existed on Postgres, so this section was silently
    # missing -- AF-20260925-05). These are the training run's OWN cross-validation numbers, not
    # realized results (measurement.md: never quote them as accuracy), so say so in the payload.
    try:
        row = db.execute(
            "SELECT model_name, cv_roc_auc, cv_accuracy, trained_at "
            "FROM model_registry WHERE is_active = 1 "
            "ORDER BY trained_at DESC LIMIT 1"
        ).fetchone()
        if row:
            result["active_model"] = {
                **dict(row),
                "note": "self-reported cross-validation metrics, NOT realized accuracy; "
                        "see 'overall' and 'by_regime' for realized outcomes",
            }
    except Exception as exc:
        _swallowed(exc)

    db.close()
    return result


# ─── News Sentiment (live table) ──────────────────────────────────────────────

def get_live_news_sentiment(
    symbol: str | None = None,
    sector: str | None = None,
    category: str | None = None,
    days: int = 7,
    limit: int = 15,
    db_path: str = DB_PATH,
) -> dict:
    """
    News from news_sentiment_items — FinBERT-scored, updated every ~30 min.
    Much fresher and richer than the legacy news_articles table.
    Supports filtering by stock symbol, sector, or category (EARNINGS/POLICY/SECTOR/GLOBAL/IPO).
    """
    db = _connect(db_path)
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")

    where = ["published_at >= ?"]
    params: list = [cutoff]

    if symbol:
        sym = symbol.upper()
        where.append("(symbols_json LIKE ? OR symbols_json LIKE ? OR symbols_json LIKE ? OR symbols_json LIKE ?)")
        params += [f'["{sym}"', f'"{sym}",', f', "{sym}"', f'"{sym}"]']

    if sector:
        where.append("sector LIKE ?")
        params.append(f"%{sector}%")

    if category:
        where.append("category = ?")
        params.append(category.upper())

    params.append(limit)

    try:
        rows = db.execute(
            f"SELECT title, summary, source, published_at, sentiment, sentiment_score, "
            f"impact, category, sector, url "
            f"FROM news_sentiment_items "
            f"WHERE {' AND '.join(where)} "
            f"ORDER BY published_at DESC LIMIT ?",
            params,
        ).fetchall()

        articles = [dict(r) for r in rows]
        total = len(articles)
        pos = sum(1 for a in articles if a.get("sentiment") == "BULLISH")
        neg = sum(1 for a in articles if a.get("sentiment") == "BEARISH")
        neu = total - pos - neg

        avg_score = (
            sum(a["sentiment_score"] for a in articles if a.get("sentiment_score") is not None) / total
            if total > 0 else 0
        )

        overall = (
            "Bullish" if avg_score > 0.1 else
            "Bearish" if avg_score < -0.1 else
            "Neutral"
        )

        high_impact = [a for a in articles if a.get("impact") == "HIGH"]

        db.close()
        return {
            "symbol": symbol,
            "total": total,
            "bullish": pos,
            "bearish": neg,
            "neutral": neu,
            "avg_sentiment_score": round(avg_score, 3),
            "overall_sentiment": overall,
            "high_impact_count": len(high_impact),
            "headlines": articles[:10],
            "high_impact": high_impact[:5],
        }
    except Exception as e:
        db.close()
        return {"symbol": symbol, "total": 0, "error": str(e), "headlines": []}


# ─── Daily Research Briefing ──────────────────────────────────────────────────

def get_daily_briefing(db_path: str = DB_PATH) -> dict:
    """
    Today's pre-market and post-close research reports.
    Source: daily_research_reports (generated by research-premarket-repeatable and
    research-postclose-repeatable BullMQ jobs).
    Returns top picks, avoid list, sector rankings, AI blurbs, and regime context.
    """
    db = _connect(db_path)
    result: dict = {}

    try:
        today = datetime.now().strftime("%Y-%m-%d")
        rows = db.execute(
            "SELECT report_date, report_type, status, generated_at, "
            "market_regime, sentiment_score, fii_net_5d, "
            "top_picks_json, report_json, ai_blurbs_json "
            "FROM daily_research_reports "
            "WHERE report_date = ? AND status = 'READY' "
            "ORDER BY report_type DESC",
            (today,),
        ).fetchall()

        if not rows:
            # Fall back to most recent available report (in case today not yet generated)
            rows = db.execute(
                "SELECT report_date, report_type, status, generated_at, "
                "market_regime, sentiment_score, fii_net_5d, "
                "top_picks_json, report_json, ai_blurbs_json "
                "FROM daily_research_reports "
                "WHERE status = 'READY' "
                "ORDER BY report_date DESC, report_type DESC LIMIT 2",
            ).fetchall()

        for row in rows:
            rtype = row["report_type"]
            entry: dict = {
                "report_date": row["report_date"],
                "report_type": rtype,
                "generated_at": row["generated_at"],
                "market_regime": row["market_regime"],
                "sentiment_score": row["sentiment_score"],
                "fii_net_5d": row["fii_net_5d"],
            }

            try:
                entry["top_picks"] = json.loads(row["top_picks_json"] or "[]")[:10]
            except Exception:
                entry["top_picks"] = []

            try:
                report = json.loads(row["report_json"] or "{}")
                entry["executive_summary"] = report.get("executive_summary", "")
                entry["avoid_list"] = report.get("avoid_list", [])[:10]
                entry["sector_rankings"] = report.get("sector_rankings", [])[:15]
                entry["key_themes"] = report.get("key_themes", [])[:10]
            except Exception:
                pass

            try:
                entry["ai_blurbs"] = json.loads(row["ai_blurbs_json"] or "[]")[:5]
            except Exception:
                entry["ai_blurbs"] = []

            result[rtype] = entry

    except Exception as e:
        result["error"] = str(e)

    db.close()
    return result


# ─── Unified Recommendation ───────────────────────────────────────────────────

def get_unified_recommendation(symbol: str, db_path: str = DB_PATH) -> dict | None:
    """
    Latest multi-engine consensus recommendation for a stock.
    Source: unified_recommendations (updated daily by unified-ranker-daily-repeatable job).
    Includes: unified_score, conviction_level, ML/DL/confluence/technical sub-scores,
    entry/target/SL zones, risk_reward, trade_reasoning.
    None if the latest run did not serve the symbol: an older row is a past call, not today's.
    """
    db = _connect(db_path)
    try:
        row = db.execute(
            """SELECT symbol, computed_at, regime, unified_score, conviction_level,
                      screener_stock_score, ml_score, confluence_score,
                      technical_score, dl_score, avg_engine_track_record,
                      bullish_screener_count, bearish_screener_count,
                      screener_names_json, fundamental_score,
                      entry_zone_low, entry_zone_high, stop_loss,
                      target_1, target_2, target_3, risk_reward,
                      timeframe, sector, trade_reasoning
               FROM unified_recommendations
               WHERE symbol = ? AND computed_at = (SELECT MAX(computed_at) FROM unified_recommendations)
               LIMIT 1""",
            (symbol.upper(),),
        ).fetchone()

        if not row:
            db.close()
            return None

        d = dict(row)
        try:
            d["screener_names"] = json.loads(d.pop("screener_names_json") or "[]")[:8]
        except Exception:
            d.pop("screener_names_json", None)

        db.close()
        return d
    except Exception:
        db.close()
        return None
