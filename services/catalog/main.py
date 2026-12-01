"""User-facing catalog. Reads the store. Does not read the black box.

A hot key is seeded, so quiet traffic is 200. /api/latest reads the batch cursor, then the
store, with two extra tries. While the worker keeps up, that key is present. When the worker
stops acking, the cursor moves and the key stays missing.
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
BATCH_URL = os.getenv("BATCH_URL", "http://batch:8000")
AUTH_URL = os.getenv("AUTH_URL", "http://auth:8000")
SEED = "hot-1"

app = FastAPI(title="SRE PCA lab catalog")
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


def _catalog_template() -> dict:
    return {
        "user_n": {"catalog": 0},
        "user_status": {"catalog": {code: 0 for code in _USER_CODES}},
        "user_hist": {"catalog": [0] * 11},
        "latest_404": 0,
    }


def _note_catalog(status: int, seconds: float, latest: bool) -> None:
    session = _session
    if session is None:
        return
    import entropy_draw

    cell = entropy_draw.hist_bin(seconds)
    code = str(status)

    def mutate(body: dict) -> None:
        body["user_n"]["catalog"] += 1
        counts = body["user_status"]["catalog"]
        counts[code] = int(counts.get(code, 0)) + 1
        body["user_hist"]["catalog"][cell] += 1
        if latest:
            body["latest_404"] += 1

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


def _read_store(ident: str) -> tuple[int, dict | None]:
    return exchange("GET", f"{STORE_URL}/read?{urllib.parse.urlencode({'id': ident})}")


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
        _note_catalog(status, elapsed, latest=path == "/api/latest" and status == 404)


@app.get("/api/item")
def item(id: str = SEED):
    if not _authorized():
        raise HTTPException(status_code=401, detail="token refresh failed")
    status, body = _read_store(id)
    if status == 200 and body is not None:
        return body
    if status == 404:
        raise HTTPException(status_code=404, detail="not in store")
    raise HTTPException(status_code=status if status >= 400 else 502, detail="store")


@app.get("/api/latest")
def latest():
    if not _authorized():
        raise HTTPException(status_code=401, detail="token refresh failed")
    status, cursor = exchange("GET", f"{BATCH_URL}/cursor")
    ident = (cursor or {}).get("id") if status == 200 else None
    if not ident:
        ident = SEED
    last_status = 502
    for attempt in range(3):
        last_status, body = _read_store(str(ident))
        if last_status == 200 and body is not None:
            return body
        if last_status != 404 or attempt == 2:
            break
        time.sleep(0.025)
    if last_status == 404:
        raise HTTPException(status_code=404, detail="not in store yet")
    raise HTTPException(status_code=last_status if last_status >= 400 else 502, detail="store")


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

    _session = entropy_draw.Session(seed, _catalog_template)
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
