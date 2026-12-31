"""AF-20261229-12: blank mutual-fund holdings where the vendor added several quarters together (LUPIN 43.7%, all DIIs 23.7%).

repair_field_meanings.py blanked these from 2026-11-20 only; the nightly fill then copied the older wrong value forward again.
This clears the whole run from 2026-10-30, the first session that carried it, so the fill has nothing wrong left to copy.

The stocks are named, not computed: on 2026-12-30 the vendor's own promoters + FII + DII for each of them exceeded 100%, and
its fund figure equalled ours. A rule on our columns alone also catches real increases (LICI 0.84% to 5.5%).

    python scripts/repair/repair_mf_holdings_tripled.py [--rest]            # dry-run
    ... --apply --dump-path <file>
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402

FIRST = (
    "AMBER APOLLOTYRE BATAINDIA BHARTIARTL BHARTIHEXA CMSINFO CONCOR DCMSHRIRAM DELHIVERY DEVYANI EDELWEISS EMCURE "
    "ERIS FINEORG FORTIS GATEWAY GICRE GLENMARK GRINFRA HEROMOTOCO HGINFRA HOMEFIRST ICICIGI IEX INDIAMART INDOCO "
    "INGERRAND IRB JSWINFRA LUPIN MEDANTA NEOGEN PETRONET PNBHOUSING POLYMED SANDHAR SFL SIS SUPREMEIND TATACONSUM "
    "TCI TEAMLEASE THOMASCOOK UNIONBANK UNOMINDA "
).split()
# Found on 2026-12-30 by asking the vendor about every suspect stock; written only with --rest.
REST = (
    "ACE ANUP BAJAJHCARE BORORENEW BUTTERFLY CPPLUS E2E EMMVEE EMUDHRA FIBERWEB FILATEX GENUSPOWER GODREJIND "
    "GOODLUCK GREAVESCOT GREENLAM GRWRHITECH IDEAFORGE IKIO JSLL JSWDULUX LLOYDSENT NPST OILCOUNTUB PACEDIGITK "
    "PASUPTAC RAYMOND RVNL S&SPOWER SAATVIKGL SBCL SHRJAGP STLNETWORK STOVEKRAFT TATAINVEST THEJO TRACXN TREL "
    "VENTIVE VIDYAWIRES VIMTALABS "
    "GUJTHEM "  # 2026-12-31: three times the vendor's corrected 9.63; it has no row in stock_mf_holdings, so plan() names that figure
).split()


def plan(conn, rest: bool = False):
    symbols = REST if rest else FIRST
    # 1.5: a tripled figure is about three times the June quarter; a later correct reading of the same stock is not.
    where = (f"symbol IN ({','.join('?' * len(symbols))}) AND date >= '2026-10-30' AND mf_holding_pct > 1.5 * COALESCE("
             "(SELECT p.mf_holding_pct FROM stock_mf_holdings p WHERE p.symbol = technical_signals.symbol AND p.date < '2026-10-30' "
             "ORDER BY p.date DESC LIMIT 1), CASE symbol WHEN 'GUJTHEM' THEN 9.63 ELSE 0 END)")
    return [Op("mutual fund holding", "blank", f"SELECT count(*) FROM technical_signals WHERE {where}",
               f"UPDATE technical_signals SET mf_holding_pct = NULL, mf_chg_vs_prev = NULL WHERE {where}", tuple(symbols))], []


if __name__ == "__main__":
    ap = parser(__doc__)
    ap.add_argument("--rest", action="store_true", help="the second list of stocks")
    args = ap.parse_args()
    raise SystemExit(run(args, None, lambda conn: plan(conn, args.rest)))
