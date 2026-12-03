import datetime as dt

import pytest

from bharat_alpha.ingest.sources.nse_equity_master import parse_equity_list

D0, D1, D2 = dt.date(2026, 1, 5), dt.date(2026, 3, 2), dt.date(2026, 6, 1)
HEADER = "SYMBOL,NAME OF COMPANY, SERIES, DATE OF LISTING, PAID UP VALUE, MARKET LOT, ISIN NUMBER, FACE VALUE\n"


def master(rows: list[tuple[str, str, str]]) -> str:
    return HEADER + "".join(f"{s},{n},EQ,05-JAN-2010,10,1,{i},10\n" for s, n, i in rows)


def _isins(conn) -> dict[int, str | None]:
    # read through a cursor: pandas renders a NULL in a text column as None or nan depending on version
    with conn.cursor() as cur:
        cur.execute("SELECT instrument_id, isin FROM alpha.instrument")
        return dict(cur.fetchall())


def _iid(conn, sym):
    from bharat_alpha.db import read_df
    return int(read_df(conn, "SELECT instrument_id FROM alpha.symbol_history WHERE symbol=%s", (sym,)).iloc[0, 0])


def test_parse_strips_padded_headers_and_requires_symbol_and_isin():
    rows = parse_equity_list(master([("ABC", "Abc Ltd", "INE000A01011")]))
    assert rows == [{"symbol": "ABC", "name": "Abc Ltd", "series": "EQ", "listing_date": dt.date(2010, 1, 5),
                     "isin": "INE000A01011", "face_value": 10.0}]
    with pytest.raises(ValueError):
        parse_equity_list("SYMBOL,NAME OF COMPANY\nABC,Abc Ltd\n")


def test_rename_merge_repoints_every_table_that_references_the_instrument(conn):
    """A merge used to repoint a hand-kept list of 6 tables; a row in any later table (external_fact,
    option_daily, fo_ban, ...) on the duplicate id made the DELETE fail its foreign key."""
    from bharat_alpha.db import read_df
    from bharat_alpha.reference import SymbolResolver, apply_symbol_change

    res = SymbolResolver(conn)
    old, new = res.resolve("OLDCO", D0), res.resolve("NEWCO", D1)
    with conn.cursor() as cur:
        cur.execute("""INSERT INTO alpha.external_fact(source, instrument_id, field, value, observed_date, knowable_at)
                       VALUES ('legacy:x', %s, 'f', 1.0, %s, now())""", (new, D1))
        # Same logical fact on both rename ids must deduplicate rather than abort the merge's
        # instrument_id UPDATE on external_fact_pkey.
        cur.execute("""INSERT INTO alpha.external_fact(source, instrument_id, field, value, observed_date, knowable_at)
                       SELECT source, %s, field, 2.0, observed_date, knowable_at
                         FROM alpha.external_fact WHERE instrument_id=%s""", (old, new))
        cur.execute("INSERT INTO alpha.fo_ban_day VALUES (%s, 1, 'nse_fo_secban', now())", (D1,))
        cur.execute("INSERT INTO alpha.fo_ban VALUES (%s, %s)", (D1, new))
    assert apply_symbol_change(conn, "OLDCO", "NEWCO", D1) == old
    facts = read_df(conn, "SELECT instrument_id, value FROM alpha.external_fact")
    assert facts.instrument_id.tolist() == [old]
    assert facts.value.tolist() == [2.0]  # surviving id's row wins
    assert read_df(conn, "SELECT instrument_id FROM alpha.fo_ban").instrument_id.tolist() == [old]
    assert read_df(conn, "SELECT count(*) n FROM alpha.instrument WHERE instrument_id=%s", (new,)).n[0] == 0


