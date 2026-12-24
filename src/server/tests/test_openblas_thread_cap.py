import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize("launch", ["script", "module"])
def test_stdio_server_caps_openblas_threads(launch):
    """Uncapped, numpy reserves ~32 MB per CPU thread: 545 MB per idle server instead of 95 MB, and an
    agent host keeps several alive (measured 2026-12-24). The cap must be set before numpy loads."""
    server_dir = Path(__file__).resolve().parents[1]
    target = (f"runpy.run_path(r'{server_dir / 'mcp' / 'bharat_mcp_stdio.py'}', run_name='__main__')" if launch == "script"
              else "runpy.run_module('mcp.market_intelligence_mcp', run_name='__main__')")
    code = ("import os, runpy, sys, builtins\n"
            "real = builtins.__import__\n"
            "def spy(name, *a, **k):\n"
            "    if name.split('.')[0] == 'numpy' and 'numpy' not in sys.modules:\n"
            "        print('CAP', os.environ.get('OPENBLAS_NUM_THREADS'), file=sys.stderr); os._exit(0)\n"
            "    return real(name, *a, **k)\n"
            f"builtins.__import__ = spy; sys.argv = ['x']; {target}\n")
    env = {k: v for k, v in os.environ.items() if k != "OPENBLAS_NUM_THREADS"}
    env["PYTHONPATH"] = str(server_dir)
    out = subprocess.run([sys.executable, "-c", code], env=env, cwd=server_dir, stdin=subprocess.DEVNULL,
                         capture_output=True, text=True, timeout=120)
    assert "CAP 2" in out.stderr, out.stderr[-800:]


def test_the_test_run_itself_caps_openblas_threads():
    cap = os.environ.get("OPENBLAS_NUM_THREADS")
    assert cap
