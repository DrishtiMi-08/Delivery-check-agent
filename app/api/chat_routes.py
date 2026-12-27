"""The customer's chat page. The long random chat id in the link is the only key."""
from pathlib import Path
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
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
