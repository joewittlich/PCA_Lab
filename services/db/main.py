"""Database mock for module 2.

A healthy query is a few milliseconds. ``scan`` sleeps in proportion to a table size.
``lock`` holds a pool slot after the query so later callers wait. Query duration does not
include that hold: the scan chapter and the lock chapter move different series.
"""

from __future__ import annotations

import random
import threading
import time

from fastapi import FastAPI, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, Gauge, Histogram, generate_latest

POOL_SIZE = 8
POOL_WAIT_S = 8.0
LOCK_HOLD_S = 1.5
SCAN_S_PER_ROW = 2.5e-6  # 100_000 rows -> 0.25 s, under the pool's capacity at the lesson's rate

app = FastAPI(title="SRE PCA lab database mock")
pool = threading.BoundedSemaphore(POOL_SIZE)
state_lock = threading.Lock()
scan_rows = 0.0
lock_on = False
in_use = 0
waiters = 0

QUERY = Histogram(
    "db_query_duration_seconds",
    "Time spent inside a checked-out query, excluding queue wait",
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
)
LOCK_WAIT = Histogram(
    "db_lock_wait_seconds",
    "Time a caller waited for a pool slot",
    buckets=(0.001, 0.01, 0.05, 0.1, 0.25, 0.5, 1, 1.5, 2.5, 5, 8),
)
IN_USE = Gauge("db_pool_in_use", "Pool slots currently checked out")
POOL = Gauge("db_pool_size", "Pool slot count")
WAITERS = Gauge("db_lock_waiters", "Callers blocked on the pool")
POOL.set(POOL_SIZE)


def _work(rows: float, locked: bool) -> None:
    started = time.perf_counter()
    if rows > 0:
        time.sleep(rows * SCAN_S_PER_ROW)
    else:
        time.sleep(random.uniform(0.005, 0.015))
    QUERY.observe(time.perf_counter() - started)
    if locked:
        time.sleep(LOCK_HOLD_S)


@app.get("/query")
def query():
    global in_use, waiters
    with state_lock:
        waiters += 1
        WAITERS.set(waiters)
        rows = scan_rows
        locked = lock_on
    waited = time.perf_counter()
    acquired = pool.acquire(timeout=POOL_WAIT_S)
    LOCK_WAIT.observe(time.perf_counter() - waited)
    with state_lock:
        waiters -= 1
        WAITERS.set(waiters)
    if not acquired:
        raise HTTPException(status_code=503, detail="pool exhausted")
    with state_lock:
        in_use += 1
        IN_USE.set(in_use)
    try:
        _work(rows, locked)
        return {"ok": True}
    finally:
        with state_lock:
            in_use -= 1
            IN_USE.set(in_use)
        pool.release()


@app.post("/fault/scan")
def set_scan(rows: float = 0):
    global scan_rows
    with state_lock:
        scan_rows = max(0.0, rows)
        current = scan_rows
    return {"scan_rows": current, "lock_on": lock_on}


@app.post("/fault/lock")
def set_lock(on: bool = True):
    global lock_on
    with state_lock:
        lock_on = on
        current = lock_on
    return {"scan_rows": scan_rows, "lock_on": current}


@app.post("/fault/reset")
def reset():
    global scan_rows, lock_on
    with state_lock:
        scan_rows = 0.0
        lock_on = False
    return {"scan_rows": 0.0, "lock_on": False}


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
