import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from fii_dii_backfill import parse_tradebrains_rows


def test_maps_and_merges_fii_dii_by_date():
    fii = [{"date": "18-06-2026", "equity_gross_purchase": 13328.7, "equity_gross_sales": 15135.29,
            "equity_net_investment": -1806.59}]
    dii = [{"date": "18-06-2026", "buy_value": 16163.18, "sell_value": 12646.37, "net_value": 3516.81}]
    rows = parse_tradebrains_rows(fii, dii)
    assert len(rows) == 1
    r = rows[0]
    assert r["date"] == "2026-06-18"          # DD-MM-YYYY -> YYYY-MM-DD
    # NSDL's figure, a different series from the NSE one fii_net holds (AF-20261228-04).
    assert r["fii_equity"] == -1806.59 and not {"fii_net", "fii_buy", "fii_sell"} & r.keys()
    assert r["dii_net"] == 3516.81 and r["dii_buy"] == 16163.18 and r["dii_sell"] == 12646.37


def test_dii_only_date_still_emitted_with_null_fii():
    rows = parse_tradebrains_rows([], [{"date": "01-11-2023", "buy_value": 100.0, "sell_value": 90.0, "net_value": 10.0}])
    assert len(rows) == 1
    assert rows[0]["date"] == "2023-11-01" and rows[0]["dii_net"] == 10.0 and rows[0]["fii_equity"] is None


def test_a_rerun_leaves_nse_figures_alone_whoever_delivered_them(pg_db_conn, monkeypatch):
    """AF-20261228-04: the 2026-09-17 rerun put NSDL figures over NSE's. Trendlyne rows carry NSE's too."""
    import fii_dii_backfill as m
    for d, src in (("2024-06-27", "trendlyne"), ("2024-06-28", "NSE"), ("2024-07-01", "investsights")):
        pg_db_conn.execute("INSERT INTO fii_dii_flow (date, fii_net, dii_net, source) VALUES (?, 10, 5, ?)", (d, src))
    pg_db_conn.commit()
    days = ("27-06-2024", "28-06-2024", "01-07-2024", "02-07-2024")
    monkeypatch.setattr(m, "_fetch_all", lambda url: [
        {"date": d, "equity_gross_purchase": 1, "equity_gross_sales": 1, "equity_net_investment": 99, "buy_value": 1, "sell_value": 1, "net_value": 7}
        for d in days])
    m.run()
    got = {str(r[0])[:10]: tuple(r)[1:] for r in pg_db_conn.execute("SELECT date, fii_net, fii_equity, dii_net, source FROM fii_dii_flow").fetchall()}
    assert got == {"2024-06-27": (10, None, 5, "trendlyne"), "2024-06-28": (10, None, 5, "NSE"),
                   "2024-07-01": (10, 99, 7, "tradebrains"), "2024-07-02": (None, 99, 7, "tradebrains")}
