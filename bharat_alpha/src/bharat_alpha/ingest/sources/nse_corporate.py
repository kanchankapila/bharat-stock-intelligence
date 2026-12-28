"""NSE corporate sources: symbol changes and board meetings (results calendar).

knowable_at is the exchange BROADCAST time where the payload carries one — never the event
date. (A results date announced two weeks ahead is usable two weeks ahead.)

⚠ Field names for board meetings follow NSE's published JSON as last seen by the legacy repo
and were NOT re-probed from this build container (nseindia.com unreachable). The
live_datasource tests in tests/test_live_sources.py are the check.
"""
from __future__ import annotations

import csv
import datetime as dt
import io

import psycopg
from psycopg.types.json import Jsonb

from bharat_alpha.db import upsert
from bharat_alpha.ingest.base import Connector, Health
from bharat_alpha.ingest.http import HttpClient
from bharat_alpha.reference import SymbolResolver, apply_symbol_change
from bharat_alpha.timeutil import IST

SYMBOL_CHANGE_URL = "https://nsearchives.nseindia.com/content/equities/symbolchange.csv"
BOARD_MEETINGS_URL = "https://www.nseindia.com/api/corporate-board-meetings"
_JSON = {"Accept": "application/json, text/plain, */*"}


def _parse_dt(s: str | None) -> dt.datetime | None:
    s = (s or "").strip()
    for fmt in ("%d-%b-%Y %H:%M:%S", "%d-%b-%Y %H:%M", "%d-%b-%Y"):
        try:
            return dt.datetime.strptime(s, fmt).replace(tzinfo=IST)
        except ValueError:
            continue
    return None


def parse_symbol_changes(text: str) -> list[dict]:
    out = []
    for row in csv.reader(io.StringIO(text.lstrip("﻿"))):
        cells = [c.strip() for c in row]
        if len(cells) < 4 or cells[1].upper() in ("SM_KEY_SYMBOL", "OLD SYMBOL"):
            continue
        eff = _parse_dt(cells[3])
        if eff and cells[1] and cells[2]:
            out.append({"old": cells[1].upper(), "new": cells[2].upper(), "effective": eff.date()})
    return out


class NseSymbolChange(Connector):
    name = "nse_symbol_change"
    description = "NSE symbol rename history; links an instrument's history across renames"
    per_date = False
    dedupes_unchanged = True
    health = Health(table="alpha.symbol_history", date_column="valid_from", sparse=True,
                    warn_after_sessions=90, fail_after_sessions=10_000)

    def fetch(self, client: HttpClient, on: dt.date) -> str:
        resp = client.get(SYMBOL_CHANGE_URL, headers={"Referer": "https://www.nseindia.com/"})
        resp.raise_for_status()
        return resp.text

    def parse(self, raw: str, on: dt.date) -> list[dict]:
        return parse_symbol_changes(raw)

    def write(self, conn: psycopg.Connection, rows: list[dict], on: dt.date) -> int:
        n = 0
        known = SymbolResolver(conn)
        for r in sorted(rows, key=lambda x: x["effective"]):
            if r["effective"] > on:
                continue
            already = known.lookup(r["new"], r["effective"])
            old_iid = known.lookup(r["old"], r["effective"] - dt.timedelta(days=1))
            if old_iid is None or already == old_iid:
                continue
            apply_symbol_change(conn, r["old"], r["new"], r["effective"])
            known = SymbolResolver(conn)
            n += 1
        return n


def parse_board_meetings(payload: list[dict]) -> list[dict]:
    out = []
    for m in payload or []:
        sym = (m.get("bm_symbol") or "").strip().upper()
        event = _parse_dt(m.get("bm_date"))
        announced = _parse_dt(m.get("bm_timestamp")) or None
        purpose = (m.get("bm_purpose") or "").lower()
        if not sym or not event or announced is None:
            continue
        etype = "results" if ("result" in purpose or "financial" in purpose) else "board_meeting"
        out.append({"symbol": sym, "event_type": etype, "event_date": event.date(), "knowable_at": announced,
                    "detail": {"purpose": m.get("bm_purpose"), "desc": (m.get("bm_desc") or "")[:500]}})
    return out


class NseBoardMeetings(Connector):
    name = "nse_board_meetings"
    description = "NSE board-meeting intimations (results dates) with broadcast timestamps"
    health = Health(table="alpha.corporate_event", date_column="knowable_at", sparse=True,
                    scope_sql="source = 'nse_board_meetings'", warn_after_sessions=3)

    def fetch(self, client: HttpClient, on: dt.date) -> list[dict]:
        # NO date filter, deliberately. NSE's from_date/to_date filter `bm_date` -- the date the
        # meeting is HELD -- while what we want is the intimations BROADCAST recently, and those
        # are for meetings in the FUTURE. Asking for bm_date in [on-7d, on] is therefore empty by
        # construction: measured 2026-09-29, the filtered call returned 0 rows while the
        # unfiltered one returned 20, every bm_date among them in Oct/Nov. The unfiltered endpoint
        # is the recent-intimation feed; `parse` applies the point-in-time cut on bm_timestamp.
        resp = client.get(BOARD_MEETINGS_URL, params={"index": "equities"},
                          headers={**_JSON, "Referer": "https://www.nseindia.com/companies-listing/corporate-filings-board-meetings"})
        resp.raise_for_status()
        body = resp.json()
        return body.get("data", body) if isinstance(body, dict) else body

    def parse(self, raw: list[dict], on: dt.date) -> list[dict]:
        # Drop anything broadcast after `on`: the unfiltered feed is always "as of now", so a
        # backfill of an older date would otherwise import knowledge that session did not have.
        return [r for r in parse_board_meetings(raw) if r["knowable_at"].date() <= on]

    def write(self, conn: psycopg.Connection, rows: list[dict], on: dt.date) -> int:
        res = SymbolResolver(conn)
        out = []
        for r in rows:
            iid = res.lookup(r["symbol"], r["knowable_at"].date())
            if iid is not None:
                out.append({"source": self.name, "instrument_id": iid, "event_type": r["event_type"],
                            "event_date": r["event_date"], "knowable_at": r["knowable_at"], "detail": Jsonb(r["detail"])})
        # knowable_at is NOT updated on conflict: the first sighting is when it became known.
        return upsert(conn, "alpha.corporate_event", out, key=("source", "instrument_id", "event_type", "event_date"),
                      update=("detail",))
