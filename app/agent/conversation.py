"""The conversation state machine: open -> confirm -> closed (or handoff)."""
import re
from datetime import date, datetime, timedelta, timezone
from ..brands import config_for
from ..messages import MESSAGES
from ..nlu import RuleUnderstander
from ..tms import TMSError
from .actions import ACTIONS

IST = timezone(timedelta(hours=5, minutes=30))

def last_allowed_date(today, days=3):
    """The 3rd day after today, not counting Sundays."""
    date = today
    while days:
        date += timedelta(days=1)
        if date.weekday() != 6:                             # 6 = Sunday
            days -= 1
    return date

class Conversation:
    def __init__(self, ndr, tms, today=None, nlu=None):
        self.ndr, self.tms = ndr, tms
        self.nlu = nlu or RuleUnderstander()
        self.today = today or (lambda: datetime.now(IST).date())
        pref = ndr["customer"].get("preferred_language")
        self.lang = pref if pref in MESSAGES else "en"
        self.state, self.pending, self.slot, self.date = "open", None, None, None
        self.draft = None      # address waiting for a valid pincode
        self.timeline = []
        self.opt_out_synced = True   # False if the TMS still has to be told about a STOP

    SAVED = ("state", "lang", "pending", "slot", "draft", "opt_out_synced", "timeline")

    def snapshot(self):
        """Everything needed to continue this chat later, as plain JSON values."""
        data = {name: getattr(self, name) for name in self.SAVED}
        data["ndr"] = self.ndr
        data["date"] = self.date.isoformat() if self.date else None
        return data

    @classmethod
    def restore(cls, data, tms, **options):
        conversation = cls(data["ndr"], tms, **options)
        for name in cls.SAVED:
            setattr(conversation, name, data[name])
        conversation.date = date.fromisoformat(data["date"]) if data["date"] else None
        return conversation

    def write(self, action, payload):
        """Writes to the TMS and records it in the timeline."""
        self.tms.write(self.ndr, action, payload)
        self.timeline.append(("system", f"saved in TMS: {action} {payload}"))

    def say(self, key, **kw):
        templates = MESSAGES[self.lang]
        text = templates[key].format(ask=templates[self.ndr["reason_code"]], **kw)
        self.timeline.append(("agent", text))
        return [text]

    def start(self):
        ndr = self.ndr
        return self.say("open", name=ndr["customer"]["name"].split()[0], brand=ndr["brand"],
                        item=ndr["items"][0]["name"], amount=ndr["cod_amount"])

    def summary(self):
        action, payload = self.pending
        templates = MESSAGES[self.lang]
        key = ACTIONS[action]
        values = dict(payload)
        if "slot" in values: values["slot"] = templates["slots"][values["slot"]]
        return templates[key].format(**values)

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
        parsed = self.nlu.understand(text)
        pincode_match = re.search(r"(?<!\d)\d{6}(?!\d)", text)
        is_short = len(text.split()) <= 4                     # e.g. "Sorry, 411021 hai"
        if self.draft and pincode_match and is_short:
            parsed = {"intent": "address", **self.draft, "pincode": pincode_match.group()}
        intent = parsed["intent"]
        try:
            if intent == "opt_out":                        # works in every state
                return self.opt_out()
            if self.state == "human": return []             # a person is replying now
            if self.state in ("closed", "handoff"): return self.say("handoff")
            if intent == "abuse":
                self.state = "handoff"
                return self.say("abuse")
            if intent == "wants_offer": return self.say("offer")
            if intent == "yes" and self.state == "confirm":
                action, payload = self.pending
                if action == "reattempt" and payload["date"] < self.today().isoformat():
                    self.state, self.pending, self.date = "open", None, None
                    return self.say("bad_date")             # confirmed too late, the day has passed
                self.write(action, payload)                 # the only place outcomes are written
                self.state = "closed"
                return self.say("done", summary=self.summary())
            if intent == "no" and self.state == "confirm":
                self.state, self.pending = "open", None
                return self.say("retry")
            if intent == "address":
                self.draft = {"line1": parsed["line1"], "landmark": parsed["landmark"]}
                if not self.tms.serviceable(parsed["pincode"]):
                    return self.say("bad_pin", pincode=parsed["pincode"])
                return self.propose("address", {"line1": parsed["line1"], "landmark": parsed["landmark"],
                                                "city": self.ndr["address"]["city"], "pincode": parsed["pincode"]})
            if intent == "prepaid": return self.propose("payment-mode", {"mode": "prepaid"})
            if intent == "rto": return self.propose("rto", {"reason": "customer declined"})
            if intent == "reattempt": return self.reattempt(parsed)
            if self.ndr["reason_code"] == "ADDRESS_ISSUE" and len(text.split(",")) >= 3:
                body = self.nlu.address(text + ", 000000")           # full address, pincode missing or mistyped
                self.draft = {"line1": body["line1"], "landmark": body["landmark"]}
                return self.say("ADDRESS_ISSUE")
            return self.say("redirect")
        except TMSError:
            self.state = "handoff"                          # never claim success we can't prove
            self.timeline.append(("system", "TMS call failed, passed to the ops team"))
            return self.say("handoff")

    def opt_out(self):
        self.state = "opted_out"                            # honour STOP even if the TMS is down
        try:
            self.write("opt-out", {})
        except TMSError:
            self.opt_out_synced = False
            self.timeline.append(("system", "opt-out not yet saved in TMS"))
        return self.say("opt_out")

    def reattempt(self, parsed):
        today = self.today()
        if parsed["day_offset"] is not None:
            self.date = today + timedelta(days=parsed["day_offset"])
        if parsed.get("weekday") is not None:               # "Monday" -> the next Monday
            self.date = today + timedelta(days=(parsed["weekday"] - today.weekday()) % 7)
        self.slot = parsed["slot"] or self.slot
        if self.date is None or self.slot is None:
            reason = self.ndr["reason_code"]
            asks_for_time = reason in ("CUSTOMER_NOT_REACHABLE", "FUTURE_DELIVERY_REQUESTED")
            return self.say(reason if asks_for_time else "bad_date")
        if self.date < today or self.date.weekday() == 6 or self.date > last_allowed_date(today):
            self.date = None
            return self.say("bad_date")
        return self.propose("reattempt", {"date": self.date.isoformat(), "slot": self.slot,
                                          "note": "confirmed on chat"})