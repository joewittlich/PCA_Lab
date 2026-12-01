"""Reads committed store rows and upserts one record at a time to the black box.

Retries are two extra attempts. A failed refresh is not counted as an upsert error:
the token fault has its own series. Upsert status and latency are what the lab scores.
"""

from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from fastapi import FastAPI, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

STORE_URL = os.getenv("STORE_URL", "http://store:8000")
FILES_URL = os.getenv("FILES_URL", "http://files:8000")
AUTH_URL = os.getenv("AUTH_URL", "http://auth:8000")

app = FastAPI(title="SRE PCA lab sync")
state_lock = threading.Lock()
token: str | None = None
token_exp = 0.0
next_auth_draw = 0.0
_session = None
cursor = 0

REQS = Counter("sync_requests_total", "Black-box upsert attempts", ["op", "status"])
LAT = Histogram(
    "sync_request_duration_seconds",
    "Black-box upsert latency, including retries as separate observations",
    ["op"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
)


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


def _upsert_template() -> dict:
    return {"files_upsert": {"500": 0, "429": 0, "404": 0, "absorbed": 0, "gave_up": 0}}


def _note_upsert(field: str) -> None:
    session = _session
    if session is None:
        return

    def mutate(body: dict) -> None:
        counts = body["files_upsert"]
        counts[field] = int(counts.get(field, 0)) + 1

    session.update(mutate)


def _note_give_up(status: int) -> None:
    _note_upsert("gave_up")
    if status in (500, 429, 404):
        _note_upsert(str(status))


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


def _upsert(row: dict) -> bool:
    payload = {"id": row["id"], "payload": row.get("payload") or ""}
    failed = False
    last = 502
    for attempt in range(3):
        started = time.perf_counter()
        status, _body = exchange("POST", f"{FILES_URL}/upsert", payload)
        LAT.labels(op="upsert").observe(max(0.0, time.perf_counter() - started))
        REQS.labels(op="upsert", status=str(status)).inc()
        last = status
        if status == 200:
            if failed:
                _note_upsert("absorbed")
            return True
        if status not in (429, 500, 502, 503) or attempt == 2:
            _note_give_up(last)
            return False
        failed = True
        time.sleep(0.05 * (attempt + 1))
    _note_give_up(last)
    return False


def _loop() -> None:
    global cursor
    while True:
        try:
            if not _authorized():
                time.sleep(0.5)
                continue
            status, body = exchange("GET", f"{STORE_URL}/changes?after={cursor}&limit=50")
            rows = (body or {}).get("rows") if status == 200 else None
            if not rows:
                time.sleep(0.1)
                continue
            for row in rows:
                if not _upsert(row):
                    break
                with state_lock:
                    cursor = int(row["seq"])
        except Exception:
            time.sleep(0.2)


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

    _session = entropy_draw.Session(seed, _upsert_template)
    return {"entropy_on": True}


@app.get("/entropy/bins")
def entropy_bins(since: float = 0, close: int = 0):
    session = _session
    if session is None:
        return {"entropy_on": False, "bins": []}
    return {"entropy_on": True, "bins": session.bins(since, bool(int(close)))}


@app.get("/fault")
def fault_status():
    return {"cursor": cursor}


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


threading.Thread(target=_loop, name="sync", daemon=True).start()
