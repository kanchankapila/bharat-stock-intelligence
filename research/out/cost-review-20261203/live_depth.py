"""Live NSE books for a random sample of non-F&O names by liquidity tier, plus an F&O sample. Read-only on the DB."""
import json, random, sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "src" / "server"))
from db_compat import connect
import nse_orderbook_depth_fetcher as f
from nse_filings_common import NseClient, NseBlocked, NseFetchError

c = connect(); c.execute("SET default_transaction_read_only = on")
adt = {r[0]: float(r[1]) / 1e7 for r in c.execute(
    "SELECT symbol, percentile_cont(0.5) WITHIN GROUP (ORDER BY close*volume) FROM stock_ohlcv "
    "WHERE date >= CURRENT_DATE - 30 AND date < CURRENT_DATE AND COALESCE(is_suspect,0)=0 AND close >= 20 "
    "GROUP BY symbol HAVING count(*) >= 15").fetchall()}
listed = {r[0] for r in c.execute("SELECT symbol FROM nse_universe_history WHERE series='EQ' AND date = "
                                  "(SELECT MAX(date) FROM nse_universe_history)").fetchall()}
fno = set(f.load_universe(c))
tiers = {"F&O": [s for s in fno if s in adt],
         "non-F&O ADT >= Rs50cr": [s for s in adt if s in listed - fno and adt[s] >= 50],
         "non-F&O Rs10-50cr": [s for s in adt if s in listed - fno and 10 <= adt[s] < 50],
         "non-F&O Rs1-10cr": [s for s in adt if s in listed - fno and 1 <= adt[s] < 10],
         "non-F&O < Rs1cr": [s for s in adt if s in listed - fno and adt[s] < 1]}
rng = random.Random(20261203)
sample = [(t, s) for t, names in tiers.items() for s in rng.sample(sorted(names), min(30, len(names)))]
print({t: len(n) for t, n in tiers.items()}, "sampled", len(sample))
client = NseClient(max_requests=len(sample) + 10, max_attempts=2, log_prefix="[COST]")
with open(HERE / "live_depth.jsonl", "w", encoding="utf-8") as out:
    for tier, s in sample:
        if not f.in_session(datetime.now(timezone.utc)):
            print("15:15 reached, stopping"); break
        try:
            p = client.get_json(f.URL.format(quote(s, safe="")))
        except NseBlocked as e:
            print("blocked", e); break
        except NseFetchError as e:
            print(s, e); continue
        row = f.parse_depth(p, s, datetime.now(timezone.utc))
        if row is None: continue
        row.update(tier=tier, adt_cr=adt[s])
        out.write(json.dumps(row, default=str) + "\n"); out.flush()
print("done")
