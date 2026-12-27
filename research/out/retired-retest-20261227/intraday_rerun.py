"""Test 5 of docs/audits/2026-12-27-retired-models-retest-preregistration.md: the original study.py, held to its original dates."""
import datetime as dt
import importlib.util
import os

P = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'intraday-open-signals-20261126', 'study.py')
s = importlib.util.spec_from_file_location('study', P)
m = importlib.util.module_from_spec(s)
s.loader.exec_module(m)
END, load = dt.date(2026, 11, 26), m.load


def held():
    bars, sessions, *rest = load()
    sessions = [d for d in sessions if d <= END]
    return (bars[bars.d.isin(sessions)], sessions, *rest)


m.load = held
m.main()
