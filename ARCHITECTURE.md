# Architecture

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
