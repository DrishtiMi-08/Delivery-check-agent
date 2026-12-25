"""The two test hooks from the brief."""
import uuid
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from .. import config, services
from ..agent import Conversation
from ..tms import TMSError

def check_flag():
    if not config.eval_hooks_on():
        raise HTTPException(404)

router = APIRouter(prefix="/api/eval", dependencies=[Depends(check_flag)])

class Start(BaseModel):
    awb: str
    tms_api_key: str

class Message(BaseModel):
    text: str

def reply(replies):
    return [{"text": t} for t in replies]

@router.post("/conversations")
def start(body: Start):
    tms = services.client_for(body.tms_api_key)
    try:
        ndr = tms.get_ndr(body.awb)
        shipment = tms.shipment(body.awb)
    except TMSError as e:
        raise HTTPException(502, str(e))
    if shipment.get("opted_out") or services.store.is_opted_out(ndr["customer"]["phone"]):
        raise HTTPException(409, "customer has opted out")

    with services.locks[ndr["ndr_id"]]:
        existing = services.store.active_chat(ndr["ndr_id"])
        if existing:                                    # never two live chats for one failed delivery
            _, snapshot = services.store.load(existing)
            last = [text for who, text in snapshot["timeline"] if who == "agent"][-1]
            return {"conversation_id": existing, "messages": reply([last])}
        conversation = Conversation(ndr, tms)
        messages = conversation.start()
        conversation_id = uuid.uuid4().hex
        services.store.save(conversation_id, body.tms_api_key, conversation.snapshot())
    return {"conversation_id": conversation_id, "messages": reply(messages)}

@router.post("/conversations/{conversation_id}/messages")
def message(conversation_id: str, body: Message):
    with services.locks[conversation_id]:
        saved = services.store.load(conversation_id)
        if not saved:
            raise HTTPException(404)
        api_key, snapshot = saved
        conversation = Conversation.restore(snapshot, services.client_for(api_key))
        phone = conversation.ndr["customer"]["phone"]
        if services.store.is_opted_out(phone):          # STOP may have come from another chat
            return {"messages": []}
        replies = conversation.receive(body.text)
        if conversation.state == "opted_out":
            services.store.opt_out(phone, conversation.ndr, api_key, conversation.opt_out_synced)
        services.store.save(conversation_id, api_key, conversation.snapshot())
    return {"messages": reply(replies)}