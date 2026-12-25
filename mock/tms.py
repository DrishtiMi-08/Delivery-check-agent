"""A local stand-in for the courier's TMS, including its bad habits."""
import json, os, random
from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse

app = FastAPI()
FAIL = float(os.getenv("FAIL_RATE", "0.2"))
path = os.getenv("NDR_FILE", "data/ndr_events.jsonl")
ndrs = {r["awb"]: r for r in map(json.loads, open(path, encoding="utf-8"))}
writes, seen = [], set()

def flaky():
    return JSONResponse({"error": "boom"}, 500)

@app.get("/v1/ndr")
def ndr(awb: str):
    if random.random() < FAIL: return flaky()
    return {"data": [ndrs[awb]] if awb in ndrs else [], "next_page": None}

@app.get("/v1/shipments/{awb}")
def shipment(awb: str):
    if random.random() < FAIL: return flaky()
    opted_out = any(w["awb"] == awb and w["action"] == "opt-out" for w in writes)
    return {"awb": awb, "opted_out": opted_out}

@app.get("/v1/pincodes/{pin}")
def pincode(pin: str):
    if random.random() < FAIL: return flaky()
    return {"serviceable": not pin.startswith("99")}     # mock rule

@app.post("/v1/shipments/{awb}/{action}")
async def write(awb: str, action: str, request: Request, idempotency_key: str = Header(None)):
    if random.random() < FAIL: return flaky()            # failed before writing
    if idempotency_key is None or idempotency_key not in seen:
        writes.append({"awb": awb, "action": action, "body": await request.json()})
        seen.add(idempotency_key)
    if random.random() < FAIL: return flaky()            # written, but the response is lost
    return {"ok": True}

@app.get("/debug/writes")
def debug():
    return writes