def test_rename_merge_cascades_resolved_outcome_with_its_prediction(conn):
    """A resolved prediction is a composite parent of outcome as well as an instrument child.

    This is the exact live ADANIGAS -> ATGL failure: changing prediction.instrument_id before
    its outcome used to violate the composite FK and roll the whole symbol-change ingest back.
    """
    from bharat_alpha.db import read_df
    from bharat_alpha.reference import SymbolResolver, apply_symbol_change

    res = SymbolResolver(conn)
    old, new = res.resolve("OLDCO", D0), res.resolve("NEWCO", D1)
    with conn.cursor() as cur:
        cur.execute("""INSERT INTO alpha.model
            (model_id, horizon, feature_set, label, params, train_start, train_end,
             cv_report, status, artifact_path)
            VALUES ('rename-test', 5, 'v1', 'y', '{}', %s, %s, '{}', 'candidate', 'none')""",
                    (D0, D1))
        cur.execute("""INSERT INTO alpha.prediction
            (model_id, as_of_date, instrument_id, horizon, score, rank_pct, member_scores)
            VALUES ('rename-test', %s, %s, 5, 0.1, 0.5, '{}')""", (D1, new))
        cur.execute("""INSERT INTO alpha.outcome
            (model_id, as_of_date, instrument_id, horizon, entry_date, exit_date,
             fwd_return, universe_mean, universe_median, excess_mean, exit_reason)
            VALUES ('rename-test', %s, %s, 5, %s, %s, 0.01, 0, 0, 0.01, 'horizon')""",
                    (D1, new, D1, D2))

    assert apply_symbol_change(conn, "OLDCO", "NEWCO", D1) == old
    assert read_df(conn, "SELECT instrument_id FROM alpha.prediction").instrument_id.tolist() == [old]
    assert read_df(conn, "SELECT instrument_id FROM alpha.outcome").instrument_id.tolist() == [old]


def test_rename_merge_cascades_session_outcome_with_its_pick(conn):
    """The next-session pick/outcome pair has the same composite-parent identity contract."""
    from bharat_alpha.db import read_df
    from bharat_alpha.reference import SymbolResolver, apply_symbol_change

    res = SymbolResolver(conn)
    old, new = res.resolve("OLDCO", D0), res.resolve("NEWCO", D1)
    with conn.cursor() as cur:
        cur.execute("""INSERT INTO alpha.session_pick
            (strategy, as_of_date, trade_date, instrument_id, score, rank, edge_status)
            VALUES ('rename-test', %s, %s, %s, 0.1, 1, 'unvalidated')""", (D0, D1, new))
        cur.execute("""INSERT INTO alpha.session_outcome
            (strategy, trade_date, instrument_id, oc_return, universe_oc, net_excess)
            VALUES ('rename-test', %s, %s, 0.01, 0, 0.01)""", (D1, new))

    assert apply_symbol_change(conn, "OLDCO", "NEWCO", D1) == old
    assert read_df(conn, "SELECT instrument_id FROM alpha.session_pick").instrument_id.tolist() == [old]
    assert read_df(conn, "SELECT instrument_id FROM alpha.session_outcome").instrument_id.tolist() == [old]


def test_master_attaches_isins_and_merges_a_rename_the_symbol_change_file_missed(conn):
    from bharat_alpha.db import read_df
    from bharat_alpha.ingest.base import run_connector
    from bharat_alpha.ingest.sources.nse_equity_master import NseEquityMaster
    from bharat_alpha.reference import SymbolResolver

    res = SymbolResolver(conn)
    res.resolve("OLDCO", D0)
    res.resolve("OLDCO", D1 - dt.timedelta(days=1))
    res.resolve("NEWCO", D1)                                  # rename not in symbolchange.csv: a second id
    res.resolve("LIVE1", D0)
    res.resolve("LIVE2", D0)
    res.resolve("LIVE2", D2)
    conn.commit()
    # day 1: OLDCO still listed under its old symbol -> ISINs attach, nothing merges
    assert run_connector(conn, NseEquityMaster(), D1 - dt.timedelta(days=1),
                         raw=master([("OLDCO", "Old Co", "INE111A01011"), ("LIVE1", "Live One", "INE222A01011")]))[0] == "success"
    assert _isins(conn)[_iid(conn, "OLDCO")] == "INE111A01011"
    # later: the same ISIN now listed as NEWCO -> the two ids are one company, merged into the older
    st = run_connector(conn, NseEquityMaster(), D2,
                       raw=master([("NEWCO", "New Co", "INE111A01011"), ("LIVE1", "Live One", "INE222A01011"),
                                   ("LIVE2", "Live Two", "INE222A01011")]))
    assert st[0] == "success"
    ids = read_df(conn, "SELECT DISTINCT instrument_id FROM alpha.symbol_history WHERE symbol IN ('OLDCO','NEWCO')")
    assert len(ids) == 1
    hist = read_df(conn, "SELECT symbol, valid_from, valid_to FROM alpha.symbol_history WHERE instrument_id=%s ORDER BY valid_from",
                   (int(ids.instrument_id[0]),))
    assert hist.symbol.tolist() == ["OLDCO", "NEWCO"] and hist.valid_to[0] == D1 - dt.timedelta(days=1)
    # an ISIN claimed by two instruments that traded at the SAME time is a conflict: nothing is merged or moved
    assert _iid(conn, "LIVE1") != _iid(conn, "LIVE2")
    assert _isins(conn)[_iid(conn, "LIVE2")] is None


