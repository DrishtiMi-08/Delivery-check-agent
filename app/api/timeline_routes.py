"""Every event for one parcel. Needs the console token, because it shows customer messages."""
import secrets
from fastapi import APIRouter, Depends, Header, HTTPException
from .. import config, services

def check_token(x_console_token: str = Header("")):
    token = config.console_token()
    if not token or not secrets.compare_digest(x_console_token.encode(), token.encode()):
        raise HTTPException(401)

router = APIRouter(prefix="/api/shipments", dependencies=[Depends(check_token)])

@router.get("/{awb}/timeline")
def timeline(awb: str):
    return services.store.timeline(awb)