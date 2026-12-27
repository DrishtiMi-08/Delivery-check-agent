# Delivery check agent

An agent that contacts customers after a failed cash-on-delivery attempt, agrees a fix in a chat and writes it back to the courier system (TMS). The ops team supervises and can take over.

**Live:** https://delivery-check-agent.onrender.com (free hosting, so the first load can take about a minute)

## Test logins
| Who | Page | Sign in with |
|---|---|---|
| Ops team | `/console` | Username `ops`, password `consotok_tokconso@123` |
| Customer | `/customer` | An AWB the agent has contacted, password `demo1234` |

These are demo logins for synthetic sandbox data only. A real launch would send each customer a private link or a one-time code.

## Try it
1. Sign in at `/console`. The agent reads failed deliveries and sends the first message by itself, up to 5 a minute and 20 in total for this demo. Wait about a minute after a fresh start.
2. Copy the AWB of a shipment marked **Waiting for reply**.
3. In another browser window, open `/customer` and sign in with that AWB.
4. Reply `kal shaam ko bhej do` or `tomorrow evening`, then `yes`.
5. Back in the console, press **View** to see the status, outcome and history.
6. Press **View** on another shipment, then **Take over**, to reply as the ops team.
7. Open **Contact records** to search, filter or download the records as CSV.

## How the customer is reached
The web chat stands in for WhatsApp. The agent writes the first message and it waits in the customer's chat. No notification is sent to a phone.

## Rules the agent follows
- Nothing is saved to the TMS until the customer says yes. STOP is saved immediately.
- Re-attempts run from today to 3 days ahead, in the morning, afternoon or evening.
- **Assumption:** Sundays are never offered and do not count towards the 3 days.
- No refunds, discounts or free delivery are promised.
- After 2 hours of silence the agent sends one reminder. After 2 more hours the case goes to the ops team.

## Setup (Windows PowerShell)
    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt

Settings are read from environment variables.

    $env:TMS_URL="https://d2fx6o52qv8n2b.cloudfront.net"
    $env:TMS_API_KEY="your sandbox key"
    $env:CONSOLE_TOKEN="any password"
    $env:EVAL_HOOKS="1"
    uvicorn app.main:app --port 8000

Optional: `CONSOLE_USER` (default `ops`), `CUSTOMER_PASSWORD` (default `demo1234`), `AUTO_CONTACT` (`0` turns it off), `AUTO_MAX`, `AUTO_BATCH`, `REMINDER_MINUTES`.

To run without the sandbox, put `ndr_events.jsonl` in `data/`, start `uvicorn mock.tms:app --port 9000`, leave `TMS_URL` unset and start chats through the eval hooks. The mock has no delivery list.

## Tests
    python -m pytest -q
    python eval.py data/sample_conversations.jsonl

The eval run scored 279/279. The rules were tuned on those same samples, so this is not a measure of accuracy on new messages.

## Feature status
| Feature | Status |
|---|---|
| Discovery note | Done: `docs/discovery.md` |
| TMS retries, rate limit, idempotent writes | Done |
| Pagination | Done |
| Automatic contact of new failures | Done by polling every minute. Webhook not built |
| Chat in English, Hinglish, Hindi, Tamil | Done, rule based (no AI model) |
| Customer web chat and sign-in | Done |
| Pincode serviceability check | Done |
| One reminder, then hand to ops | Done |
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
- The agent and reminders do not run while the free service is asleep.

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