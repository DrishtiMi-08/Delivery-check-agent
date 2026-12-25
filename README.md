
# Delivery check agent

Chat agent that follows up on failed cash-on-delivery orders and updates the courier system (TMS).

## Setup (Windows PowerShell)
```
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run
Put `ndr_events.jsonl` from the pilot pack in `data/`.

Terminal 1, mock TMS:
```
uvicorn mock.tms:app --port 9000
```
Terminal 2, app:
```
$env:EVAL_HOOKS="1"
uvicorn app.main:app --port 8000
```

## Test
```
python -m pytest -q
python eval.py data/sample_conversations.jsonl
```

## Status
Done: chat flow in four languages, confirm before writing, TMS client with retries,
rate limit and idempotency keys, mock TMS.

Not yet: reminder, database, timeline, ops console, masking, polling and pagination,
AI model, deployment.

## Assumption
Sundays don't count towards the 3-day re-attempt window.

## AI usage log
- 24 Dec: Claude generated the initial code, structure, tests and this README

-Working Test Case
<img width="1591" height="305" alt="image" src="https://github.com/user-attachments/assets/ef6ffe14-31fe-40c3-b6a5-ded63dcaa939" />
<img width="1591" height="305" alt="image" src="https://github.com/user-attachments/assets/56940e99-75fe-4493-8e0e-d9b8e8637c4b" />
