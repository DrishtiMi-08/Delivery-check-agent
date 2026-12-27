from app import jobs, services
from tests.test_store import setup     # noqa: F401 (setup is a fixture)

def test_agent_contacts_once_without_anyone_clicking(setup, monkeypatch):
    _, tms, _ = setup
    monkeypatch.setenv("TMS_API_KEY", "k")
    ndr = tms.get_ndr("A1")
    monkeypatch.setattr(tms, "list_ndrs", lambda page: {"data": [ndr]}, raising=False)
    jobs.auto_contact()
    jobs.auto_contact()
    assert len(services.store.all_chats()) == 1
