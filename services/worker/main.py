"""Consumes one queue message at a time, transforms it, and writes the store.

Ack off means the worker stops pulling. Depth rises and the dead-letter count does not.
A poison message is nacked. The queue dead-letters it after two extra deliveries.
Store writes get two extra attempts.
"""

from __future__ import annotations

import json
import os
import random
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from fastapi import FastAPI, Response
from prometheus_client import CONTENT_TYPE_LATEST, Gauge, generate_latest

QUEUE_URL = os.getenv("QUEUE_URL", "http://queue:8000")
STORE_URL = os.getenv("STORE_URL", "http://store:8000")

app = FastAPI(title="SRE PCA lab worker")
state_lock = threading.Lock()
ack_on = True
poison_rate = 0.0
_session = None


def _worker_template() -> dict:
    return {"worker": {"skips": 0, "poison_nack": 0, "write_fail_nack": 0, "ack": 0}}


def _note_worker(field: str) -> None:
    session = _session
    if session is None:
        return

    def mutate(body: dict) -> None:
        body["worker"][field] = int(body["worker"][field]) + 1

    session.update(mutate)


FAULT = Gauge("morning_fault_active", "1 while this injected fault is on", ["type"])
FAULT.labels(type="worker_ack").set(0)
FAULT.labels(type="poison").set(0)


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


def _mark() -> None:
    FAULT.labels(type="worker_ack").set(0 if ack_on else 1)
    FAULT.labels(type="poison").set(1 if poison_rate > 0 else 0)


def _write(message: dict) -> bool:
    payload = {"id": message["id"], "payload": str(message.get("payload") or "").upper()}
    for attempt in range(3):
        status, _body = exchange("POST", f"{STORE_URL}/write", payload)
        if status == 200:
            return True
        if status not in (429, 500, 502, 503) or attempt == 2:
            return False
        time.sleep(0.05 * (attempt + 1))
    return False


def _settle(path: str, message_id: str) -> None:
    query = urllib.parse.urlencode({"id": message_id})
    exchange("POST", f"{QUEUE_URL}{path}?{query}")


def _loop() -> None:
    while True:
        try:
            _once()
        except Exception:
            time.sleep(0.2)


def _once() -> None:
    session = _session
    with state_lock:
        pulling = ack_on
    if session is not None:
        n = session.take("pull_skip")
        if not pulling or session.fires("pull_skip", n):
            _note_worker("skips")
            time.sleep(0.05)
            return
    else:
        if not pulling:
            time.sleep(0.05)
            return
    status, body = exchange("GET", f"{QUEUE_URL}/next")
    message = (body or {}).get("message") if status == 200 else None
    if not message:
        time.sleep(0.05)
        return
    with state_lock:
        rate = poison_rate
    if session is not None:
        n = session.take("poison")
        if session.fires("poison", n) or session.explicit_draw("poison", n) < rate:
            _note_worker("poison_nack")
            _settle("/nack", message["id"])
            return
    else:
        if rate > 0 and random.random() < rate:
            _settle("/nack", message["id"])
            return
    if _write(message):
        _note_worker("ack")
        _settle("/ack", message["id"])
    else:
        _note_worker("write_fail_nack")
        _settle("/nack", message["id"])


@app.post("/fault/ack")
def set_ack(on: bool = True):
    global ack_on
    with state_lock:
        ack_on = on
        _mark()
        current = ack_on
    return {"ack_on": current, "poison_rate": poison_rate}


@app.post("/fault/poison")
def set_poison(rate: float = 0):
    global poison_rate
    with state_lock:
        poison_rate = min(1.0, max(0.0, rate))
        _mark()
        current = poison_rate
    return {"ack_on": ack_on, "poison_rate": current}


@app.post("/fault/reset")
def reset():
    global ack_on, poison_rate, _session
    _session = None
    with state_lock:
        ack_on = True
        poison_rate = 0.0
        _mark()
    return {"ack_on": True, "poison_rate": 0.0}


@app.post("/fault/entropy")
def set_entropy(seed: int = 0, on: bool = True):
    global _session
    if not on:
        _session = None
        return {"entropy_on": False}
    import entropy_draw

    _session = entropy_draw.Session(seed, _worker_template)
    return {"entropy_on": True}


@app.get("/entropy/bins")
def entropy_bins(since: float = 0, close: int = 0):
    session = _session
    if session is None:
        return {"entropy_on": False, "bins": []}
    return {"entropy_on": True, "bins": session.bins(since, bool(int(close)))}


@app.get("/fault")
def fault_status():
    return {"ack_on": ack_on, "poison_rate": poison_rate}


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


threading.Thread(target=_loop, name="worker", daemon=True).start()
