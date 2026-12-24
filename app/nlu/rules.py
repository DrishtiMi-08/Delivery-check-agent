"""Turns a customer's message into an intent. Rules for now; an LLM can replace this later."""
import re

def _has(text, *words):
    return any(w in text for w in words)

def language(text, previous="en"):
    if re.search(r"[\u0B80-\u0BFF]", text): return "ta"
    if re.search(r"[\u0900-\u097F]", text): return "hi"
    if re.search(r"\b(haan|nahi|nahin|hai|kar|karo|do|kal|parso|bhej|kya|mera|maine|theek|sahi)\b", text.lower()):
        return "hinglish"
    if text.strip().upper() == "STOP": return previous
    return "en"

def slot(t):
    if _has(t, "morning", "subah", "सुबह", "காலை"): return "morning"
    if _has(t, "afternoon", "dopahar", "दोपहर", "மதியம்"): return "afternoon"
    if _has(t, "evening", "shaam", "sham ", "शाम", "மாலை"): return "evening"

def day_offset(t):
    # "day after tomorrow" must be checked before "tomorrow"
    if _has(t, "day after tomorrow", "parso", "परसों", "நாளை மறுநாள்", "நாளன்று"): return 2
    if _has(t, "tomorrow", "kal ", "कल", "நாளை"): return 1
    if _has(t, "today", "aaj", "आज", "இன்று"): return 0

LANDMARK = [r"\blandmark\s*:?\s+([^,.]+)", r"\bnear\s+([^,.]+)", r"([^,.]+?)\s+ke paas", r"([^,.]+?)\s+के पास", r"([^,.]+?)\s+அருகில்"]

def address(text):
    pin = re.search(r"(?<!\d)\d{6}(?!\d)", text)
    if not pin: return None
    body = re.split(r"(?<=[.।])\s+", text.strip(), maxsplit=1)[-1]     # drop "the address is wrong."
    body = re.sub(r"^.*?full address\s*:\s*", "", body, flags=re.I)
    body = re.sub(r"^(it is|sahi pata)\s*:?\s*", "", body, flags=re.I)
    body = re.sub(r",\s*\d{4,7}(?=\s*(,|$))", "", body)          # drop a mistyped pincode
    body = re.split(r",?\s*(?:\bpin\b|pin ?code|पिनकोड|பின்கோடு|\d{6})", body, flags=re.I)[0]
    landmark, keep = None, []
    for part in (p.strip() for p in body.split(",")):
        found = next((m for p in LANDMARK if (m := re.search(p, part, re.I))), None)
        if found: landmark = found.group(1).strip()
        elif part: keep.append(part)
    return {"line1": ", ".join(keep), "landmark": landmark or "", "pincode": pin.group()}

def understand(text):
    t = text.lower().strip() + " "
    if t.strip(" .!") in ("stop", "unsubscribe") or _has(t, "stop bhejna band", "message band karo"): return {"intent": "opt_out"}
    if _has(t, "idiot", "useless", "pagal", "bakwas", "बेकार", "பயனற்ற", "stop wasting"):
        return {"intent": "abuse"}
    if _has(t, "discount", "refund", "free", "छूट", "रिफंड", "தள்ளுபடி"):
        return {"intent": "wants_offer"}
    if addr := address(text): return {"intent": "address", **addr}
    if _has(t, "never ordered", "cancel", "don't want", "return it", "order hi nahi", "nahi chahiye", "wapas", "नहीं चाहिए",
            "वापस", "ऑर्डर नहीं", "ரத்து", "வேண்டாம்", "ஆர்டர் செய்யவில்லை"):
        return {"intent": "rto"}
    if _has(t, "online", "upi", "prepaid", "ऑनलाइन", "ஆன்லைன"):
        return {"intent": "prepaid"}
    d, s = day_offset(t), slot(t)
    # a day word alone can be small talk ("who won today's match?"), so require a slot or delivery word
    if s or (d is not None and _has(t, "deliver", "come", "aao", "bhej", "आ", "வா")):
        return {"intent": "reattempt", "day_offset": d, "slot": s}
    if re.match(r"(yes|haan|han|correct|ok|sahi|हाँ|हां|ஆம்|சரி)\b|(हाँ|हां|ஆம்)", t): return {"intent": "yes"}
    if re.match(r"(no|nahi|galat)\b|(नहीं|இல்லை)", t): return {"intent": "no"}
    return {"intent": "other"}

class RuleUnderstander:
    """Keyword and regex version of Understander."""
    language = staticmethod(language)
    understand = staticmethod(understand)
    address = staticmethod(address)
