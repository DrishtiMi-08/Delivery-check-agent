from datetime import datetime, timedelta, timezone
from app import jobs, services
from tests.test_store import setup, start, send     # noqa: F401 (setup is a fixture)

def test_console_takeover_and_metrics(setup, monkeypatch):
    api, tms, _ = setup
    monkeypatch.setenv("CONSOLE_TOKEN", "t")
    monkeypatch.setenv("TMS_API_KEY", "k")
    head = {"X-Console-Token": "t", "X-Console-User": "ops"}
    assert api.get("/api/console/chats").status_code == 401
    chat = api.post("/api/console/chats", json={"awb": "A1"}, headers=head).json()["conversation_id"]
    api.post(f"/api/console/chats/{chat}/takeover", json={}, headers=head)
    assert send(api, chat, "cancel the order") == [] and tms.writes == []
    api.post(f"/api/console/chats/{chat}/agent", json={"text": "Hello"}, headers=head)
    assert api.get("/api/console/chats", headers=head).json()["metrics"]["contacted"] == 1
    assert api.get("/console").status_code == 200

def test_one_reminder_then_handoff(setup):
    api, _, _ = setup
    chat = start(api).json()["conversation_id"]
    later = datetime.now(timezone.utc) + timedelta(hours=3)
    jobs.send_reminders(now=later, wait_minutes=60)
    jobs.send_reminders(now=later + timedelta(hours=3), wait_minutes=60)
    jobs.send_reminders(now=later + timedelta(hours=6), wait_minutes=60)
    data = services.store.load(chat)[1]
    assert data["state"] == "handoff" and data["timeline"].count(["system", "reminder sent"]) == 1
