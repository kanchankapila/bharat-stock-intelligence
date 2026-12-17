"""Proves closed_at_high_shadow.build_frame reproduces the study's counts (AF-20261217-12). Read-only.

Expected (rule_robustness.py): Rs 25 cr+ 1,206 trades on 586 event-days; Rs 5 cr+ 2,780 on 904.
Run from the repo root: backend-python/venv/Scripts/python.exe research/out/af-20261217-12/replicate.py
"""
import sys

sys.path.insert(0, "src/server")
import closed_at_high_shadow as cah  # noqa: E402
from db_compat import connect  # noqa: E402

con = connect()
f = cah.build_frame(cah.load_bhav(con, "2021-01-01"))
con.close()
f = f[f.date <= "2026-12-16"]
t = f[f.event & f.d1_ok & (f.gap1 < cah.PROTOCOL["entry"]["max_gap"]) & f.oo.notna()]
got = {"25": (int(t.tier25.sum()), int(t[t.tier25].date.nunique())), "5": (len(t), int(t.date.nunique()))}
want = {"25": (1206, 586), "5": (2780, 904)}
print("got", got, "want", want)
sys.exit(0 if got == want else 1)
