"""Morning batch. One thread, one message at a time, no sleep between the spin and the publish.

BATCH_INTERVAL_S is the cap that keeps the worker ahead on this machine. The spin is what
moves batch CPU. A healthy run does not set a fault gauge. Two extra publish attempts on 429.
"""

from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request

from fastapi import FastAPI, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, generate_latest

QUEUE_URL = os.getenv("QUEUE_URL", "http://queue:8000")
INTERVAL_S = float(os.getenv("BATCH_INTERVAL_S", "0.05"))
SPIN_S = float(os.getenv("BATCH_SPIN_S", "0.012"))

app = FastAPI(title="SRE PCA lab batch")
state_lock = threading.Lock()
running = False
seq = 0
last_id: str | None = None
_session = None

REGIME = Gauge("morning_regime", "1 while a morning regime is on", ["name"])
ATTEMPTS = Counter("batch_publish_attempts_total", "Publish attempts by HTTP result", ["result"])
REGIME.labels(name="pipeline").set(0)


def exchange(method: str, url: str, payload: dict | None = None, timeout: float = 2.0) -> tuple[int, dict | None]:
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
        exc.read()
        return exc.code, None
    except (urllib.error.URLError, TimeoutError, OSError):
        return 502, None


def _publish_template() -> dict:
    return {"publish": {"ok": 0, "throttle": 0, "absorbed": 0, "gave_up": 0}}


def _note_publish(field: str) -> None:
    session = _session
    if session is None:
        return

    def mutate(body: dict) -> None:
        body["publish"][field] = int(body["publish"][field]) + 1

    session.update(mutate)


def _spin(seconds: float) -> None:
    deadline = time.perf_counter() + seconds
    value = 0
    while time.perf_counter() < deadline:
        value = (value * 1103515245 + 12345) & 0x7FFFFFFF


def _publish(message_id: str) -> bool:
    payload = {"id": message_id, "payload": message_id}
    failed = False
    for attempt in range(3):
        status, _body = exchange("POST", f"{QUEUE_URL}/publish", payload)
        ATTEMPTS.labels(result=str(status)).inc()
        if status == 200:
            _note_publish("absorbed" if failed else "ok")
            return True
        if status == 429:
            _note_publish("throttle")
        if status not in (429, 500, 502, 503) or attempt == 2:
            ATTEMPTS.labels(result="gave_up").inc()
            _note_publish("gave_up")
            return False
        failed = True
        time.sleep(0.05 * (attempt + 1))
    return False


def _loop() -> None:
    global seq, last_id
    while True:
        with state_lock:
            active = running
        if not active:
            time.sleep(0.05)
            continue
        started = time.perf_counter()
        _spin(SPIN_S)
        with state_lock:
            seq += 1
            message_id = f"b-{seq}"
        if _publish(message_id):
            with state_lock:
                last_id = message_id
        remaining = INTERVAL_S - (time.perf_counter() - started)
        if remaining > 0:
            time.sleep(remaining)


@app.post("/fault/run")
def set_run(on: bool = True):
    global running
    with state_lock:
        running = on
        REGIME.labels(name="pipeline").set(1 if on else 0)
        current = running
    return {"running": current}


@app.post("/fault/reset")
def reset():
    global _session
    _session = None
    return set_run(False)


@app.post("/fault/entropy")
def set_entropy(seed: int = 0, on: bool = True):
    global _session
    if not on:
        _session = None
        return {"entropy_on": False}
    import entropy_draw

    _session = entropy_draw.Session(seed, _publish_template)
    return {"entropy_on": True}


@app.get("/entropy/bins")
def entropy_bins(since: float = 0, close: int = 0):
    session = _session
    if session is None:
        return {"entropy_on": False, "bins": []}
    return {"entropy_on": True, "bins": session.bins(since, bool(int(close)))}


@app.get("/cursor")
def cursor():
    with state_lock:
        return {"id": last_id, "seq": seq, "running": running}


@app.get("/fault")
def fault_status():
    with state_lock:
        return {"running": running, "seq": seq, "last_id": last_id}


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


threading.Thread(target=_loop, name="batch", daemon=True).start()
