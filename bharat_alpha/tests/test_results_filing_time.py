import dataclasses
import datetime as dt

import numpy as np
import pandas as pd
import pytest

from bharat_alpha.timeutil import IST


def test_filing_time_pins_the_reaction_day(conn):
    from bharat_alpha.db import read_df, upsert
    from bharat_alpha.features import earnings_features
    from bharat_alpha.ingest.base import run_connector
    from bharat_alpha.ingest.sources.nse_bhavcopy import NseBhavcopy
    from bharat_alpha.marketdata import load_panel
    from bharat_alpha.sim import simulate

    sim = simulate(n_stocks=6, n_days=140, seed=12)
    for d in sim.dates:
        run_connector(conn, NseBhavcopy(), d, raw=sim.bhavcopies[d])
    conn.commit()
    p = load_panel(conn, sim.dates[0], sim.dates[-1])
    idx, cols = p.close.index, list(p.close.columns)
    a, b = cols[0], cols[1]
    close = pd.DataFrame(100.0, index=idx, columns=cols)
    close.loc[idx[61]:, a] = 108.0                       # results filed after the close of day 60
    close.loc[idx[62]:, a] = 110.16
    close.loc[idx[80]:, b] = 95.0                        # results filed at 11:00 on day 80
    p = dataclasses.replace(p, close=close, volume=pd.DataFrame(1000.0, index=idx, columns=cols),
                            traded=pd.DataFrame(True, index=idx, columns=cols))
    # the board-meeting intimation said day 60 for A; the filing time moves the reaction to day 61
    upsert(conn, "alpha.corporate_event", [{"source": "nse_board_meetings", "instrument_id": a, "event_type": "results",
                                            "event_date": idx[60].date(), "detail": None,
                                            "knowable_at": dt.datetime.combine(idx[45].date(), dt.time(17), tzinfo=IST)}],
           key=("source", "instrument_id", "event_type", "event_date"))
    filings = [(a, idx[60].date(), dt.time(17, 5)), (b, idx[80].date(), dt.time(11, 0))]
    upsert(conn, "alpha.corporate_event", [{"source": "filing", "instrument_id": i, "event_type": "results_filed", "event_date": d,
                                            "detail": None, "knowable_at": dt.datetime.combine(d, t, tzinfo=IST)} for i, d, t in filings],
           key=("source", "instrument_id", "event_type", "event_date"))
    ear = earnings_features(conn, p)["earn_ear"]
    assert np.isnan(ear[a].iloc[61])                                   # the reaction was not complete at day 61's close
    assert ear[a].iloc[62] == pytest.approx(0.10)                      # days 61 + 62 (0.08 + 0.02), not 60 + 61 (= 0.08)
    assert ear[b].iloc[81] == pytest.approx(-0.05)                     # filed intraday: day 80 is day 0
