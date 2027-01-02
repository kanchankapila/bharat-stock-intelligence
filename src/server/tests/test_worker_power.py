"""The battery reading on the engine worker's /health, which n8n's laptop power alerts use. Needs no database."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
import worker_service


@pytest.mark.parametrize("ac_line, flag, percent, expected", [
    (1, 8, 100, {"plugged": True, "percent": 100}),
    (0, 0, 42, {"plugged": False, "percent": 42}),
    (0, 2, 255, {"plugged": False, "percent": None}),
    (255, 0, 42, None),
    (1, 128, 255, None),
    (1, 255, 255, None),
])
def test_windows_power_status_is_decoded(ac_line, flag, percent, expected):
    assert worker_service.decode_power_status(ac_line, flag, percent) == expected


def test_health_carries_the_power_reading(monkeypatch):
    def refuse():
        raise RuntimeError("no database")

    monkeypatch.setattr(worker_service, "connect", refuse)
    monkeypatch.setattr(worker_service, "laptop_power", lambda: {"plugged": False, "percent": 42})
    assert worker_service.health_check()["power"] == {"plugged": False, "percent": 42}


@pytest.mark.skipif(sys.platform == "win32", reason="reads the real battery there")
def test_no_reading_away_from_windows():
    assert worker_service.laptop_power() is None


@pytest.mark.skipif(sys.platform != "win32", reason="needs the Windows call")
def test_real_reading_on_windows():
    power = worker_service.laptop_power()
    assert power is None or (isinstance(power["plugged"], bool) and (power["percent"] is None or 0 <= power["percent"] <= 100))