def test_constituents_never_steals_an_isin_another_instrument_holds(conn):
    from bharat_alpha.db import read_df
    from bharat_alpha.ingest.base import run_connector
    from bharat_alpha.ingest.sources.nse_constituents import NseConstituents
    from bharat_alpha.reference import SymbolResolver

    res = SymbolResolver(conn)
    a = res.resolve("AAA", D0, isin="INE333A01011")
    b = res.resolve("BBB", D0)
    conn.commit()
    csv = "Company Name,Industry,Symbol,Series,ISIN Code\nB Ltd,Banks,BBB,EQ,INE333A01011\n"
    st = run_connector(conn, NseConstituents(), D0, raw=csv)
    assert st[0] == "success", read_df(conn, "SELECT detail FROM alpha.ingest_run ORDER BY run_id DESC LIMIT 1").detail[0]
    assert _isins(conn) == {a: "INE333A01011", b: None}
    assert read_df(conn, "SELECT sector FROM alpha.instrument WHERE instrument_id=%s", (b,)).sector[0] == "Banks"


ETF_HEADER = "Symbol,Underlying Asset,SecurityName,DateofListing,MarketLot,ISINNumber,FaceValue,ETF Underlying,Underlying Key\n"


def test_etf_list_keeps_only_fund_isins():
    from bharat_alpha.ingest.sources.nse_equity_master import parse_etf_list
    rows = parse_etf_list(ETF_HEADER + "NIFTYBEES,Nifty 50,NIPINDETFNIFTYBEES,08-Jan-02,1,INF204KB14I2,1,EQUITY,Nifty 50\n"
                                       "ODDROW,x,Odd Row,08-Jan-02,1,INE000A01011,1,EQUITY,x\n")
    assert [(r["symbol"], r["isin"]) for r in rows] == [("NIFTYBEES", "INF204KB14I2")]


def test_etfs_are_kept_out_of_the_universe(conn):
    """ETFs trade as EQ and are absent from EQUITY_L, so nothing marked them: on 2026-12-02, 130
    instruments with no ISIN cleared the Rs 1 cr turnover floor, led by SILVERBEES / GOLDBEES / LIQUIDBEES,
    and were ranked and benchmarked as stocks. NSE's ETF list gives each its fund (INF) ISIN."""
    from bharat_alpha.features import universe_mask
    from bharat_alpha.ingest.base import run_connector
    from bharat_alpha.ingest.sources.nse_bhavcopy import NseBhavcopy
    from bharat_alpha.ingest.sources.nse_equity_master import NseEtfMaster
    from bharat_alpha.marketdata import load_panel
    from bharat_alpha.sim import simulate

    sim = simulate(n_stocks=6, n_days=80, seed=5)
    for d in sim.dates:
        run_connector(conn, NseBhavcopy(), d, raw=sim.bhavcopies[d])
    conn.commit()
    fund = sorted(set(_isins(conn)))[0]
    sym = next(s for s, i in ((s, _iid(conn, s)) for s in [f"SIM00{k}" for k in range(6)]) if i == fund)
    before = universe_mask(load_panel(conn, sim.dates[0], sim.dates[-1]))
    assert before[fund].any()                                   # the sim names are all eligible somewhere
    st = run_connector(conn, NseEtfMaster(), sim.dates[-1],
                       raw=ETF_HEADER + f"{sym},Gold,SOME GOLD ETF,08-Jan-02,1,INF000A01019,1,GOLD,Gold\n")
    assert st[0] == "success"
    assert _isins(conn)[fund] == "INF000A01019"
    after = universe_mask(load_panel(conn, sim.dates[0], sim.dates[-1]))
    assert not after[fund].any()
    assert after.drop(columns=[fund]).equals(before.drop(columns=[fund]))   # nobody else moves
