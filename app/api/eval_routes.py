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

def reply(texts):
    return [{"text": t} for t in texts]

@router.post("/conversations")
def start(body: Start):
    tms = clients.setdefault(body.tms_api_key, TMS(config.TMS_URL, body.tms_api_key))  # one rate limit per key
    try:
        ndr = tms.get_ndr(body.awb)
    except TMSError as e:
        raise HTTPException(502, str(e))
    if store.is_opted_out(ndr["customer"]["phone"]):
        raise HTTPException(409, "customer has opted out")
    convo = Conversation(ndr, tms)
    return {"conversation_id": store.add(convo), "messages": reply(convo.start())}

@router.post("/conversations/{cid}/messages")
def message(cid: str, body: Message):
    convo = store.get(cid)
    if not convo:
        raise HTTPException(404)
    texts = convo.receive(body.text)
    if convo.state == "opted_out":
        store.opt_out(convo.ndr["customer"]["phone"])
    return {"messages": reply(texts)}
