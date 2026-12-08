"""Internal store for the morning pipeline.

Seeded keys exist before the batch runs, so a catalog read of a hot key is healthy.
Deadlock aborts a transaction and holds its pool slot. That wait is lock time.
Time spent waiting to acquire a slot is pool time. Disk pressure adds delay and a gauge.
Nothing writes the host disk.
"""

from __future__ import annotations

import random
import threading
import time

from fastapi import FastAPI, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, Gauge, Histogram, generate_latest
from pydantic import BaseModel

POOL_SIZE = 8
POOL_WAIT_S = 2.0
LOCK_HOLD_S = 0.30
DISK_S_AT_FULL = 0.15
HOT_KEYS = [f"hot-{i}" for i in range(1, 33)]

app = FastAPI(title="SRE PCA lab store")
pool = threading.BoundedSemaphore(POOL_SIZE)
state_lock = threading.Lock()
rows: dict[str, dict] = {}
by_seq: list[dict] = []
next_seq = 1
deadlock_rate = 0.0
disk_used = 0.0
_session = None
in_use = 0
waiters = 0

for key in HOT_KEYS:
    rows[key] = {"id": key, "payload": "seed", "seq": 0}

LOCK_WAIT = Histogram(
    "store_lock_wait_seconds",
    "Time a transactional call spent in an injected lock, else a short successful observe",
    buckets=(0.001, 0.005, 0.01, 0.05, 0.1, 0.25, 0.3, 0.5, 1, 2),
)
POOL_WAIT = Histogram(
    "store_pool_wait_seconds",
    "Time a caller waited to acquire a pool slot",
    buckets=(0.001, 0.005, 0.01, 0.05, 0.1, 0.25, 0.5, 1, 2),
)
OP = Histogram(
    "store_op_duration_seconds",
    "Time inside a checked-out store operation, including simulated disk delay",
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2),
)
IN_USE = Gauge("store_pool_in_use", "Pool slots currently checked out")
POOL = Gauge("store_pool_size", "Pool slot count")
WAITERS = Gauge("store_lock_waiters", "Callers blocked on the pool")
DISK = Gauge("store_disk_used_frac", "Simulated disk fill, from 0 to 1")
FAULT = Gauge("morning_fault_active", "1 while this injected fault is on", ["type"])
POOL.set(POOL_SIZE)
DISK.set(0)
FAULT.labels(type="deadlock").set(0)
FAULT.labels(type="disk").set(0)


def _mark() -> None:
    FAULT.labels(type="deadlock").set(1 if deadlock_rate > 0 else 0)
    FAULT.labels(type="disk").set(1 if disk_used > 0 else 0)


def _store_template() -> dict:
    return {
        "store_read_status": {"200": 0, "404": 0, "500": 0, "503": 0},
        "disk_read_s_max": 0.0,
        "pool_wait_s_max": 0.0,
    }


def _note_read(status: int, pool_wait: float, disk_s: float) -> None:
    session = _session
    if session is None:
        return

    def mutate(body: dict) -> None:
        key = str(status)
        counts = body["store_read_status"]
        counts[key] = int(counts.get(key, 0)) + 1
        body["pool_wait_s_max"] = max(float(body["pool_wait_s_max"]), pool_wait)
        body["disk_read_s_max"] = max(float(body["disk_read_s_max"]), disk_s)

    session.update(mutate)


def _armed_disk(kind: str, rate: float, used: float) -> tuple[bool, float]:
    session = _session
    assert session is not None
    dead = False
    if kind == "read":
        n_dead = session.take("deadlock_read")
        n_disk = session.take("disk_read")
        dead = session.fires("deadlock_read", n_dead) or session.explicit_draw("deadlock_read", n_dead) < rate
        frac = session.disk_fraction("disk_read", n_disk)
    elif kind == "write":
        n_dead = session.take("deadlock_write")
        n_disk = session.take("disk_write")
        dead = session.fires("deadlock_write", n_dead) or session.explicit_draw("deadlock_write", n_dead) < rate
        frac = session.disk_fraction("disk_write", n_disk)
    elif kind == "changes":
        n_disk = session.take("disk_changes")
        frac = session.disk_fraction("disk_changes", n_disk)
    else:
        n_disk = session.take("disk_latest")
        frac = session.disk_fraction("disk_latest", n_disk)
    frac = max(frac, used)
    DISK.set(frac)
    return dead, frac * DISK_S_AT_FULL


