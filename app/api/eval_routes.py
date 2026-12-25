"""The two test hooks from the brief. Ops console routes get their own file."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from .. import config
from ..agent import Conversation
from ..store import MemoryStore
from ..tms import TMS, TMSError

def check_flag():
    if not config.eval_hooks_on():
        raise HTTPException(404)

router = APIRouter(prefix="/api/eval", dependencies=[Depends(check_flag)])
store, clients = MemoryStore(), {}

class Start(BaseModel):
    awb: str
    tms_api_key: str

class Message(BaseModel):
    text: str

def reply(replies):
    return [{"text": t} for t in replies]

@router.post("/conversations")
def start(body: Start):
    tms = clients.setdefault(body.tms_api_key, TMS(config.TMS_URL, body.tms_api_key))  # one rate limit per key
    try:
        ndr = tms.get_ndr(body.awb)
    except TMSError as e:
        raise HTTPException(502, str(e))
    if store.is_opted_out(ndr["customer"]["phone"]):
        raise HTTPException(409, "customer has opted out")
    conversation = Conversation(ndr, tms)
    return {"conversation_id": store.add(conversation), "messages": reply(conversation.start())}

@router.post("/conversations/{conversation_id}/messages")
def message(conversation_id: str, body: Message):
    conversation = store.get(conversation_id)
    if not conversation:
        raise HTTPException(404)
    phone = conversation.ndr["customer"]["phone"]
    if store.is_opted_out(phone):                       # STOP may have come from another chat
        return {"messages": []}
    replies = conversation.receive(body.text)
    if conversation.state == "opted_out":
        store.opt_out(phone)
    return {"messages": reply(replies)}