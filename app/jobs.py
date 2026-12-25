"""Work that runs in the background. The reminder will go here too."""
import logging, threading, time
from . import services
from .tms import TMSError

def retry_opt_outs():
    for ndr_id, awb, api_key in services.store.unsynced_opt_outs():
        try:
            services.client_for(api_key).write({"ndr_id": ndr_id, "awb": awb}, "opt-out", {})
        except TMSError:
            continue                    # try again on the next round
        services.store.mark_synced(ndr_id)

def _loop(seconds):
    while True:
        try:
            retry_opt_outs()
        except Exception:
            logging.exception("background job failed")
        time.sleep(seconds)

def start(seconds=60):
    threading.Thread(target=_loop, args=(seconds,), daemon=True).start()