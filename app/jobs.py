"""Work that runs in the background: missed opt-outs and the single reminder."""
import logging, os, threading, time
from datetime import datetime, timezone
from . import services
from .tms import TMSError

REMINDER = {
    "en": "Reminder: we are still waiting for your reply about this delivery. Reply STOP to opt out.",
    "hi": "याद दिला रहे हैं: इस डिलीवरी पर आपके जवाब का इंतज़ार है। संदेश बंद करने के लिए STOP भेजें।",
    "hinglish": "Reminder: is delivery par aapke reply ka intezaar hai. Message band karne ke liye STOP bhejein.",
    "ta": "நினைவூட்டல்: இந்த டெலிவரி குறித்து உங்கள் பதிலுக்காக காத்திருக்கிறோம். நிறுத்த STOP அனுப்பவும்.",
}

def retry_opt_outs():
    for ndr_id, awb, api_key in services.store.unsynced_opt_outs():
        try:
            services.client_for(api_key).write({"ndr_id": ndr_id, "awb": awb}, "opt-out", {})
        except TMSError:
            continue                    # try again on the next round
        services.store.mark_synced(ndr_id)

def send_reminders(now=None, wait_minutes=None):
    """One reminder after silence; if there is still no reply, the chat goes to the ops team."""
    now = now or datetime.now(timezone.utc)
    wait = wait_minutes if wait_minutes is not None else float(os.getenv("REMINDER_MINUTES", "120"))
    for conversation_id, _, _ in services.store.all_chats():
        with services.locks[conversation_id]:
            api_key, data = services.store.load(conversation_id)
            events = services.store.events(conversation_id)
            said = [who for _, who, _ in events if who != "system"]
            if data["state"] not in ("open", "confirm") or not said or said[-1] != "agent":
                continue
            if (now - datetime.fromisoformat(events[-1][0])).total_seconds() < wait * 60:
                continue
            if services.store.is_opted_out(data["ndr"]["customer"]["phone"]):
                continue
            if ["system", "reminder sent"] in data["timeline"]:
                data["state"] = "handoff"
                data["timeline"].append(["system", "no reply after the reminder, passed to the ops team"])
            else:
                data["timeline"] += [["agent", REMINDER[data["lang"]]], ["system", "reminder sent"]]
            services.store.save(conversation_id, api_key, data)

def auto_contact():
    """Reads new failed deliveries from the TMS and sends the first message, a few per round."""
    from .api import eval_routes
    key = os.getenv("TMS_API_KEY")
    if not key or os.getenv("AUTO_CONTACT", "1") != "1":
        return
    done = {data["ndr"]["awb"] for _, _, data in services.store.all_chats()}
    batch = int(os.getenv("AUTO_BATCH", "5"))                      # keeps us under 30 requests a minute
    room = min(batch, int(os.getenv("AUTO_MAX", "20")) - len(done))  # demo limit
    page = 1
    while room > 0 and page:
        listing = services.client_for(key).list_ndrs(page)
        for ndr in listing["data"]:
            if room > 0 and ndr["awb"] not in done:
                try:
                    eval_routes.start(eval_routes.Start(awb=ndr["awb"], tms_api_key=key))
                except Exception as error:                          # e.g. opted out: move on
                    logging.warning("could not contact one customer: %s", type(error).__name__)
                room -= 1
        page = listing.get("next_page")

def _loop(seconds):
    while True:
        for job in (retry_opt_outs, auto_contact, send_reminders):
            try:
                job()
            except Exception as error:
                logging.error("background job failed: %s", type(error).__name__)   # no personal data
        time.sleep(seconds)

def start(seconds=60):
    threading.Thread(target=_loop, args=(seconds,), daemon=True).start()
