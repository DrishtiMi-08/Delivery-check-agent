"""Chat screen and ops console. Every data route needs the console token."""
import os, statistics
from datetime import datetime
from pathlib import Path
from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from .. import services
from ..tms import TMSError
from . import eval_routes
from .timeline_routes import check_token

page = APIRouter()
def check_user(x_console_user: str = Header("")):
    if x_console_user != os.getenv("CONSOLE_USER", "ops"):
        raise HTTPException(401)

router = APIRouter(prefix="/api/console", dependencies=[Depends(check_token), Depends(check_user)])

class NewChat(BaseModel):
    awb: str

def api_key():
    key = os.getenv("TMS_API_KEY")
    if not key:
        raise HTTPException(503, "TMS_API_KEY is not set on the server")
    return key

@page.get("/console")
def console():
    return FileResponse(Path(__file__).with_name("console.html"))

@router.get("/ndrs")
def ndrs(page: int = 1):
    try:
        return services.client_for(api_key()).list_ndrs(page)
    except TMSError as e:
        raise HTTPException(502, str(e))

@router.post("/chats")
def new_chat(body: NewChat):
    return eval_routes.start(eval_routes.Start(awb=body.awb.strip(), tms_api_key=api_key()))

def describe(conversation_id, data):
    events = services.store.events(conversation_id)
    saved = next((at for at, who, text in events if who == "system" and text.startswith("saved in TMS")), None)
    action = data["pending"][0] if data["state"] == "closed" and data["pending"] else None
    minutes = None
    if saved and events:
        minutes = (datetime.fromisoformat(saved) - datetime.fromisoformat(events[0][0])).total_seconds() / 60
    return {"id": conversation_id, "awb": data["ndr"]["awb"], "brand": data["ndr"]["brand"],
            "reason": data["ndr"]["reason_code"], "city": data["ndr"]["address"].get("city"),
            "amount": data["ndr"]["cod_amount"], "started": events[0][0] if events else None, "state": data["state"], "outcome": action, "minutes": minutes}

@router.get("/chats")
def chats():
    rows = [describe(cid, data) for cid, _, data in services.store.all_chats()]
    resolved = [r for r in rows if r["outcome"]]
    rescued = [r for r in resolved if r["outcome"] != "rto"]
    times = [r["minutes"] for r in resolved if r["minutes"] is not None]
    return {"chats": rows, "metrics": {
        "contacted": len(rows),
        "resolved": len(resolved),
        "rescued_percent": round(100 * len(rescued) / len(rows)) if rows else 0,
        "median_minutes_to_resolve": round(statistics.median(times), 1) if times else None}}

TAKEOVER = {
    "en": "A member of our team is replying to you now.",
    "hi": "अब हमारी टीम का एक सदस्य आपको जवाब दे रहा है।",
    "hinglish": "Ab hamari team ka ek member aapko reply kar raha hai.",
    "ta": "இப்போது எங்கள் குழுவின் ஒருவர் உங்களுக்கு பதிலளிக்கிறார்.",
}

def change(conversation_id, edit):
    """Loads a chat, applies the edit and saves it, one request at a time."""
    with services.locks[conversation_id]:
        saved = services.store.load(conversation_id)
        if not saved:
            raise HTTPException(404)
        key, data = saved
        edit(data)
        services.store.save(conversation_id, key, data)

@router.get("/chats/{conversation_id}")
def chat(conversation_id: str):
    saved = services.store.load(conversation_id)
    if not saved:
        raise HTTPException(404)
    return {"state": saved[1]["state"],
            "events": [{"at": at, "who": who, "text": text}
                       for at, who, text in services.store.events(conversation_id)]}

@router.post("/chats/{conversation_id}/customer")
def customer_says(conversation_id: str, body: eval_routes.Message):
    return eval_routes.message(conversation_id, body)

@router.post("/chats/{conversation_id}/takeover")
def takeover(conversation_id: str):
    def edit(data):
        if data["state"] == "opted_out":
            raise HTTPException(409, "customer has opted out")
        data["state"] = "human"
        data["timeline"] += [["system", "a person took over the chat"], ["agent", TAKEOVER[data["lang"]]]]
    change(conversation_id, edit)
    return {"ok": True}

@router.post("/chats/{conversation_id}/agent")
def person_says(conversation_id: str, body: eval_routes.Message):
    def edit(data):
        if data["state"] != "human":
            raise HTTPException(409, "take over the chat first")
        data["timeline"].append(["agent", body.text])
    change(conversation_id, edit)
    return {"ok": True}
