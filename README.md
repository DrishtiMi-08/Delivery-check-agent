# Delivery check agent

A chat agent that follows up on failed cash-on-delivery orders, agrees a fix with the customer and writes it back to the courier system (TMS).

**Live:** https://delivery-check-agent.onrender.com (free hosting, so the first load can take about a minute)

## Test login
Open `/console` and enter username `ops` and this password:

    PUT-YOUR-CONSOLE-PASSWORD-HERE

It is a demo password for synthetic sandbox data only. Customers do not log in: each conversation has its own private link.

## Customer login
Open `/customer`. Enter the AWB of an order the agent has contacted, and the password `demo1234`. This is a demo sign-in: a real launch would send the customer a private link or a one-time code.

## Try it
1. Sign in at `/console`. The agent reads failed deliveries and sends the first message by itself (up to 5 a minute, 20 in total for this demo). The console is for supervising.
2. Press **Preview what the customer sees** and reply as the customer: `tomorrow evening`, then `yes`.
3. Back in the console, check the status, outcome and history.
4. Open another chat and press **Take over** to reply as the ops team.
5. Open **Contact records** to search, filter or download the records as CSV.

## Screens
| Screen | For | Shows |
|---|---|---|
| `/console` | Ops team (password) | Failed deliveries, contact records, history, takeover, metrics |
| `/chat/<id>` | Customer (private link) | Only their own conversation |

The customer page is a web chat that stands in for WhatsApp. It cannot send a notification to a phone.

## Rules the agent follows
- Nothing is saved to the TMS until the customer says yes. STOP is saved immediately.
- Re-attempts run from today to 3 days ahead, in morning, afternoon or evening.
- **Assumption:** Sundays are never offered and do not count towards the 3 days.
- No refunds, discounts or free delivery are promised.
- One reminder after silence, then the case goes to the ops team.

## Setup (Windows PowerShell)
    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt

Settings are read from environment variables (listed in `.env.example`).

    $env:TMS_URL="https://d2fx6o52qv8n2b.cloudfront.net"
    $env:TMS_API_KEY="tms_20ef6addf7d43ca2a4cf17578ebbe3e61188"
    $env:CONSOLE_TOKEN="consotok_tokconso@123"
    $env:EVAL_HOOKS="1"
    uvicorn app.main:app --port 8000

To run without the sandbox, put `ndr_events.jsonl` in `data/`, start `uvicorn mock.tms:app --port 9000` and leave `TMS_URL` unset. The mock has no delivery list, so type an AWB number in the console.

## Tests
    python -m pytest -q
    python eval.py data/sample_conversations.jsonl

The eval run scored 279/279. The rules were tuned on those same samples, so this is not a measure of accuracy on new messages.

## Feature status
| Feature | Status |
|---|---|
| Discovery note | Done: `docs/discovery.md` |
| TMS retries, rate limit, idempotent writes | Done |
| Pagination | Done in the failed delivery list |
| Automatic contact of new failures | Done by polling every minute. Webhook not built |
| Chat in English, Hinglish, Hindi, Tamil | Done, rule based (no AI model) |
| Customer web chat | Done |
| Pincode serviceability check | Done |
| One reminder, then hand to ops | Done (`REMINDER_MINUTES`, default 120) |
| Write-back and per-shipment timeline | Done: `GET /api/shipments/{awb}/timeline` with header `X-Console-Token` |
| Console: records, search, filter, history, takeover, metrics, CSV | Done |
| STOP opt-out | Done |
| Masking of personal data | No data goes to any AI service. No masking layer for logs or console |
| Per-brand settings | Allowed actions only, no tone or language settings |
| Voice call | Not built |

## Eval hooks
Set `EVAL_HOOKS=1`.
- `POST /api/eval/conversations` with `{"awb", "tms_api_key"}`
- `POST /api/eval/conversations/{id}/messages` with `{"text"}`

## Known limits
- Free hosting has no permanent disk, so chats, records and opt-outs saved in the app are lost on restart. Opt-outs already written to the TMS remain there.
- Reminders do not run while the free service is asleep.

## AI usage log

I used Claude as a coding assistant to speed up development, while retaining ownership of the application logic, technical decisions, testing, and deployment.

**AI-assisted development**

-Used Claude to accelerate implementation of application components, UI screens, test cases, and documentation.

-Used AI suggestions for debugging setup issues, Git errors, and refining existing logic.

**What I did**

-Designed and worked on the business logic for the 3-day re-attempt window, with Sundays excluded from the count.

-Developed the workflow separation between the operations team and the customer, ensuring that the ops team contacts the customer first.

-Evaluated multiple UI approaches, rejected unsuitable console designs, and refined the ops interface into a records-oriented screen without a chat box.

-Worked through application logic and request handling, reviewed implementation details, and modified code based on functional requirements and observed behaviour.

**Testing and delivery**

-Ran the sandbox probe and tested a complete chat against the real TMS.

-Validated duplicate-booking prevention by submitting the same request again and confirming that only one booking was created.

-Ran tests, debugged implementation issues, and deployed the application to Render.

**Development approach**

I used Claude to accelerate coding and reduce development time, while actively contributing to implementation, writing and refining application logic, and integrating components. AI-assisted code was reviewed, modified, and tested as part of the development process. My focus was on efficient AI-assisted development while maintaining a strong understanding of the codebase, enabling me to independently debug, modify, and extend the application when required.