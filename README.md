# NDR rescue agent: Part 1 (core flow)

    pip install -r requirements.txt
    python -m pytest -q
    python eval.py data/sample_conversations.jsonl

Run it (two terminals). Copy the pack's .jsonl files into data/ first.

    uvicorn mock.tms:app --port 9000
    EVAL_HOOKS=1 uvicorn app.main:app --port 8000

Set TMS_URL to use the real sandbox. The mock's response shapes are assumptions from the docs page.

Not built yet: reminder, database, timeline API, ops console, LLM understanding, PII masking, webhook/polling.

## Where to add things
| To add | Change |
|---|---|
| A language | `app/messages/locales/<code>.json`, plus detection in `app/nlu/rules.py` |
| An LLM | a new class in `app/nlu/` with the methods in `base.py` |
| A database | a new class in `app/store/` with the methods of `MemoryStore` |
| A TMS action | `app/agent/actions.py`, messages, and when to propose it in `conversation.py` |
| A brand rule | `app/brands.py` |
| Ops console API | a new file in `app/api/`, included in `app/main.py` |
