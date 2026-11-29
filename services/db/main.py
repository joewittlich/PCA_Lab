"""Database mock for module 2.

A healthy query is a few milliseconds. ``scan`` sleeps in proportion to a table size.
``lock`` holds a pool slot after the query so later callers wait. Query duration does not
include that hold: the scan chapter and the lock chapter move different series.

``errors`` fails a fraction of queries and adds latency in proportion to that fraction.
The lesson 2 wave ramps this probability up and back down. Scan and lock are unchanged
when the probability is zero.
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
ERROR_S_AT_RATE_1 = 0.04  # probability 0.80 -> 32 ms added inside the query

app = FastAPI(title="SRE PCA lab database mock")
pool = threading.BoundedSemaphore(POOL_SIZE)
state_lock = threading.Lock()
scan_rows = 0.0
lock_on = False
error_rate = 0.0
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


def _work(rows: float, locked: bool, rate: float) -> None:
    started = time.perf_counter()
    if rows > 0:
        time.sleep(rows * SCAN_S_PER_ROW)
    else:
        time.sleep(random.uniform(0.005, 0.015))
    if rate > 0:
        time.sleep(rate * ERROR_S_AT_RATE_1)
    QUERY.observe(time.perf_counter() - started)
    if rate > 0 and random.random() < rate:
        raise HTTPException(status_code=500, detail="injected db error")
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
        rate = error_rate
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
        _work(rows, locked, rate)
        return {"ok": True}
    finally:
        with state_lock:
            in_use -= 1
            IN_USE.set(in_use)
        pool.release()


@app.post("/fault/scan")
async def set_scan(rows: float = 0):
    global scan_rows
    with state_lock:
        scan_rows = max(0.0, rows)
        current = scan_rows
    return {"scan_rows": current, "lock_on": lock_on}


@app.post("/fault/lock")
async def set_lock(on: bool = True):
    global lock_on
    with state_lock:
        lock_on = on
        current = lock_on
    return {"scan_rows": scan_rows, "lock_on": current}


@app.post("/fault/errors")
async def set_errors(rate: float = 0):
    global error_rate
    with state_lock:
        error_rate = min(1.0, max(0.0, rate))
        current = error_rate
    return {"scan_rows": scan_rows, "lock_on": lock_on, "error_rate": current}


@app.post("/fault/reset")
async def reset():
    global scan_rows, lock_on, error_rate
    with state_lock:
        scan_rows = 0.0
        lock_on = False
        error_rate = 0.0
    return {"scan_rows": 0.0, "lock_on": False, "error_rate": 0.0}


@app.get("/healthz")
async def healthz():
    return {"ok": True}


@app.get("/metrics")
async def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
