"""The customer's chat page. The long random chat id in the link is the only key."""
import os, secrets
from pathlib import Path
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from .. import services
from . import eval_routes

router = APIRouter()

@router.get("/chat/{conversation_id}")
def chat_page(conversation_id: str):
    return FileResponse(Path(__file__).with_name("chat.html"))

@router.get("/api/chat/{conversation_id}")
def messages(conversation_id: str):
    saved = services.store.load(conversation_id)
    if not saved:
        raise HTTPException(404, "chat not found")
    return {"brand": saved[1]["ndr"]["brand"],
            "messages": [{"who": who, "text": text}                      # no internal notes
                         for _, who, text in services.store.events(conversation_id) if who != "system"]}

@router.post("/api/chat/{conversation_id}/messages")
def reply(conversation_id: str, body: eval_routes.Message):
    return eval_routes.message(conversation_id, body)


class CustomerLogin(BaseModel):
    awb: str
    password: str

@router.get("/customer")
def customer_page():
    return FileResponse(Path(__file__).with_name("customer.html"))

@router.post("/api/customer/login")
def customer_login(body: CustomerLogin):
    """Demo sign-in: a shared password plus the AWB. A real launch would send a one-time code."""
    expected = os.getenv("CUSTOMER_PASSWORD", "demo1234")
    if not secrets.compare_digest(body.password.encode(), expected.encode()):
        raise HTTPException(401, "Wrong AWB number or password")
    for conversation_id, _, data in services.store.all_chats():          # newest first
        if data["ndr"]["awb"] == body.awb.strip().upper():
            return {"conversation_id": conversation_id}
    raise HTTPException(404, "We have not sent a message about this order yet")
