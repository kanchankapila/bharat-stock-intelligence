"""The four agents run after midnight IST (00:45-02:10), so the wall-clock date is already the NEXT
calendar day. Each must label its rows with the trading day whose close it just processed
(as_of.logical_trading_date), never datetime.now()/date.today() (AF-20261217-11)."""
import ast
import pathlib

AGENTS = sorted(pathlib.Path(__file__).parent.glob("*_agent.py"))


def _calls(tree):
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name):
                out.add(f"{f.value.id}.{f.attr}")
            elif isinstance(f, ast.Name):
                out.add(f.id)
    return out


def test_the_scan_found_the_four_scheduled_agents():
    names = {p.name for p in AGENTS}
    assert {"auditor_agent.py", "optimizer_agent.py", "strategist_agent.py", "data_scientist_agent.py"} <= names


def test_agents_date_rows_by_trading_day_not_the_wall_clock():
    for p in AGENTS:
        calls = _calls(ast.parse(p.read_text(encoding="utf-8")))
        assert "logical_trading_date" in calls, f"{p.name} does not use logical_trading_date"
        assert not {"datetime.now", "date.today", "datetime.today"} & calls, f"{p.name} reads the wall clock"
