"""Short-lived tokens for the morning stack.

A successful refresh is ordinary. The refresh fault makes both issue and refresh return 401
so a caller that keeps its expired token stays unauthorized until the fault is cleared.
"""

from __future__ import annotations

import os
import secrets
import threading
import time

from fastapi import FastAPI, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, generate_latest

TTL_S = float(os.getenv("AUTH_TTL_S", "8"))

app = FastAPI(title="SRE PCA lab auth")
state_lock = threading.Lock()
tokens: dict[str, float] = {}
refresh_fail = False
_session = None


def _auth_template() -> dict:
    return {"auth": {"issue_fail": 0, "refresh_fail": 0, "refresh_ok": 0}}


def _note_auth(field: str) -> None:
    session = _session
    if session is None:
        return

    def mutate(body: dict) -> None:
        body["auth"][field] = int(body["auth"][field]) + 1

    session.update(mutate)

REFRESH = Counter("auth_refresh_total", "Token issue and refresh attempts", ["result"])
FAULT = Gauge("morning_fault_active", "1 while this injected fault is on", ["type"])
REFRESH.labels(result="ok").inc(0)
REFRESH.labels(result="fail").inc(0)
FAULT.labels(type="auth_refresh").set(0)


def _reject(on: bool) -> None:
    global refresh_fail
    with state_lock:
        refresh_fail = on
        FAULT.labels(type="auth_refresh").set(1 if on else 0)


def _mint(previous: str | None) -> dict:
    session = _session
    if session is not None:
        stream = "auth_refresh" if previous else "auth_issue"
        n = session.take(stream)
        if session.fires(stream, n):
            _note_auth("refresh_fail" if previous else "issue_fail")
            REFRESH.labels(result="fail").inc()
            raise HTTPException(status_code=401, detail="token refresh failed")
        _note_auth("refresh_ok")
        token = secrets.token_hex(8)
        expires = time.time() + TTL_S
        with state_lock:
            if previous:
                tokens.pop(previous, None)
            tokens[token] = expires
        REFRESH.labels(result="ok").inc()
        return {"token": token, "expires_in": TTL_S}
    with state_lock:
        failing = refresh_fail
        if previous is not None and previous not in tokens and not failing:
            failing = True
    if failing:
        REFRESH.labels(result="fail").inc()
        raise HTTPException(status_code=401, detail="token refresh failed")
    token = secrets.token_hex(8)
    expires = time.time() + TTL_S
    with state_lock:
        if previous:
            tokens.pop(previous, None)
        tokens[token] = expires
    REFRESH.labels(result="ok").inc()
    return {"token": token, "expires_in": TTL_S}


@app.post("/token")
def issue():
    return _mint(None)


@app.post("/refresh")
def refresh(token: str):
    return _mint(token)


@app.get("/check")
def check(token: str):
    with state_lock:
        expires = tokens.get(token, 0.0)
    if expires <= time.time():
        raise HTTPException(status_code=401, detail="token expired")
    return {"ok": True}


@app.post("/fault/refresh")
def set_refresh(on: bool = True):
    _reject(on)
    return {"refresh_fail": on}


@app.post("/fault/reset")
def reset():
    global _session
    _session = None
    _reject(False)
    return {"refresh_fail": False}


@app.post("/fault/entropy")
def set_entropy(seed: int = 0, on: bool = True):
    global _session
    if not on:
        _session = None
        return {"entropy_on": False}
    import entropy_draw

    _session = entropy_draw.Session(seed, _auth_template)
    return {"entropy_on": True}


@app.get("/entropy/bins")
def entropy_bins(since: float = 0, close: int = 0):
    session = _session
    if session is None:
        return {"entropy_on": False, "bins": []}
    return {"entropy_on": True, "bins": session.bins(since, bool(int(close)))}


@app.get("/fault")
def fault_status():
    return {"refresh_fail": refresh_fail, "ttl_s": TTL_S}


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
