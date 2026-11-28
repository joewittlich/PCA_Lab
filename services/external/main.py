"""Black-box dependency for module 2.

The lab scores the caller's latency and errors, not this service's metrics.
The /metrics endpoint exists so Prometheus can show the target as up.
"""

from __future__ import annotations

import random
import threading
import time

from fastapi import FastAPI, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, Gauge, generate_latest

app = FastAPI(title="SRE PCA lab external mock")
state_lock = threading.Lock()
latency_ms = 0.0
error_rate = 0.0
UP = Gauge("external_up", "1 while the process is serving")
UP.set(1)


@app.get("/work")
def work():
    with state_lock:
        delay = latency_ms
        rate = error_rate
    if delay > 0:
        time.sleep(delay / 1000.0)
    if rate > 0 and random.random() < rate:
        raise HTTPException(status_code=500, detail="external failed")
    return {"ok": True}


@app.post("/fault/latency")
def set_latency(ms: float = 0):
    global latency_ms
    with state_lock:
        latency_ms = max(0.0, ms)
        current = latency_ms
    return {"latency_ms": current, "error_rate": error_rate}


@app.post("/fault/errors")
def set_errors(rate: float = 0):
    global error_rate
    with state_lock:
        error_rate = min(1.0, max(0.0, rate))
        current = error_rate
    return {"latency_ms": latency_ms, "error_rate": current}


@app.post("/fault/reset")
def reset():
    global latency_ms, error_rate
    with state_lock:
        latency_ms = 0.0
        error_rate = 0.0
    return {"latency_ms": 0.0, "error_rate": 0.0}


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
