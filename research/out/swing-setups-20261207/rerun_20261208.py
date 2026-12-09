"""AF-20261208-21: re-run the frozen run_study.py unchanged, redirecting its two outputs to result_rerun_20261208.*.

Usage (repo root): backend-python/venv/bin/python research/out/swing-setups-20261207/rerun_20261208.py --index-symbol NIFTY
"""
import hashlib
import importlib.util
import pathlib
import sys
import time

from dotenv import load_dotenv

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
load_dotenv(ROOT / ".env", override=False)

for p in (ROOT / "src/server/price_setups.py", HERE / "run_study.py",
          ROOT / "src/server/signal_eval.py", ROOT / "src/server/indian_market_costs.py"):
    print(f"sha256 {p.relative_to(ROOT)} {hashlib.sha256(p.read_bytes()).hexdigest()}")


class _Redirect:
    def __truediv__(self, name):
        return HERE / name.replace("result.", "result_rerun_20261208.")


spec = importlib.util.spec_from_file_location("run_study", HERE / "run_study.py")
rs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rs)
rs.HERE = _Redirect()
t0 = time.time()
rs.main()
print(f"runtime_s {time.time() - t0:.1f}")
