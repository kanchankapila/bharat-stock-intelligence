"""AF-20261008-A01/A02: event countdowns and flags must not be forward-filled.

Live 2026-10-06: 1,676 of 1,816 stored `days_to_next_results` values had no row in
stock_earnings_dates -- densify carried a "0 = reporting today" reading for up to 120 sessions
(RELIANCE read 0 every session from 07-17). `earnings_shocker_flag` was 1 on 1,933 of 2,160 names
for the same reason. Both columns are sparse (< 50% coverage), so sparse_columns() offered them
to the filler unless they are in NEVER_FILL.
"""
import densify_feature_matrix as densify

# AF-20261205-03: the dividend / board-meeting clocks and the yield stamped with them.
EVENT_CLOCKS = ("days_to_next_results", "earnings_shocker_flag",
                "days_to_ex_div", "days_to_board_meeting", "upcoming_div_pct")


# AF-20261225-32: a two-day news average, read by ml_ensemble as current news.
NEWS = ("news_sentiment_score",)
# AF-20261230-23: a block deal happens on one day. In December 1,906 of 1,932 stored values were copies of an old one.
DEALS = ("block_deal_net_qty", "block_deal_value_cr")
# AF-20261231-12: a one-day change. About 197 of 218 stocks held the previous session's value.
OPTION_CHANGE = ("oi_net_change_pct",)


def test_event_clock_columns_are_never_fill_candidates(pg_conn):
    conn = pg_conn
    conn.execute("""
        CREATE TABLE technical_signals (
            symbol TEXT, date DATE,
            days_to_next_results DOUBLE PRECISION,
            earnings_shocker_flag DOUBLE PRECISION,
            days_to_ex_div DOUBLE PRECISION,
            days_to_board_meeting DOUBLE PRECISION,
            upcoming_div_pct DOUBLE PRECISION,
            news_sentiment_score DOUBLE PRECISION,
            block_deal_net_qty BIGINT,
            block_deal_value_cr REAL,
            oi_net_change_pct DOUBLE PRECISION,
            some_fundamental DOUBLE PRECISION
        )
    """)
    for sym in ("AAA", "BBB", "CCC", "DDD"):
        conn.execute("INSERT INTO technical_signals VALUES (?, '2026-10-06', NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL)", (sym,))
    conn.commit()

    cols = densify.sparse_columns(conn, "2026-10-06")

    assert "some_fundamental" in cols, "control: an ordinary sparse column must still be fill-eligible"
    for c in EVENT_CLOCKS + NEWS + DEALS + OPTION_CHANGE:
        assert c not in cols, f"{c} is a point-in-time reading and must never be forward-filled"
    assert not densify.CARRY & densify.NEVER_FILL
