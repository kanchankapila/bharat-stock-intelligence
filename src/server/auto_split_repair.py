"""Scheduled entry for the TEJ-confirmed split/bonus repair (AF-20261211-03, owner decision 2026-12-12).

A symbol is back-adjusted only when every action its bars show is a clean split/bonus that TEJ lists
at the same factor; the rest is left for `scripts/repair/repair_unadjusted_splits.py` by hand. It takes
the newest verified nightly dump itself and refuses (exit 2) when there is none within 24 hours."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts", "repair"))
from repair_unadjusted_splits import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main(["--auto", "--apply"] + sys.argv[1:]))
