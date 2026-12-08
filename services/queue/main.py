"""In-memory queue. One message per publish. Two extra nacks, then the dead-letter counter.

Depth is messages waiting to be delivered. In-flight is delivered and not yet acked.
Stopping the worker leaves messages in depth and does not increment the dead-letter counter.
"""

from __future__ import annotations

import random
import threading
from collections import deque

from fastapi import FastAPI, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, generate_latest
from pydantic import BaseModel

# One delivery plus two redeliveries, then dead-letter.
MAX_ATTEMPTS = 2

app = FastAPI(title="SRE PCA lab queue")
state_lock = threading.Lock()
ready: deque[dict] = deque()
inflight: dict[str, dict] = {}
throttle_rate = 0.0
_session = None

DEPTH = Gauge("queue_depth", "Messages waiting to be delivered")
INFLIGHT = Gauge("queue_inflight", "Messages delivered and not yet acked or nacked")
DLQ = Counter("queue_dlq_total", "Messages moved to the dead letter count")
PUBLISHED = Counter("queue_published_total", "Messages accepted onto the queue")
FAULT = Gauge("morning_fault_active", "1 while this injected fault is on", ["type"])
DLQ.inc(0)
PUBLISHED.inc(0)
FAULT.labels(type="queue_throttle").set(0)
DEPTH.set(0)
INFLIGHT.set(0)


def _sync_gauges() -> None:
    DEPTH.set(len(ready))
    INFLIGHT.set(len(inflight))


def _queue_template() -> dict:
    return {"dlq": 0, "queue_depth_end": 0}


def _note_queue(dlq_inc: int = 0) -> None:
    session = _session
    if session is None:
        return
    depth = len(ready)

    def mutate(body: dict) -> None:
        body["dlq"] = int(body.get("dlq") or 0) + dlq_inc
        body["queue_depth_end"] = depth

    session.update(mutate)


class PublishBody(BaseModel):
    id: str
    payload: str = ""


@app.post("/publish")
def publish(body: PublishBody):
    session = _session
    with state_lock:
        rate = throttle_rate
    if session is not None:
        n = session.take("publish_throttle")
        if session.fires("publish_throttle", n) or session.explicit_draw("publish_throttle", n) < rate:
            _note_queue(0)
            raise HTTPException(status_code=429, detail="publish throttled")
    else:
        if rate > 0 and random.random() < rate:
            raise HTTPException(status_code=429, detail="publish throttled")
    message = {"id": body.id, "payload": body.payload, "attempts": 0}
    if not message["id"]:
        raise HTTPException(status_code=400, detail="id is required")
    with state_lock:
        ready.append(message)
        _sync_gauges()
        depth = len(ready)
    _note_queue(0)
    PUBLISHED.inc()
    return {"ok": True, "depth": depth}


@app.get("/next")
def next_message():
    with state_lock:
        if not ready:
            _sync_gauges()
            return {"message": None}
        message = ready.popleft()
        inflight[message["id"]] = message
        _sync_gauges()
    return {"message": message}


@app.post("/ack")
def ack(id: str):
    with state_lock:
        inflight.pop(id, None)
        _sync_gauges()
        depth = len(ready)
    return {"ok": True, "depth": depth}


@app.post("/nack")
def nack(id: str):
    with state_lock:
        message = inflight.pop(id, None)
        if message is None:
            _sync_gauges()
            return {"ok": True, "dead": False, "depth": len(ready)}
        message["attempts"] += 1
        dead = message["attempts"] > MAX_ATTEMPTS
        if dead:
            DLQ.inc()
        else:
            ready.append(message)
        _sync_gauges()
        depth = len(ready)
    if dead:
        _note_queue(1)
    else:
        _note_queue(0)
    return {"ok": True, "dead": dead, "depth": depth}


@app.post("/fault/throttle")
def set_throttle(rate: float = 0):
    global throttle_rate
    with state_lock:
        throttle_rate = min(1.0, max(0.0, rate))
        current = throttle_rate
        FAULT.labels(type="queue_throttle").set(1 if current > 0 else 0)
    return {"throttle_rate": current}


@app.post("/fault/reset")
def reset():
    global throttle_rate, _session
    _session = None
    with state_lock:
        throttle_rate = 0.0
        FAULT.labels(type="queue_throttle").set(0)
    return {"throttle_rate": 0.0}


@app.post("/fault/entropy")
def set_entropy(seed: int = 0, on: bool = True):
    global _session
    if not on:
        _session = None
        return {"entropy_on": False}
    import entropy_draw

    _session = entropy_draw.Session(seed, _queue_template)
    return {"entropy_on": True}


@app.get("/entropy/bins")
def entropy_bins(since: float = 0, close: int = 0):
    session = _session
    if session is None:
        return {"entropy_on": False, "bins": []}
    return {"entropy_on": True, "bins": session.bins(since, bool(int(close)))}


@app.get("/fault")
def fault_status():
    with state_lock:
        return {"throttle_rate": throttle_rate, "depth": len(ready), "inflight": len(inflight)}


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
