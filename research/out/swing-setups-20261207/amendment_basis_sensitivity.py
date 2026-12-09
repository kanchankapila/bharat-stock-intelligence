"""Amendment 2026-12-08 (descriptive; cannot change a frozen verdict): basis sensitivity (AF-20261208-22).

The frozen run_study.py re-run with every window touching a zero-volume bar or a >=10% basis transition in the
Mac LOCAL-PANEL removed from events AND benchmark. Outputs go to amendment_basis_sensitivity_result.* only.

Usage (repo root): backend-python/venv/bin/python research/out/swing-setups-20261207/amendment_basis_sensitivity.py --index-symbol NIFTY50
"""
import importlib.util
import pathlib
import sys

from dotenv import load_dotenv

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
load_dotenv(ROOT / ".env", override=False)
sys.path.insert(0, str(HERE.parent / "basis-scan-20261208"))
import basis_exclusion as BX  # noqa: E402

spec = importlib.util.spec_from_file_location("run_study", HERE / "run_study.py")
rs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rs)


class _Redirect:
    def __truediv__(self, name):
        return HERE / name.replace("result.", "amendment_basis_sensitivity_result.")


rs.HERE = _Redirect()
rs.per_symbol, stats = BX.filtered(rs.per_symbol, rs.HORIZONS, BX.break_flags())
rs.main()
line = f"BASIS SENSITIVITY: events dropped {stats['events_dropped']}, kept {stats['events_kept']} (all horizons)"
with open(HERE / "amendment_basis_sensitivity_result.txt", "a") as fh:
    fh.write("\n" + line + "\n")
print(line)
