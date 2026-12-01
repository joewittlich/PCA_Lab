"""User-facing checkout. Reads the internal store and the black box.

A store abort and a black-box 500 both become a user 5xx here. A failed token refresh
becomes a user 401. Catalog does not call the black box, so a files outage stays off that app.
Two extra attempts on 429 and 5xx from the black box.
"""

from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

STORE_URL = os.getenv("STORE_URL", "http://store:8000")
FILES_URL = os.getenv("FILES_URL", "http://files:8000")
AUTH_URL = os.getenv("AUTH_URL", "http://auth:8000")

app = FastAPI(title="SRE PCA lab checkout")
state_lock = threading.Lock()
token: str | None = None
token_exp = 0.0
next_auth_draw = 0.0
_session = None
_USER_CODES = ("200", "401", "404", "429", "500", "502", "503")

REQS = Counter("http_requests_total", "HTTP requests", ["endpoint", "method", "status"])
LAT = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency",
    ["endpoint"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
)
INFLIGHT = Gauge("http_requests_in_flight", "In-flight HTTP requests")


def exchange(method: str, url: str, payload: dict | None = None, timeout: float = 5.0) -> tuple[int, dict | None]:
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            return resp.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        try:
            body = json.loads(raw) if raw else None
        except json.JSONDecodeError:
            body = None
        return exc.code, body
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
        return 502, None


def _checkout_template() -> dict:
    return {
        "user_n": {"checkout": 0},
        "user_status": {"checkout": {code: 0 for code in _USER_CODES}},
        "user_hist": {"checkout": [0] * 11},
        "checkout_files_final": {"200": 0, "404": 0, "429": 0, "502": 0, "absorbed": 0},
    }


def _note_user(status: int, seconds: float) -> None:
    session = _session
    if session is None:
        return
    import entropy_draw

    cell = entropy_draw.hist_bin(seconds)
    code = str(status)

    def mutate(body: dict) -> None:
        body["user_n"]["checkout"] += 1
        counts = body["user_status"]["checkout"]
        counts[code] = int(counts.get(code, 0)) + 1
        body["user_hist"]["checkout"][cell] += 1

    session.update(mutate)


def _note_files(user_status: int, absorbed: bool) -> None:
    session = _session
    if session is None:
        return
    key = str(user_status)

    def mutate(body: dict) -> None:
        counts = body["checkout_files_final"]
        if key in counts:
            counts[key] = int(counts[key]) + 1
        if absorbed:
            counts["absorbed"] = int(counts["absorbed"]) + 1

    session.update(mutate)


def _authorized() -> bool:
    global token, token_exp, next_auth_draw
    with state_lock:
        current = token
        exp = token_exp
        hold_until = next_auth_draw
        armed = _session is not None
    now = time.time()
    if current is not None and now < exp - 1.0:
        return True
    if armed and now < hold_until:
        return False
    if current:
        status, body = exchange("POST", f"{AUTH_URL}/refresh?{urllib.parse.urlencode({'token': current})}")
    else:
        status, body = exchange("POST", f"{AUTH_URL}/token")
    if status != 200 or not body or not body.get("token"):
        if armed:
            with state_lock:
                next_auth_draw = time.time() + 8.0
        return False
    with state_lock:
        token = str(body["token"])
        token_exp = time.time() + float(body.get("expires_in") or 8)
        if _session is not None:
            next_auth_draw = token_exp - 1.0
    return True


def _files_read(ident: str) -> tuple[int, bool]:
    """User-visible files status, and whether a retry absorbed an earlier failure."""
    query = urllib.parse.urlencode({"id": ident})
    last = 502
    failed = False
    for attempt in range(3):
        last, _body = exchange("GET", f"{FILES_URL}/read?{query}")
        if last == 200:
            return 200, failed
        if last not in (429, 500, 502, 503) or attempt == 2:
            if last in (500, 502, 503):
                return 502, False
            return last, False
        failed = True
        time.sleep(0.05 * (attempt + 1))
    if last in (500, 502, 503):
        return 502, False
    return last, False


@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    path = request.url.path
    if path in ("/metrics", "/healthz") or path.startswith("/fault") or path.startswith("/entropy"):
        return await call_next(request)
    started = time.perf_counter()
    INFLIGHT.inc()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        elapsed = max(0.0, time.perf_counter() - started)
        INFLIGHT.dec()
        route = request.scope.get("route")
        endpoint = getattr(route, "path", "unmatched")
        LAT.labels(endpoint).observe(elapsed)
        REQS.labels(endpoint, request.method, str(status)).inc()
        _note_user(status, elapsed)


@app.get("/api/checkout")
def checkout(id: str = "hot-1"):
    if not _authorized():
        raise HTTPException(status_code=401, detail="token refresh failed")
    status, row = exchange("GET", f"{STORE_URL}/read?{urllib.parse.urlencode({'id': id})}")
    if status != 200 or row is None:
        code = 404 if status == 404 else (status if status >= 400 else 502)
        raise HTTPException(status_code=code, detail="store")
    files_status, absorbed = _files_read(id)
    _note_files(files_status, absorbed)
    if files_status == 200:
        return {"id": id, "store": row, "files": "ok"}
    if files_status == 404:
        raise HTTPException(status_code=404, detail="upsert has not landed")
    if files_status == 429:
        raise HTTPException(status_code=429, detail="files throttled")
    raise HTTPException(status_code=502, detail="files")


@app.post("/fault/reset")
def reset():
    global _session, next_auth_draw
    _session = None
    next_auth_draw = 0.0
    return {"ok": True}


@app.post("/fault/entropy")
def set_entropy(seed: int = 0, on: bool = True):
    global _session
    if not on:
        _session = None
        return {"entropy_on": False}
    import entropy_draw

    _session = entropy_draw.Session(seed, _checkout_template)
    return {"entropy_on": True}


@app.get("/entropy/bins")
def entropy_bins(since: float = 0, close: int = 0):
    session = _session
    if session is None:
        return {"entropy_on": False, "bins": []}
    return {"entropy_on": True, "bins": session.bins(since, bool(int(close)))}


@app.get("/fault")
def fault_status():
    return {"ok": True}


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
