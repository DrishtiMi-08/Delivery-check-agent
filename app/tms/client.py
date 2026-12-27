"""Client for the courier's TMS. Everything that talks to the TMS goes through here."""
import hashlib, json, time
from collections import deque
import httpx


class TMSError(Exception):
    pass


class TMS:
    def __init__(self, base_url, api_key, http=None, per_minute=30, retries=5, sleep=time.sleep):
        self.http = http or httpx.Client(base_url=base_url, timeout=10)
        self.headers = {"Authorization": f"Bearer {api_key}"}
        self.per_minute, self.retries, self.sleep = per_minute, retries, sleep
        self.calls = deque()                      # times of recent requests

    def _throttle(self):
        now = time.monotonic()
        while self.calls and now - self.calls[0] >= 60:
            self.calls.popleft()
        if len(self.calls) >= self.per_minute:
            self.sleep(60 - (now - self.calls[0]))
            self.calls.popleft()
        self.calls.append(time.monotonic())

    def _request(self, method, path, key=None, **kw):
        headers = dict(self.headers)
        if key:
            headers["Idempotency-Key"] = key      # same key on every retry
        for attempt in range(self.retries):
            self._throttle()
            try:
                r = self.http.request(method, path, headers=headers, **kw)
            except httpx.TransportError:          # timeout or dropped connection
                self.sleep(2 ** attempt * 0.2)
                continue
            if r.status_code == 429:
                self.sleep(float(r.headers.get("Retry-After", 2)))
            elif r.status_code >= 500:
                self.sleep(2 ** attempt * 0.2)
            elif r.status_code >= 400:
                raise TMSError(f"{r.status_code} on {path}")
            else:
                return r.json()
        raise TMSError(f"gave up on {path}")

    def get_ndr(self, awb):
        body = self._request("GET", "/v1/ndr", params={"awb": awb})
        rows = body.get("data", []) if isinstance(body, dict) else body
        if not rows:
            raise TMSError("no NDR for this AWB")
        return rows[0]

    def list_ndrs(self, page=1, per_page=10):
        return self._request("GET", "/v1/ndr", params={"status": "open", "page": page, "per_page": per_page})

    def shipment(self, awb):
        return self._request("GET", f"/v1/shipments/{awb}")
    
    def serviceable(self, pincode):
        try:
            return bool(self._request("GET", f"/v1/pincodes/{pincode}").get("serviceable"))
        except TMSError as e:
            if str(e).startswith("404"):
                return False
            raise

    def write(self, ndr, action, payload):
        """action is one of: reattempt, address, payment-mode, rto, opt-out."""
        raw = json.dumps([ndr["ndr_id"], action, payload], sort_keys=True)
        key = hashlib.sha256(raw.encode()).hexdigest()
        return self._request("POST", f"/v1/shipments/{ndr['awb']}/{action}", key=key, json=payload)
