"""Calls the real TMS sandbox and prints what its replies look like, with personal data hidden."""
import json, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
import httpx

BASE = "https://d2fx6o52qv8n2b.cloudfront.net"
HIDE = ("name", "phone", "line", "landmark", "email", "key", "token", "secret")
ENV = Path(".env")

def mask(value, field=""):
    if isinstance(value, dict):
        return {k: mask(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [mask(v, field) for v in value[:3]]
    if value is not None and any(word in field.lower() for word in HIDE):
        return "***"
    return value

def call(client, method, path, show=True, **kw):
    for attempt in range(5):
        r = client.request(method, path, **kw)
        if r.status_code < 500 and r.status_code != 429:
            break
        print(f"   ({r.status_code}, retrying)")
        time.sleep(float(r.headers.get("Retry-After", 2)))
    try:
        body = r.json()
    except ValueError:
        body = r.text[:300]
    if show:
        print(f"\n== {method} {path} -> {r.status_code}")
        print(json.dumps(mask(body), indent=1, ensure_ascii=False)[:2500])
    return body

def saved_key():
    if ENV.exists():
        for line in ENV.read_text().splitlines():
            if line.startswith("TMS_API_KEY="):
                return line.split("=", 1)[1]

def main():
    client = httpx.Client(base_url=BASE, timeout=20)
    key = saved_key()
    if not key:
        body = call(client, "POST", "/v1/sandbox/tenants", json={"name": "delivery-check-agent"})
        key = next((v for k, v in body.items() if "key" in k.lower()), None)
        if not key:
            return print("No key field found. Send me the output above.")
        with ENV.open("a") as f:
            f.write(f"\nTMS_API_KEY={key}\n")
        print("Key saved in .env")
    client.headers["Authorization"] = f"Bearer {key}"

    listing = call(client, "GET", "/v1/ndr", params={"per_page": 2})
    rows = listing["data"] if isinstance(listing, dict) and "data" in listing else listing
    if not isinstance(rows, list) or not rows:
        return print("The list has a different shape. Send me the output above.")
    awb = rows[0]["awb"]
    call(client, "GET", "/v1/ndr", params={"awb": awb})
    call(client, "GET", f"/v1/shipments/{awb}")
    call(client, "GET", "/v1/pincodes/390001")
    call(client, "GET", "/v1/pincodes/999999")

    day = datetime.now(timezone(timedelta(hours=5, minutes=30))).date() + timedelta(days=1)
    if day.weekday() == 6:
        day += timedelta(days=1)
    booking = {"date": day.isoformat(), "slot": "morning", "note": "sandbox probe"}
    for _ in range(2):   # same key twice: the second must not book again
        call(client, "POST", f"/v1/shipments/{awb}/reattempt", json=booking,
             headers={"Idempotency-Key": f"probe-{awb}"})
    call(client, "GET", f"/v1/shipments/{awb}")

if __name__ == "__main__":
    main()