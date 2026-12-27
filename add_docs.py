"""Writes README.md, ARCHITECTURE.md, docs/discovery.md and .env.example. Run once."""
from pathlib import Path

README = r'''# Delivery check agent

A chat agent that follows up on failed cash-on-delivery orders, agrees a fix with the customer and writes it back to the courier system (TMS).

**Live:** https://delivery-check-agent.onrender.com (free hosting, so the first load can take about a minute)

## Test login
Open `/console` and enter this password:

    PUT-YOUR-CONSOLE-PASSWORD-HERE

It is a demo password for synthetic sandbox data only.

## Try it
1. Click a failed delivery, then **Start chat**.
2. Reply as the customer: `cancel the order`, then `yes`. Or `tomorrow evening`, then `yes`.
3. **Take over** to reply as the ops team.

Re-attempts run from today to 3 days ahead. **Assumption:** Sundays are never offered and do not count towards the 3 days.

## Setup (Windows PowerShell)
    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt

Settings are read from environment variables (listed in `.env.example`).

    $env:TMS_URL="https://d2fx6o52qv8n2b.cloudfront.net"
    $env:TMS_API_KEY="your sandbox key"
    $env:CONSOLE_TOKEN="any password"
    $env:EVAL_HOOKS="1"
    uvicorn app.main:app --port 8000

To run without the sandbox, put `ndr_events.jsonl` in `data/`, start `uvicorn mock.tms:app --port 9000` and leave `TMS_URL` unset. The mock has no delivery list, so type an AWB in the console.

## Tests
    python -m pytest -q
    python eval.py data/sample_conversations.jsonl

The eval run scored 279/279. The rules were tuned on those same samples, so this is not a measure of accuracy on new messages.

## Feature status
| Feature | Status |
|---|---|
| Discovery note | Done: `docs/discovery.md` |
| TMS retries, rate limit, idempotent writes | Done |
| Pagination | Done in the console list |
| Automatic polling or webhook for new NDRs | Not built: chats start from the console or the eval hook |
| Chat in English, Hinglish, Hindi, Tamil | Done, rule based (no AI model) |
| Pincode serviceability check | Done |
| One reminder, then hand to ops | Done (`REMINDER_MINUTES`, default 120) |
| Write-back and per-shipment timeline | Done: `GET /api/shipments/{awb}/timeline` with header `X-Console-Token` |
| Console: list, filter, chat view, takeover, metrics | Done |
| STOP opt-out, no promises of refunds or discounts | Done |
| Masking of personal data | No data goes to any AI service. No masking layer for logs or console |
| Per-brand settings | Allowed actions only, no tone or language settings |
| Voice call | Not built |

## Eval hooks
Set `EVAL_HOOKS=1`.
- `POST /api/eval/conversations` with `{"awb", "tms_api_key"}`
- `POST /api/eval/conversations/{id}/messages` with `{"text"}`

## Known limits
- Free hosting has no permanent disk, so chats and opt-outs saved in the app are lost on restart. Opt-outs already written to the TMS remain there.
- Reminders do not run while the free service is asleep.

## AI usage log
- 24 Dec: Claude generated the initial code, structure, tests and README.
- 25 Dec: I ran the sandbox probe and a full chat against the real TMS. A repeated request was booked only once. Claude wrote the fix that keeps STOP working when the TMS is down.
- 26 Dec: Claude wrote the SQLite storage. I applied and pushed it.
- 27 Dec: I deployed to Render. Claude wrote the console, reminder, paging and these documents.
- My decision: Sundays do not count towards the 3-day window.
'''

