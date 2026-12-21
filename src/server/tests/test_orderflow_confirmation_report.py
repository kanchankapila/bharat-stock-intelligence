"""The frozen rule of docs/audits/2026-12-21-orderflow-confirmation-preregistration.md (AF-20261221-07)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "scripts"))
from orderflow_confirmation_report import evaluate, report  # noqa: E402

DAY = "2027-01-04"


def name_day(symbol, share_sign, day_return, minutes=60):
    buy, sell = (2, 1) if share_sign > 0 else (1, 2)
    times = [f"{9 + (15 + i) // 60:02d}:{(15 + i) % 60:02d}" for i in range(minutes)]
    rows = [(symbol, DAY, t, buy, sell, 100.0) for t in times]
    if times[-1] != "10:14":
        rows.append((symbol, DAY, "10:14", buy, sell, 100.0))
        rows.pop(0)
    rows.append((symbol, DAY, "15:14", 0, 0, 100.0 * (1 + day_return)))
    return rows


def test_statistic_is_buy_split_minus_hold_split_and_thin_names_do_not_count():
    minutes = (
        name_day("BC", 1, 0.02) + name_day("BN", -1, -0.01) + name_day("HC", 1, 0.01) + name_day("HN", -1, 0.0)
        + name_day("THIN", 1, 0.50, minutes=49)
    )
    ratings = {(DAY, s): c for s, c in
               [("BC", "Strong Buy"), ("BN", "Buy"), ("HC", "Hold"), ("HN", "Hold"), ("THIN", "Buy")]}
    ratios = {(s, DAY): 1.0 for s in ("BC", "BN", "HC", "HN")}
    ratios[("BC", DAY)] = 1.10
    same_day, next_day = evaluate(minutes, ratings, ratios)[DAY]
    assert same_day == pytest.approx(0.02)
    assert next_day == pytest.approx((1.02 * 1.10 - 1 - -0.01) - 0.01)


def test_a_date_missing_one_of_the_four_groups_is_not_usable():
    minutes = name_day("BC", 1, 0.02) + name_day("BN", -1, -0.01) + name_day("HC", 1, 0.01)
    ratings = {(DAY, "BC"): "Buy", (DAY, "BN"): "Buy", (DAY, "HC"): "Hold"}
    assert evaluate(minutes, ratings, {}) == {}


def test_nothing_is_read_before_sixty_dates():
    few = {f"2027-01-{d:02d}": (0.01, 0.01) for d in range(1, 29)}
    text = report(few)
    assert "28 of 60" in text and "t=" not in text
    many = {f"d{d:03d}": (0.01 + 0.001 * (d % 3), None) for d in range(70)}
    assert "n=60" in report(many)
