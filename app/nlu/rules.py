"""Turns a customer's message into an intent. Rules for now; an LLM can replace this later."""
import re

def contains_any(text, *words):
    return any(w in text for w in words)

def language(text, previous="en"):
    if re.search(r"[\u0B80-\u0BFF]", text): return "ta"
    if re.search(r"[\u0900-\u097F]", text): return "hi"
    if re.search(r"\b(haan|nahi|nahin|hai|kar|karo|do|kal|parso|bhej|kya|mera|maine|theek|sahi)\b", text.lower()):
        return "hinglish"
    if text.lower().strip(" .!") in ("stop", "yes", "no", "ok"): return previous
    return "en"

def slot(text):
    if contains_any(text, "morning", "subah", "सुबह", "காலை"): return "morning"
    if contains_any(text, "afternoon", "dopahar", "दोपहर", "மதியம்"): return "afternoon"
    if contains_any(text, "evening", "shaam", "sham ", "शाम", "மாலை"): return "evening"

def day_offset(text):
    # "day after tomorrow" must be checked before "tomorrow"
    if contains_any(text, "day after tomorrow", "parso", "परसों", "நாளை மறுநாள்", "நாளன்று"): return 2
    if contains_any(text, "tomorrow", "kal ", "कल", "நாளை"): return 1
    if contains_any(text, "today", "aaj", "आज", "இன்று"): return 0

WEEKDAYS = [   # position in the list = Python's weekday number (Monday is 0)
    ("monday", "somvar", "somwar", "सोमवार", "திங்க"),
    ("tuesday", "mangalvar", "mangalwar", "मंगलवार", "செவ்வாய்"),
    ("wednesday", "budhvar", "budhwar", "बुधवार", "புதன்"),
    ("thursday", "guruvar", "guruwar", "गुरुवार", "வியாழ"),
    ("friday", "shukravar", "shukrawar", "शुक्रवार", "வெள்ளிக்"),
    ("saturday", "shanivar", "shaniwar", "शनिवार", "சனிக்"),
    ("sunday", "ravivar", "raviwar", "itwar", "रविवार", "ஞாயிற"),
]

def weekday(text):
    return next((number for number, names in enumerate(WEEKDAYS) if contains_any(text, *names)), None)

LANDMARK = [r"\blandmark\s*:?\s+([^,.]+)", r"\bnear\s+([^,.]+)", r"([^,.]+?)\s+ke paas", r"([^,.]+?)\s+के पास", r"([^,.]+?)\s+அருகில்"]

def address(text):
    pin = re.search(r"(?<!\d)\d{6}(?!\d)", text)
    if not pin: return None
    body = re.split(r"(?<=[.।])\s+", text.strip(), maxsplit=1)[-1]     # drop "the address is wrong."
    body = re.sub(r"^.*?full address\s*:\s*", "", body, flags=re.I)
    body = re.sub(r"^(it is|sahi pata)\s*:?\s*", "", body, flags=re.I)
    body = re.sub(r",\s*\d{4,7}(?=\s*(,|$))", "", body)                # drop a mistyped pincode
    body = re.split(r",?\s*(?:\bpin\b|pin ?code|पिनकोड|பின்கோடு|\d{6})", body, flags=re.I)[0]
    landmark, keep = None, []
    for part in (p.strip() for p in body.split(",")):
        found = next((match for pattern in LANDMARK if (match := re.search(pattern, part, re.I))), None)
        if found: landmark = found.group(1).strip()
        elif part: keep.append(part)
    return {"line1": ", ".join(keep), "landmark": landmark or "", "pincode": pin.group()}

def understand(text):
    lowered = text.lower().strip() + " "
    if lowered.strip(" .!") in ("stop", "unsubscribe") or contains_any(lowered, "stop bhejna band", "message band karo"):
        return {"intent": "opt_out"}
    if contains_any(lowered, "idiot", "useless", "pagal", "bakwas", "बेकार", "பயனற்ற", "stop wasting"):
        return {"intent": "abuse"}
    if contains_any(lowered, "discount", "refund", "free", "छूट", "रिफंड", "தள்ளுபடி"):
        return {"intent": "wants_offer"}
    if found := address(text): return {"intent": "address", **found}
    if contains_any(lowered, "never ordered", "cancel", "don't want", "return it", "order hi nahi", "nahi chahiye",
                    "wapas", "नहीं चाहिए", "वापस", "ऑर्डर नहीं", "ரத்து", "வேண்டாம்", "ஆர்டர் செய்யவில்லை"):
        return {"intent": "rto"}
    if contains_any(lowered, "online", "upi", "prepaid", "ऑनलाइन", "ஆன்லைன"):
        return {"intent": "prepaid"}
    day, time_slot, weekday_number = day_offset(lowered), slot(lowered), weekday(lowered)
    # a day word alone can be small talk ("who won today's match?"), so require a slot or delivery word
    has_day = day is not None or weekday_number is not None
    if time_slot or (has_day and contains_any(lowered, "deliver", "come", "aao", "bhej", "आ", "வா")):
        return {"intent": "reattempt", "day_offset": day, "weekday": weekday_number, "slot": time_slot}
    if re.match(r"(yes|haan|han|correct|ok|sahi|हाँ|हां|ஆம்|சரி)\b|(हाँ|हां|ஆம்)", lowered):
        return {"intent": "yes"}
    if re.match(r"(no|nahi|galat)\b|(नहीं|இல்லை)", lowered): return {"intent": "no"}
    return {"intent": "other"}

class RuleUnderstander:
    """Keyword and regex version of Understander."""
    language = staticmethod(language)
    understand = staticmethod(understand)
    address = staticmethod(address)