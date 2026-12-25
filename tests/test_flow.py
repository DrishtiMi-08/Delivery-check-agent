import json, os
from datetime import date
import pytest

NDR = {"ndr_id": "N1", "awb": "A1", "brand": "Plum", "reason_code": "CUSTOMER_NOT_REACHABLE", "cod_amount": 499,
       "customer": {"name": "Asha Rao", "preferred_language": None}, "address": {"city": "Pune"},
       "items": [{"name": "Kurta"}]}

class FakeTMS:
    def __init__(self): self.writes = []
    def write(self, ndr, action, payload): self.writes.append((action, payload))
    def serviceable(self, pin): return not pin.startswith("99")

def convo(today=date(2026, 12, 21)):                    # a Monday
    from app.agent import Conversation
    tms = FakeTMS()
    return Conversation(NDR, tms, today=lambda: today), tms

def test_writes_only_after_yes():
    c, tms = convo()
    c.receive("Main ghar pe nahi tha, parso subah theek hai")
    assert tms.writes == []
    c.receive("Haan sahi hai")
    assert tms.writes[0][1]["date"] == "2026-12-23" and tms.writes[0][1]["slot"] == "morning"

def test_stop_is_opt_out_but_abuse_is_not():
    c, tms = convo()
    c.receive("stop wasting my time")
    assert tms.writes == []
    c.receive("STOP")
    assert tms.writes == [("opt-out", {})] and c.receive("hello") == []

def test_never_sunday():
    c, tms = convo(today=date(2026, 12, 26))            # Saturday
    c.receive("deliver tomorrow evening")
    assert c.state == "open" and tms.writes == []

def test_bad_pincode_rejected():
    c, tms = convo()
    c.receive("Wrong address. Flat 1, MG Road, pincode 990001")
    assert c.state == "open" and tms.writes == []

def test_lost_response_does_not_double_book():
    """Real client against the mock: the write lands, every response but the last is lost."""
    from fastapi.testclient import TestClient
    import random
    os.environ["NDR_FILE"] = os.devnull
    from mock import tms as mock
    from app.tms import TMS
    mock.writes.clear(); mock.seen.clear()
    rolls = iter([0.9, 0.0, 0.9, 0.0, 0.9, 0.9])          # ok, lost, ok, lost, ok, ok
    original, random.random = random.random, lambda: next(rolls)
    try:
        TMS("", "k", http=TestClient(mock.app), sleep=lambda s: None).write(NDR, "rto", {"reason": "x"})
    finally:
        random.random = original
    assert len(mock.writes) == 1

def test_sunday_is_not_counted():
    c, tms = convo(today=date(2026, 12, 25))            # Friday
    c.receive("deliver on Tuesday morning")             # Sat, Mon, Tue = 3 days
    c.receive("yes")
    assert tms.writes[0][1]["date"] == "2026-12-29"

def test_fourth_day_rejected():
    c, tms = convo(today=date(2026, 12, 25))
    c.receive("deliver on Wednesday morning")
    assert c.state == "open" and tms.writes == []

def test_stop_is_honoured_when_tms_is_down():
    from app.tms import TMSError
    c, tms = convo()

    def down(*args):
        raise TMSError("down")

    tms.write = down
    c.receive("STOP")
    assert c.state == "opted_out" and not c.opt_out_synced
    assert c.receive("hello") == []