"""Black-box file store. Callers record latency and status. This process publishes almost nothing.

Seeded keys exist so checkout of a hot key is healthy before sync has upserted batch rows.
Injected 500, 429, and 404 apply to read and upsert alike.
"""

from __future__ import annotations

import random
import threading

from fastapi import FastAPI, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, Gauge, generate_latest
from pydantic import BaseModel

HOT_KEYS = [f"hot-{i}" for i in range(1, 33)]

app = FastAPI(title="SRE PCA lab files")
state_lock = threading.Lock()
saved: dict[str, str] = {key: "seed" for key in HOT_KEYS}
error_rate = 0.0
throttle_rate = 0.0
missing_rate = 0.0
_session = None

UP = Gauge("files_up", "1 while the process is serving")
FAULT = Gauge("morning_fault_active", "1 while this injected fault is on", ["type"])
UP.set(1)
FAULT.labels(type="files_errors").set(0)
FAULT.labels(type="files_throttle").set(0)


def _mark() -> None:
    FAULT.labels(type="files_errors").set(1 if error_rate > 0 else 0)
    FAULT.labels(type="files_throttle").set(1 if throttle_rate > 0 else 0)


def _maybe_fail(op: str) -> None:
    session = _session
    with state_lock:
        error = error_rate
        throttle = throttle_rate
        missing = missing_rate
    if session is not None:
        streams = (f"files_{op}_500", f"files_{op}_429", f"files_{op}_404")
        drawn = [(name, session.take(name)) for name in streams]
        import entropy_draw

        code = entropy_draw.decide_files(
            session.explicit_draw(*drawn[0]) < error or session.fires(*drawn[0]),
            session.explicit_draw(*drawn[1]) < throttle or session.fires(*drawn[1]),
            session.explicit_draw(*drawn[2]) < missing or session.fires(*drawn[2]),
        )
        if code == 500:
            raise HTTPException(status_code=500, detail="files failed")
        if code == 429:
            raise HTTPException(status_code=429, detail="files throttled")
        if code == 404:
            raise HTTPException(status_code=404, detail="files missing")
        return
    if error > 0 and random.random() < error:
        raise HTTPException(status_code=500, detail="files failed")
    if throttle > 0 and random.random() < throttle:
        raise HTTPException(status_code=429, detail="files throttled")
    if missing > 0 and random.random() < missing:
        raise HTTPException(status_code=404, detail="files missing")


class UpsertBody(BaseModel):
    id: str
    payload: str = ""


@app.post("/upsert")
def upsert(body: UpsertBody):
    ident = body.id
    if not ident:
        raise HTTPException(status_code=400, detail="id is required")
    _maybe_fail("upsert")
    with state_lock:
        saved[ident] = body.payload
    return {"ok": True, "id": ident}


@app.get("/read")
def read(id: str):
    _maybe_fail("read")
    with state_lock:
        if id not in saved:
            raise HTTPException(status_code=404, detail="upsert has not landed")
        payload = saved[id]
    return {"id": id, "payload": payload}


@app.post("/fault/errors")
def set_errors(rate: float = 0):
    global error_rate
    with state_lock:
        error_rate = min(1.0, max(0.0, rate))
        current = error_rate
        _mark()
    return {"error_rate": current, "throttle_rate": throttle_rate, "missing_rate": missing_rate}


@app.post("/fault/throttle")
def set_throttle(rate: float = 0):
    global throttle_rate
    with state_lock:
        throttle_rate = min(1.0, max(0.0, rate))
        current = throttle_rate
        _mark()
    return {"error_rate": error_rate, "throttle_rate": current, "missing_rate": missing_rate}


@app.post("/fault/missing")
def set_missing(rate: float = 0):
    global missing_rate
    with state_lock:
        missing_rate = min(1.0, max(0.0, rate))
        current = missing_rate
    return {"error_rate": error_rate, "throttle_rate": throttle_rate, "missing_rate": current}


@app.post("/fault/reset")
def reset():
    global error_rate, throttle_rate, missing_rate, _session
    _session = None
    with state_lock:
        error_rate = 0.0
        throttle_rate = 0.0
        missing_rate = 0.0
        _mark()
    return {"error_rate": 0.0, "throttle_rate": 0.0, "missing_rate": 0.0}


@app.post("/fault/entropy")
def set_entropy(seed: int = 0, on: bool = True):
    global _session
    if not on:
        _session = None
        return {"entropy_on": False}
    import entropy_draw

    _session = entropy_draw.Session(seed, dict)
    return {"entropy_on": True}


@app.get("/entropy/bins")
def entropy_bins(since: float = 0, close: int = 0):
    session = _session
    if session is None:
        return {"entropy_on": False, "bins": []}
    return {"entropy_on": True, "bins": session.bins(since, bool(int(close)))}


@app.get("/fault")
def fault_status():
    return {"error_rate": error_rate, "throttle_rate": throttle_rate, "missing_rate": missing_rate}


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
