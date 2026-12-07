"""Run PyneCore strategies over the exported bars and record LONG holding spells.

Runs in the separate PyneCore venv (never backend-python/venv). Needs no database or secrets.

    python -I run_strategies.py <bars.pkl> <corpus_dir> <results_dir> [--limit-symbols K] [--only NAME ...]

One JSON file per strategy in <results_dir>, so an interrupted run resumes where it stopped.
Sizing and costs are neutralised here; analyze.py charges costs from the fill prices.
"""
import argparse
import json
import pickle
import sys
import time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("bars")
ap.add_argument("corpus")
ap.add_argument("results")
ap.add_argument("--limit-symbols", type=int)
ap.add_argument("--only", nargs="*")
ap.add_argument("--budget", type=float, default=240.0, help="seconds per strategy before it is dropped")
ap.add_argument("--shard", default="0/1", help="i/n: take every n-th strategy starting at i")
args = ap.parse_args()
for stream in (sys.stdout, sys.stderr):  # some scripts print emoji alerts; cp1252 consoles reject them
    stream.reconfigure(encoding="utf-8", errors="replace")

corpus = Path(args.corpus).resolve()
scripts = corpus / "scripts"
sys.path.insert(0, str(scripts))  # for `lib.<Publisher>...` imports

from pynecore.core.script_runner import ScriptRunner  # noqa: E402
from pynecore.core.syminfo import SymInfo  # noqa: E402
from pynecore.types.ohlcv import OHLCV  # noqa: E402

NSE_TOML = """[symbol]
prefix = "NSE"
description = "NSE equity"
ticker = "STOCK"
currency = "INR"
period = "1D"
type = "stock"
mintick = 0.05
pricescale = 100
minmove = 5
pointvalue = 1.0
mincontract = 1.0
timezone = "Asia/Kolkata"
session = "regular"
volumetype = "base"
""" + "".join(
    f'\n[[opening_hours]]\nday = {d}\nstart = "09:15:00"\nend = "15:30:00"\n'
    f'\n[[session_starts]]\nday = {d}\ntime = "09:15:00"\n'
    f'\n[[session_ends]]\nday = {d}\ntime = "15:30:00"\n'
    for d in range(5))

SETTINGS = dict(initial_capital=1_000_000_000, default_qty_type="fixed", default_qty_value=1,
                commission_value=0, slippage=0, margin_long=0, margin_short=0,
                process_orders_on_close=False, calc_on_every_tick=False, calc_on_order_fills=False,
                use_bar_magnifier=False)

out = Path(args.results)
out.mkdir(parents=True, exist_ok=True)
toml = out / "_nse.toml"
toml.write_text(NSE_TOML)
syminfo = SymInfo.load_toml(toml)

with open(args.bars, "rb") as f:
    raw = pickle.load(f)
symbols = list(raw)[: args.limit_symbols]
data = {s: [OHLCV(*row) for row in raw[s]] for s in symbols}


def excluded(path: Path) -> str | None:
    text = path.read_text(encoding="utf-8")
    if "lookahead_on" in text:
        return "lookahead_on"
    if "request.security" in text:
        return "request.security"
    return None


def spells(path: Path, bars) -> list:
    runner = ScriptRunner(path, bars, syminfo, settings=dict(SETTINGS), update_syminfo_every_run=True)
    trades = []
    for res in runner.run_iter(copy_results=False):
        if len(res) < 3:
            raise RuntimeError("not a strategy")
        trades.extend((t.entry_time, t.entry_price, t.exit_time, t.exit_price, t.sign) for t in res[2])
    position = runner.script.position
    trades.extend((t.entry_time, t.entry_price, None, None, t.sign) for t in position.open_trades)
    # long only; overlapping pyramid entries / partial exits collapse into one holding spell
    longs = sorted((t for t in trades if t[4] > 0), key=lambda t: t[0])
    merged = []
    for entry_t, entry_p, exit_t, exit_p, _ in longs:
        if merged and (merged[-1][2] is None or entry_t < merged[-1][2]):
            last = merged[-1]
            if last[2] is not None and (exit_t is None or exit_t > last[2]):
                last[2], last[3] = exit_t, exit_p
            continue
        merged.append([entry_t, entry_p, exit_t, exit_p])
    return merged


names = sorted(p for p in scripts.glob("strategy_*.py"))
if args.only:
    names = [p for p in names if any(o in p.stem for o in args.only)]
i, n = (int(x) for x in args.shard.split("/"))
names = names[i::n]

for k, path in enumerate(names, 1):
    target = out / f"{path.stem}.json"
    if target.exists():
        continue
    started = time.monotonic()
    result = {"strategy": path.stem, "symbols": {}, "errors": 0}
    reason = excluded(path)
    if reason:
        result["skipped"] = reason
    else:
        for s in symbols:
            try:
                result["symbols"][s] = spells(path, data[s])
            except KeyboardInterrupt:
                raise
            except BaseException as e:  # third-party script; record and move on
                result["errors"] += 1
                result["last_error"] = f"{type(e).__name__}: {e}"[:300]
                if result["errors"] >= 5 and not result["symbols"]:
                    result["skipped"] = "error"
                    break
            if time.monotonic() - started > args.budget:
                result["skipped"] = "over time budget"
                break
    result["seconds"] = round(time.monotonic() - started, 1)
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(result))
    tmp.replace(target)
    print(f"[{k}/{len(names)}] {path.stem} {result.get('skipped', 'ok')} {result['seconds']}s "
          f"errors={result['errors']}", flush=True)
