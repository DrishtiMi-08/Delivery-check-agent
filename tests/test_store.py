"""The chat survives a restart, STOP is remembered and there is only one live chat per delivery."""
from datetime import date, timedelta
import pytest
from fastapi.testclient import TestClient
from app import jobs, services
from app.agent import Conversation
from app.main import app
from app.store import SqliteStore
from app.tms import TMSError

NDR = {"ndr_id": "N1", "awb": "A1", "brand": "Plum", "reason_code": "CUSTOMER_NOT_REACHABLE", "cod_amount": 499,
       "customer": {"name": "Asha Rao", "phone": "9000000000", "preferred_language": None},
       "address": {"city": "Pune"}, "items": [{"name": "Kurta"}]}

class FakeTMS:
    def __init__(self): self.writes, self.down = [], False
    def get_ndr(self, awb): return NDR
    def shipment(self, awb): return {"opted_out": False}
    def write(self, ndr, action, payload):
        if self.down: raise TMSError("down")
        self.writes.append(action)

@pytest.fixture
def setup(tmp_path, monkeypatch):
    tms = FakeTMS()
    path = tmp_path / "test.db"
    monkeypatch.setenv("EVAL_HOOKS", "1")
    monkeypatch.setattr(services, "store", SqliteStore(path))
    monkeypatch.setattr(services, "client_for", lambda key: tms)
    return TestClient(app), tms, path

def start(api):
    return api.post("/api/eval/conversations", json={"awb": "A1", "tms_api_key": "k"})

def send(api, conversation_id, text):
    return api.post(f"/api/eval/conversations/{conversation_id}/messages", json={"text": text}).json()["messages"]

def test_chat_continues_after_restart(setup, monkeypatch):
    api, tms, path = setup
    chat = start(api).json()["conversation_id"]
    send(api, chat, "deliver today evening")
    monkeypatch.setattr(services, "store", SqliteStore(path))       # same file, new object
    send(api, chat, "yes")
    assert tms.writes == ["reattempt"]
    assert any("saved in TMS" in event["text"] for event in services.store.timeline("A1"))

def test_one_live_chat_per_delivery(setup):
    api, _, _ = setup
    assert start(api).json()["conversation_id"] == start(api).json()["conversation_id"]

def test_missed_opt_out_is_remembered_and_retried(setup):
    api, tms, _ = setup
    chat = start(api).json()["conversation_id"]
    tms.down = True
    send(api, chat, "STOP")
    assert start(api).status_code == 409 and tms.writes == []
    tms.down = False
    jobs.retry_opt_outs()
    jobs.retry_opt_outs()
    assert tms.writes == ["opt-out"]

def test_late_yes_cannot_book_a_past_day():
    tms, now = FakeTMS(), [date(2026, 12, 21)]
    chat = Conversation(NDR, tms, today=lambda: now[0])
    chat.receive("deliver today evening")
    now[0] += timedelta(days=1)
    chat.receive("yes")
    assert tms.writes == [] and chat.state == "open"