ARCH = r'''# Architecture

```mermaid
flowchart LR
  C[Customer chat] --> API[FastAPI routes]
  E[Eval hooks] --> API
  O[Ops console] --> API
  API --> A[Conversation state machine]
  A --> N[Rule-based language and intent]
  A --> T[TMS client: retry, rate limit, idempotency]
  T --> TMS[(Courier TMS)]
  API --> DB[(SQLite)]
  J[Background job: reminder, opt-out retry] --> DB
  J --> T
```

## Flow
`open` -> `confirm` -> `closed`. Abuse, a failed TMS call or silence after the reminder lead to `handoff`. Takeover gives `human`. STOP gives `opted_out` from any state.

Nothing is written to the TMS until the customer says yes (STOP is the exception).

## Data model
| Table | Holds |
|---|---|
| conversations | id, ndr_id, awb, state, api_key, data (JSON snapshot) |
| events | conversation_id, awb, time (UTC), who, text |
| opt_outs | hashed phone, ndr_id, awb, api_key, synced |

## Trade-offs
| Choice | Why | Cost |
|---|---|---|
| Rules, not an AI model | Predictable, free, no personal data leaves the app, cannot invent an offer | Misses phrasing it has not seen |
| `Understander` interface | A model can replace the rules without touching the flow | One extra layer |
| Idempotency key from ndr, action and payload | A retry after a lost response does not book twice | An identical repeat is treated as the same request |
| SQLite | No server to run | Lost on free-tier restart; production needs Postgres |
| One process, in-memory locks | Simple | Cannot run several instances |
| Shared console password | Enough for a demo | No per-user accounts or audit of who acted |

## Before production
Encrypt stored API keys and customer data, mask personal data in the console, add user accounts, move to Postgres, receive NDR webhooks, use WhatsApp Business templates.
'''

DISCOVERY = r'''# Discovery: failed delivery rescue

## Users
- **Customer:** missed or refused a cash-on-delivery parcel. Wants a quick fix in their own language.
- **Ops agent:** chases failed deliveries and needs to see only the cases that need a person.
- **Ops head:** answers to brands for return-to-origin (RTO).

## Today
About 18% of COD orders fail on the first attempt. Each return costs Rs 150 to 200. Failed deliveries are followed up by the ops team; reaching customers takes time and attempts run out.

*Assumption to verify with ops: follow-up is mostly phone calls, many unanswered.*

## Success metrics
| Metric | Now | Target |
|---|---|---|
| RTO rate | 31% | below 24% |
| Re-attempt success | not measured here | above 70% |
| Median time to resolve | not measured here | under 2 hours |

Also watch: reply rate, share handed to ops, wrong reschedules, opt-outs.

## Scope
Contact after a failed attempt; four languages; new slot, corrected address, landmark, prepaid or return; confirmation before writing; one reminder; ops takeover.

## Not in scope
Refunds, discounts or free delivery; a real WhatsApp number; voice calls; rider routing; messages before the first attempt.

A pre-delivery "are you available?" message could prevent some failures. It is a sensible next experiment, but the brief is about rescuing failed attempts.

## Risks
| Risk | Response |
|---|---|
| Message misunderstood, wrong reschedule | Read back and require yes; full timeline; ops takeover |
| TMS slow, failing or losing responses | Retries, rate limit, idempotency keys; hand to ops if unsure |
| Double booking | Same key for the same request |
| Messaging after STOP | Opt-out recorded before calling the TMS, retried until saved |
| Courier remark is wrong (no real attempt) | Customer's answer is logged; ops reviews patterns by rider |
| Personal data exposure | No AI service used; production needs masking and access control |

## Week 1 measurements
Reply rate by language, share resolved without ops, re-attempt success for agent bookings against the rest, every message the rules did not understand.
'''

ENV = """TMS_URL=http://localhost:9000
TMS_API_KEY=your-sandbox-key
EVAL_HOOKS=1
CONSOLE_TOKEN=choose-a-password
REMINDER_MINUTES=120
DB_PATH=data/app.db
"""

Path("docs").mkdir(exist_ok=True)
for name, text in {"README.md": README, "ARCHITECTURE.md": ARCH, "docs/discovery.md": DISCOVERY, ".env.example": ENV}.items():
    Path(name).write_text(text, encoding="utf-8")
    print("written", name)