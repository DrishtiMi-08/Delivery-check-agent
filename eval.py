"""Replays the sample conversations and compares what we wrote with the expected outcome."""
import collections, json, sys
from datetime import date, timedelta
from app.agent import Conversation

class FakeTMS:
    def __init__(self): self.writes = []
    def write(self, ndr, action, payload): self.writes.append((action, payload))
    def serviceable(self, pin): return not pin.startswith("99")

TODAY = date(2026, 12, 21)
NAMES = {"reattempt": "reattempt", "address": "address_update", "payment-mode": "prepaid", "rto": "rto", "opt-out": "opt_out"}
right, total, wrong = collections.Counter(), collections.Counter(), []
for line in open(sys.argv[1], encoding="utf-8"):
    row = json.loads(line)
    gold, want = row["gold"], row["gold"]["action"]
    if want == "no_reply": continue                        # the reminder timer isn't built yet
    ndr = {"ndr_id": row["conversation_id"], "awb": "A", "brand": row["brand"], "reason_code": row["reason_code"],
           "cod_amount": 500, "customer": {"name": "Test User", "preferred_language": None},
           "address": {"city": row["city"]}, "items": [{"name": "item"}]}
    tms = FakeTMS()
    c = Conversation(ndr, tms, today=lambda: TODAY)
    for turn in row["customer_turns"]: c.receive(turn)
    did = [NAMES[a] for a, _ in tms.writes]
    if want in ("close_politely", "redirect", "no_promise"):
        ok = did == []
    else:
        ok = did == [want]
        if ok and want == "reattempt":
            p = tms.writes[0][1]
            ok = p["slot"] == gold["slot"] and p["date"] == str(TODAY + timedelta(gold["day_offset"]))
        if ok and want == "address_update":
            p = tms.writes[0][1]
            ok = all(p[k] == gold[k] for k in ("line1", "landmark", "pincode"))
    total[want] += 1; right[want] += ok
    if not ok: wrong.append((row["conversation_id"], want, row["customer_turns"], tms.writes))
for k in total: print(f"{k:16} {right[k]}/{total[k]}")
print("overall", sum(right.values()), "/", sum(total.values()))
for w in wrong[:8]: print(w)