def _in_slot(transactional: bool, kind: str = "read") -> tuple[float, float]:
    """Acquire a slot, apply disk delay, maybe abort with a lock hold."""
    global in_use, waiters
    session = _session
    with state_lock:
        waiters += 1
        WAITERS.set(waiters)
        used = disk_used
        rate = deadlock_rate if transactional else 0.0
    waited = time.perf_counter()
    acquired = pool.acquire(timeout=POOL_WAIT_S)
    pool_wait = max(0.0, time.perf_counter() - waited)
    POOL_WAIT.observe(pool_wait)
    with state_lock:
        waiters -= 1
        WAITERS.set(waiters)
    if not acquired:
        if session is not None and kind == "read":
            _note_read(503, pool_wait, 0.0)
        raise HTTPException(status_code=503, detail="pool exhausted")
    with state_lock:
        in_use += 1
        IN_USE.set(in_use)
    started = time.perf_counter()
    disk_s = 0.0
    try:
        if session is not None:
            dead, disk_s = _armed_disk(kind, rate, used)
            if disk_s > 0:
                time.sleep(disk_s)
            if dead:
                time.sleep(LOCK_HOLD_S)
                LOCK_WAIT.observe(LOCK_HOLD_S)
                if kind == "read":
                    _note_read(500, pool_wait, disk_s)
                raise HTTPException(status_code=500, detail="deadlock")
        else:
            if used > 0:
                time.sleep(used * DISK_S_AT_FULL)
            if rate > 0 and random.random() < rate:
                time.sleep(LOCK_HOLD_S)
                LOCK_WAIT.observe(LOCK_HOLD_S)
                raise HTTPException(status_code=500, detail="deadlock")
        LOCK_WAIT.observe(0.001)
    finally:
        OP.observe(max(0.0, time.perf_counter() - started))
        with state_lock:
            in_use -= 1
            IN_USE.set(in_use)
        pool.release()
    return pool_wait, disk_s


class WriteBody(BaseModel):
    id: str
    payload: str = ""


@app.post("/write")
def write(body: WriteBody):
    global next_seq
    ident = body.id
    if not ident:
        raise HTTPException(status_code=400, detail="id is required")
    _in_slot(True, "write")
    with state_lock:
        seq = next_seq
        next_seq += 1
        row = {"id": ident, "payload": body.payload, "seq": seq}
        rows[ident] = row
        by_seq.append(row)
    return row


@app.get("/read")
def read(id: str):
    pool_wait, disk_s = _in_slot(True, "read")
    with state_lock:
        row = rows.get(id)
    if row is None:
        _note_read(404, pool_wait, disk_s)
        raise HTTPException(status_code=404, detail="not in store")
    _note_read(200, pool_wait, disk_s)
    return row


@app.get("/latest")
def latest():
    _in_slot(False, "latest")
    with state_lock:
        if by_seq:
            return by_seq[-1]
        return rows["hot-1"]


@app.get("/changes")
def changes(after: int = 0, limit: int = 50):
    _in_slot(False, "changes")
    with state_lock:
        start = max(0, after)
        page = list(by_seq[start:start + max(1, min(limit, 200))])
    cursor = page[-1]["seq"] if page else after
    return {"rows": page, "cursor": cursor}


@app.post("/fault/deadlock")
def set_deadlock(rate: float = 0):
    global deadlock_rate
    with state_lock:
        deadlock_rate = min(1.0, max(0.0, rate))
        current = deadlock_rate
        _mark()
    return {"deadlock_rate": current, "disk_used": disk_used}


@app.post("/fault/disk")
def set_disk(used: float = 0):
    global disk_used
    with state_lock:
        disk_used = min(1.0, max(0.0, used))
        current = disk_used
        DISK.set(current)
        _mark()
    return {"deadlock_rate": deadlock_rate, "disk_used": current}


@app.post("/fault/reset")
def reset():
    global deadlock_rate, disk_used, _session
    _session = None
    with state_lock:
        deadlock_rate = 0.0
        disk_used = 0.0
        DISK.set(0)
        _mark()
    return {"deadlock_rate": 0.0, "disk_used": 0.0}


@app.post("/fault/entropy")
def set_entropy(seed: int = 0, on: bool = True):
    global _session
    if not on:
        _session = None
        return {"entropy_on": False}
    import entropy_draw

    _session = entropy_draw.Session(seed, _store_template)
    return {"entropy_on": True}


@app.get("/entropy/bins")
def entropy_bins(since: float = 0, close: int = 0):
    session = _session
    if session is None:
        return {"entropy_on": False, "bins": []}
    return {"entropy_on": True, "bins": session.bins(since, bool(int(close)))}


@app.get("/fault")
def fault_status():
    return {"deadlock_rate": deadlock_rate, "disk_used": disk_used, "rows": len(rows)}


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
