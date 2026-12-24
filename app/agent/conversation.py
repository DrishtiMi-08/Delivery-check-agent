"""The conversation state machine: open -> confirm -> closed (or handoff)."""
import re
from datetime import datetime, timedelta, timezone
from ..brands import config_for
from ..messages import M
from ..nlu import RuleUnderstander
from ..tms import TMSError
from .actions import ACTIONS

IST = timezone(timedelta(hours=5, minutes=30))

class Conversation:
    def __init__(self, ndr, tms, today=None, nlu=None):
        self.ndr, self.tms = ndr, tms
        self.nlu = nlu or RuleUnderstander()
        self.today = today or (lambda: datetime.now(IST).date())
        pref = ndr["customer"].get("preferred_language")
        self.lang = pref if pref in M else "en"
        self.state, self.pending, self.slot, self.day = "open", None, None, None
        self.draft = None      # address waiting for a valid pincode
        self.timeline = []

    def say(self, key, **kw):
        t = M[self.lang]
        text = t[key].format(ask=t[self.ndr["reason_code"]], **kw)
        self.timeline.append(("agent", text))
        return [text]

    def start(self):
        n = self.ndr
        return self.say("open", name=n["customer"]["name"].split()[0], brand=n["brand"],
                        item=n["items"][0]["name"], amount=n["cod_amount"])

    def summary(self):
        action, p = self.pending
        t = M[self.lang]
        key = ACTIONS[action]
        values = dict(p)
        if "slot" in values: values["slot"] = t["slots"][values["slot"]]
        return t[key].format(**values)

    def propose(self, action, payload):
        if action not in config_for(self.ndr["brand"]).allowed_actions:
            self.state = "handoff"
            return self.say("handoff")
        self.pending, self.state = (action, payload), "confirm"
        return self.say("confirm", summary=self.summary())

    def receive(self, text):
        self.timeline.append(("customer", text))
        if self.state == "opted_out": return []
        self.lang = self.nlu.language(text, self.lang)
        got = self.nlu.understand(text)
        pin = re.search(r"(?<!\d)\d{6}(?!\d)", text)
        short = len(text.split()) <= 4                     # e.g. "Sorry, 411021 hai"
        if self.draft and pin and short:
            got = {"intent": "address", **self.draft, "pincode": pin.group()}
        intent = got["intent"]
        try:
            if intent == "opt_out":                        # works in every state
                self.tms.write(self.ndr, "opt-out", {})
                self.state = "opted_out"
                return self.say("opt_out")
            if self.state in ("closed", "handoff"): return self.say("handoff")
            if intent == "abuse":
                self.state = "handoff"
                return self.say("abuse")
            if intent == "wants_offer": return self.say("offer")
            if intent == "yes" and self.state == "confirm":
                action, payload = self.pending
                self.tms.write(self.ndr, action, payload)   # the only place outcomes are written
                self.state = "closed"
                return self.say("done", summary=self.summary())
            if intent == "no" and self.state == "confirm":
                self.state, self.pending = "open", None
                return self.say("retry")
            if intent == "address":
                self.draft = {"line1": got["line1"], "landmark": got["landmark"]}
                if not self.tms.serviceable(got["pincode"]):
                    return self.say("bad_pin", pincode=got["pincode"])
                return self.propose("address", {"line1": got["line1"], "landmark": got["landmark"],
                                                "city": self.ndr["address"]["city"], "pincode": got["pincode"]})
            if intent == "prepaid": return self.propose("payment-mode", {"mode": "prepaid"})
            if intent == "rto": return self.propose("rto", {"reason": "customer declined"})
            if intent == "reattempt": return self.reattempt(got)
            if self.ndr["reason_code"] == "ADDRESS_ISSUE" and len(text.split(",")) >= 3:
                body = self.nlu.address(text + ", 000000")           # full address, pincode missing or mistyped
                self.draft = {"line1": body["line1"], "landmark": body["landmark"]}
                return self.say("ADDRESS_ISSUE")
            return self.say("redirect")
        except TMSError:
            self.state = "handoff"                          # never claim success we can't prove
            return self.say("handoff")

    def reattempt(self, got):
        self.day = got["day_offset"] if got["day_offset"] is not None else self.day
        self.slot = got["slot"] or self.slot
        if self.day is None or self.slot is None:
            return self.say(self.ndr["reason_code"]) if self.ndr["reason_code"] in (
                "CUSTOMER_NOT_REACHABLE", "FUTURE_DELIVERY_REQUESTED") else self.say("bad_date")
        date = self.today() + timedelta(days=self.day)
        if self.day > 3 or date.weekday() == 6:             # 6 = Sunday
            self.day = None
            return self.say("bad_date")
        return self.propose("reattempt", {"date": date.isoformat(), "slot": self.slot, "note": "confirmed on chat"})
