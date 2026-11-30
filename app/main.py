"""Demo service for the SRE PCA lab.

A tiny FastAPI app that:
  * exposes Prometheus metrics at /metrics (prometheus_client)
  * optionally pushes OpenTelemetry metrics + traces to the OTel Collector (OTLP/HTTP)
  * lets you inject faults at runtime (latency, CPU burn, errors) via HTTP or env vars

Fault toggles (HTTP):
  GET  /fault                       -> current fault state
  POST /fault/latency?ms=300        -> add 300 ms (+ jitter) to every API request (0 = off)
  POST /fault/cpu?on=true           -> start/stop a background CPU burner
  POST /fault/errors?rate=0.2       -> return HTTP 500 for 20% of API requests (0 = off)
  POST /fault/retries?count=2       -> retry a failed attempt this many extra times
  POST /fault/client-retries?count=1 -> ask k6 to retry a failed request this many extra times
  POST /fault/downstream?ms=2000    -> extra delay standing in for a downstream call
  POST /fault/timeout?ms=1000       -> if downstream would take longer, return 504 at this budget
  POST /fault/leak?mb=64            -> hold this many extra megabytes (0 stops growing, memory stays)
  POST /fault/leak?release=true     -> free the held memory
  POST /fault/db-scan?rows=100000   -> full scan on the module 2 database (0 = off)
  POST /fault/db-lock?on=true       -> hold database pool slots so callers queue
  POST /fault/db-errors?rate=0.8    -> fail this fraction of database queries, and slow all of them
  POST /fault/external-latency?ms=400 -> delay the module 2 black box
  POST /fault/external-errors?rate=0.4 -> fail a fraction of black-box calls
  POST /fault/breaker?on=true       -> fail /api/items fast; a bulkhead caps the occasional trial call
  POST /fault/arrival?scale=4       -> arrival multiplier for the day load (1 = quiet, 4 = busy)
  POST /fault/batch?on=true         -> a mild background burn for a scheduled job (not the CPU fault)
  POST /fault/reset                 -> clear every fault except held leak memory

Env defaults: FAULT_LATENCY_MS, FAULT_CPU (true/false), FAULT_ERROR_RATE, BASE_ERROR_RATE (background flake rate, default 0.002).
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import functools
import hashlib
import logging
import os
import random
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

log = logging.getLogger("demo-app")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def _env_bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


DB_URL = os.getenv("DB_URL", "").strip().rstrip("/")
EXTERNAL_URL = os.getenv("EXTERNAL_URL", "").strip().rstrip("/")
DEPENDENCY_MODE = bool(DB_URL or EXTERNAL_URL)


RETRY_BACKOFF_S = 0.25
# Database retries are a different path. They apply only when DB_URL is set and retries > 0.
# The wait is a short random gap, not RETRY_BACKOFF_S.
DB_RETRY_JITTER_S = (0.05, 0.20)
BULKHEAD_SLOTS = 2
BREAKER_PROBE_S = 2.0
_LEAK_CHUNK = 1024 * 1024
_BULKHEAD = threading.BoundedSemaphore(BULKHEAD_SLOTS)
_probe_lock = threading.Lock()
_next_probe_at = 0.0


# --------------------------------------------------------------------------- fault state
class FaultState:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.latency_ms = float(os.getenv("FAULT_LATENCY_MS", "0"))
        self.error_rate = float(os.getenv("FAULT_ERROR_RATE", "0"))
        self.retries = 0
        self.client_retries = 0
        self.downstream_ms = 0.0
        self.timeout_ms = 0.0
        self.cpu_on = False
        self.leak_active = False
        self.db_scan_rows = 0.0
        self.db_lock = False
        self.db_error_rate = 0.0
        self.external_latency_ms = 0.0
        self.external_error_rate = 0.0
        self.breaker = False
        self.arrival_scale = 1.0
        self.batch_on = False
        self._leak_chunks: list[bytearray] = []
        self._batch_stop = threading.Event()
        self._batch_thread: threading.Thread | None = None
        self._cpu_stop = threading.Event()
        self._cpu_threads: list[threading.Thread] = []
        if _env_bool("FAULT_CPU"):
            self.set_cpu(True)

    def set_cpu(self, on: bool) -> None:
        with self.lock:
            if on and not self.cpu_on:
                self._cpu_stop.clear()
                n = int(os.getenv("CPU_BURN_THREADS", "2"))
                self._cpu_threads = [
                    threading.Thread(target=self._burn, daemon=True, name=f"cpu-burn-{i}") for i in range(n)
                ]
                for t in self._cpu_threads:
                    t.start()
                self.cpu_on = True
            elif not on and self.cpu_on:
                self._cpu_stop.set()
                self.cpu_on = False

    def _burn(self) -> None:
        # Pure-Python busy loop: holds the GIL most of the time, so it also slows request handling,
        # which is realistic (noisy neighbour / runaway work).
        x = 0
        while not self._cpu_stop.is_set():
            for _ in range(20_000):
                x = (x * 31 + 7) % 1_000_003
            time.sleep(0.0005)

    def set_arrival(self, scale: float) -> None:
        """Arrival multiplier for the day load. Quiet is 1. Busy is 4. This is not a fault."""
        with self.lock:
            self.arrival_scale = min(4.0, max(1.0, float(scale)))

    def set_batch(self, on: bool) -> None:
        """One mild CPU burn for a scheduled job. It does not set the CPU fault."""
        with self.lock:
            if on and not self.batch_on:
                self._batch_stop.clear()
                self._batch_thread = threading.Thread(target=self._batch_burn, daemon=True, name="batch-burn")
                self._batch_thread.start()
                self.batch_on = True
            elif not on and self.batch_on:
                self._batch_stop.set()
                self.batch_on = False

    def _batch_burn(self) -> None:
        # One thread and a longer pause than the two-thread CPU fault, so the job
        # moves CPU without turning the request path into an error storm.
        x = 0
        while not self._batch_stop.is_set():
            for _ in range(20_000):
                x = (x * 31 + 7) % 1_000_003
            time.sleep(0.02)

    def set_leak(self, mb: float) -> None:
        """Grow held memory up to ``mb``. Zero stops further growth and keeps what is already held."""
        target = max(0, int(mb))
        with self.lock:
            while len(self._leak_chunks) < target:
                self._leak_chunks.append(bytearray(_LEAK_CHUNK))
            self.leak_active = target > 0

    def release_leak(self) -> None:
        with self.lock:
            self._leak_chunks.clear()
            self.leak_active = False

    def snapshot(self) -> dict:
        return {
            "latency_ms": self.latency_ms,
            "cpu_on": self.cpu_on,
            "error_rate": self.error_rate,
            "retries": self.retries,
            "client_retries": self.client_retries,
            "downstream_ms": self.downstream_ms,
            "timeout_ms": self.timeout_ms,
            "leak_mb": float(len(self._leak_chunks)),
            "leak_active": self.leak_active,
            "db_scan_rows": self.db_scan_rows,
            "db_lock": self.db_lock,
            "db_error_rate": self.db_error_rate,
            "external_latency_ms": self.external_latency_ms,
            "external_error_rate": self.external_error_rate,
            "breaker": self.breaker,
            "arrival_scale": self.arrival_scale,
            "batch": self.batch_on,
        }


faults = FaultState()

# --------------------------------------------------------------------------- prometheus metrics
REQS = Counter("http_requests_total", "HTTP requests", ["endpoint", "method", "status"])
LAT = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency",
    ["endpoint"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.2, 0.3, 0.5, 0.75, 1, 1.5, 2.5, 5),
)
INFLIGHT = Gauge("http_requests_in_flight", "In-flight HTTP requests")
QUEUE = Gauge("demo_work_queue_depth", "Simulated internal work queue depth")
FAULT = Gauge("demo_fault_active", "1 if a fault type is currently injected", ["type"])
FAULT_VALUE = Gauge("demo_fault_value", "Configured fault magnitude", ["type"])
REGIME = Gauge("demo_regime_value", "Regime control that is not an injected fault", ["type"])
EXTERNAL_LAT = Histogram(
    "demo_external_request_duration_seconds",
    "Client-side latency of calls to the external service",
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
)
EXTERNAL_REQS = Counter(
    "demo_external_requests_total",
    "Client-side results of calls to the external service",
    ["status"],
)


def _publish_fault_gauges() -> None:
    s = faults.snapshot()
    active = {
        "latency": s["latency_ms"] > 0,
        "cpu": s["cpu_on"],
        "errors": s["error_rate"] > 0,
        "retries": s["retries"] > 0,
        "client_retries": s["client_retries"] > 0,
        "downstream": s["downstream_ms"] > 0,
        "timeout": s["timeout_ms"] > 0,
        "leak": s["leak_active"],
    }
    values = {
        "latency": s["latency_ms"],
        "cpu": 1 if s["cpu_on"] else 0,
        "errors": s["error_rate"],
        "retries": s["retries"],
        "client_retries": s["client_retries"],
        "downstream": s["downstream_ms"],
        "timeout": s["timeout_ms"],
        "leak": s["leak_mb"],
    }
    if DEPENDENCY_MODE:
        active.update({
            "db_scan": s["db_scan_rows"] > 0,
            "db_lock": s["db_lock"],
            "db_errors": s["db_error_rate"] > 0,
            "external_latency": s["external_latency_ms"] > 0,
            "external_errors": s["external_error_rate"] > 0,
            "breaker": s["breaker"],
        })
        values.update({
            "db_scan": s["db_scan_rows"],
            "db_lock": 1 if s["db_lock"] else 0,
            "db_errors": s["db_error_rate"],
            "external_latency": s["external_latency_ms"],
            "external_errors": s["external_error_rate"],
            "breaker": 1 if s["breaker"] else 0,
        })
    for kind, flag in active.items():
        FAULT.labels(kind).set(1 if flag else 0)
        FAULT_VALUE.labels(kind).set(values[kind])
    REGIME.labels("arrival").set(s["arrival_scale"])
    REGIME.labels("batch").set(1 if s["batch"] else 0)


_publish_fault_gauges()

# --------------------------------------------------------------------------- app
app = FastAPI(title="SRE PCA lab demo app")


# --------------------------------------------------------------------------- optional OpenTelemetry
def _setup_otel(application: FastAPI) -> None:
    if not _env_bool("OTEL_ENABLED", True):
        log.info("OpenTelemetry disabled (OTEL_ENABLED=false)")
        return
    try:
        from opentelemetry import metrics, trace
        from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.sdk.metrics import MeterProvider
        from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        resource = Resource.create({"service.name": os.getenv("OTEL_SERVICE_NAME", "demo-app")})
        reader = PeriodicExportingMetricReader(OTLPMetricExporter(), export_interval_millis=10_000)
        metrics.set_meter_provider(MeterProvider(resource=resource, metric_readers=[reader]))
        tp = TracerProvider(resource=resource)
        tp.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
        trace.set_tracer_provider(tp)
        FastAPIInstrumentor.instrument_app(application, excluded_urls="metrics,healthz")
        log.info("OpenTelemetry enabled -> %s", os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "(default)"))
    except Exception as exc:  # never let telemetry break the app
        log.warning("OpenTelemetry setup failed, continuing without it: %s", exc)


_setup_otel(app)


@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    path = request.url.path
    if path in ("/metrics", "/healthz") or path.startswith("/fault"):
        return await call_next(request)
    start = time.perf_counter()
    INFLIGHT.inc()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        INFLIGHT.dec()
        route = request.scope.get("route")
        endpoint = getattr(route, "path", "unmatched")
        LAT.labels(endpoint).observe(time.perf_counter() - start)
        REQS.labels(endpoint, request.method, str(status)).inc()


BASE_ERROR_RATE = float(os.getenv("BASE_ERROR_RATE", "0.002"))  # realistic background noise


def _call_service(url: str, timeout: float) -> tuple[int, float]:
    """Return (status, seconds). Transport failures are reported as 502."""
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            resp.read()
            code = resp.status
    except urllib.error.HTTPError as exc:
        code = exc.code
    except (urllib.error.URLError, TimeoutError, OSError):
        code = 502
    return code, time.perf_counter() - started


def _forward(base: str, path: str, **params: float | str | bool) -> None:
    if not base:
        raise HTTPException(
            status_code=503,
            detail="dependency url is not set; start this stack with up-dependencies",
        )
    query = urllib.parse.urlencode(params)
    url = f"{base}{path}?{query}" if query else f"{base}{path}"
    request = urllib.request.Request(url, data=b"", method="POST")
    try:
        with urllib.request.urlopen(request, timeout=3) as resp:
            resp.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")[:200]
        raise HTTPException(status_code=exc.code, detail=detail or exc.reason) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


# /api/items holds the server threadpool for the whole database wait. Fault calls use this
# pool instead, so a full pool cannot stop the scenario from turning a fault off.
_CONTROL = concurrent.futures.ThreadPoolExecutor(max_workers=4, thread_name_prefix="control")


async def _forward_async(base: str, path: str, **params: float | str | bool) -> None:
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(_CONTROL, functools.partial(_forward, base, path, **params))


def _fault_once(s: dict) -> None:
    if BASE_ERROR_RATE > 0 and random.random() < BASE_ERROR_RATE:
        raise HTTPException(status_code=503, detail="background flake")
    if s["latency_ms"] > 0:
        time.sleep((s["latency_ms"] + random.uniform(-0.2, 0.2) * s["latency_ms"]) / 1000.0)
    if s["downstream_ms"] > 0:
        if s["timeout_ms"] > 0 and s["downstream_ms"] > s["timeout_ms"]:
            time.sleep(s["timeout_ms"] / 1000.0)
            raise HTTPException(status_code=504, detail="downstream timeout")
        time.sleep(s["downstream_ms"] / 1000.0)
    if s["error_rate"] > 0 and random.random() < s["error_rate"]:
        raise HTTPException(status_code=500, detail="injected error")


def _apply_faults() -> None:
    """Apply the current faults. Server retries repeat a failed attempt, so errors cost latency."""
    s = faults.snapshot()
    attempts = 1 + max(0, int(s["retries"]))
    for attempt in range(attempts):
        try:
            _fault_once(s)
            return
        except HTTPException:
            if attempt + 1 == attempts:
                raise
            time.sleep(RETRY_BACKOFF_S)


def _reserve_breaker_probe() -> bool:
    """Let one database trial through every BREAKER_PROBE_S. The chapter clock does not wait on it."""
    global _next_probe_at
    now = time.monotonic()
    with _probe_lock:
        if now < _next_probe_at:
            return False
        _next_probe_at = now + BREAKER_PROBE_S
        return True


def _query_database(breaker: bool, retries: int) -> None:
    """Call the database. An open breaker returns 503 without waiting. Retries jitter; they do not use the fixed backoff."""
    if breaker:
        if not _reserve_breaker_probe():
            raise HTTPException(status_code=503, detail="breaker open")
        if not _BULKHEAD.acquire(blocking=False):
            raise HTTPException(status_code=503, detail="bulkhead full")
        try:
            code, _elapsed = _call_service(f"{DB_URL}/query", timeout=10)
        finally:
            _BULKHEAD.release()
        if code >= 500:
            raise HTTPException(status_code=502, detail="db call failed")
        return
    attempts = 1 + max(0, retries)
    for attempt in range(attempts):
        code, _elapsed = _call_service(f"{DB_URL}/query", timeout=10)
        if code < 500:
            return
        if attempt + 1 == attempts:
            raise HTTPException(status_code=502, detail="db call failed")
        time.sleep(random.uniform(*DB_RETRY_JITTER_S))


# Plain `def` handlers run in FastAPI's threadpool, so time.sleep / CPU work do not block the loop.
@app.get("/api/items")
def list_items():
    _apply_faults()
    if DB_URL:
        state = faults.snapshot()
        _query_database(breaker=bool(state["breaker"]), retries=int(state["retries"]))
    else:
        time.sleep(random.uniform(0.005, 0.02))  # pretend DB call
    return {"items": [{"id": i, "name": f"item-{i}"} for i in range(10)]}


@app.get("/api/work")
def do_work(n: int = 2000):
    _apply_faults()
    if EXTERNAL_URL:
        code, elapsed = _call_service(f"{EXTERNAL_URL}/work", timeout=10)
        EXTERNAL_LAT.observe(elapsed)
        EXTERNAL_REQS.labels(str(code)).inc()
        if code >= 500:
            raise HTTPException(status_code=502, detail="external call failed")
        return {"ok": True}
    QUEUE.inc()
    try:
        h = b"seed"
        for _ in range(max(1, min(n, 50_000))):
            h = hashlib.sha256(h).digest()
        return {"digest": h.hex()[:16]}
    finally:
        QUEUE.dec()


@app.get("/healthz")
async def healthz():
    return {"ok": True}


@app.get("/metrics")
async def prom_metrics():
    _publish_fault_gauges()
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


# --------------------------------------------------------------------------- fault endpoints
# These are async so they stay on the event loop while /api/items fills the threadpool.
@app.get("/fault")
async def get_fault():
    return faults.snapshot()


@app.post("/fault/latency")
async def set_latency(ms: float = 300):
    faults.latency_ms = max(0.0, ms)
    _publish_fault_gauges()
    log.info("fault latency_ms=%s", faults.latency_ms)
    return faults.snapshot()


@app.post("/fault/cpu")
async def set_cpu(on: bool = True):
    faults.set_cpu(on)
    _publish_fault_gauges()
    log.info("fault cpu_on=%s", faults.cpu_on)
    return faults.snapshot()


@app.post("/fault/errors")
async def set_errors(rate: float = 0.2):
    faults.error_rate = min(1.0, max(0.0, rate))
    _publish_fault_gauges()
    log.info("fault error_rate=%s", faults.error_rate)
    return faults.snapshot()


@app.post("/fault/retries")
async def set_retries(count: int = 2):
    faults.retries = max(0, count)
    _publish_fault_gauges()
    log.info("fault retries=%s", faults.retries)
    return faults.snapshot()


@app.post("/fault/client-retries")
async def set_client_retries(count: int = 1):
    faults.client_retries = max(0, count)
    _publish_fault_gauges()
    log.info("fault client_retries=%s", faults.client_retries)
    return faults.snapshot()


@app.post("/fault/downstream")
async def set_downstream(ms: float = 2000):
    faults.downstream_ms = max(0.0, ms)
    _publish_fault_gauges()
    log.info("fault downstream_ms=%s", faults.downstream_ms)
    return faults.snapshot()


@app.post("/fault/timeout")
async def set_timeout(ms: float = 1000):
    faults.timeout_ms = max(0.0, ms)
    _publish_fault_gauges()
    log.info("fault timeout_ms=%s", faults.timeout_ms)
    return faults.snapshot()


@app.post("/fault/leak")
async def set_leak(mb: float | None = None, release: bool = False):
    if release:
        faults.release_leak()
    elif mb is not None:
        faults.set_leak(mb)
    _publish_fault_gauges()
    log.info("fault leak_mb=%s active=%s", faults.snapshot()["leak_mb"], faults.leak_active)
    return faults.snapshot()


@app.post("/fault/db-scan")
async def set_db_scan(rows: float = 100000):
    rows = max(0.0, rows)
    await _forward_async(DB_URL, "/fault/scan", rows=rows)
    faults.db_scan_rows = rows
    _publish_fault_gauges()
    log.info("fault db_scan_rows=%s", faults.db_scan_rows)
    return faults.snapshot()


@app.post("/fault/db-errors")
async def set_db_errors(rate: float = 0.8):
    rate = min(1.0, max(0.0, rate))
    await _forward_async(DB_URL, "/fault/errors", rate=rate)
    faults.db_error_rate = rate
    _publish_fault_gauges()
    log.info("fault db_error_rate=%s", faults.db_error_rate)
    return faults.snapshot()


@app.post("/fault/db-lock")
async def set_db_lock(on: bool = True):
    await _forward_async(DB_URL, "/fault/lock", on=str(on).lower())
    faults.db_lock = on
    _publish_fault_gauges()
    log.info("fault db_lock=%s", faults.db_lock)
    return faults.snapshot()


@app.post("/fault/external-latency")
async def set_external_latency(ms: float = 400):
    ms = max(0.0, ms)
    await _forward_async(EXTERNAL_URL, "/fault/latency", ms=ms)
    faults.external_latency_ms = ms
    _publish_fault_gauges()
    log.info("fault external_latency_ms=%s", faults.external_latency_ms)
    return faults.snapshot()


@app.post("/fault/external-errors")
async def set_external_errors(rate: float = 0.4):
    rate = min(1.0, max(0.0, rate))
    await _forward_async(EXTERNAL_URL, "/fault/errors", rate=rate)
    faults.external_error_rate = rate
    _publish_fault_gauges()
    log.info("fault external_error_rate=%s", faults.external_error_rate)
    return faults.snapshot()


@app.post("/fault/breaker")
async def set_breaker(on: bool = True):
    """Arm fail-fast on /api/items. The bulkhead only limits the occasional trial call."""
    faults.breaker = on
    _publish_fault_gauges()
    log.info("fault breaker=%s", faults.breaker)
    return faults.snapshot()


@app.post("/fault/arrival")
async def set_arrival(scale: float = 1):
    """Set the day-load arrival multiplier. 1 is quiet. This does not publish a fault gauge."""
    faults.set_arrival(scale)
    _publish_fault_gauges()
    log.info("regime arrival_scale=%s", faults.arrival_scale)
    return faults.snapshot()


@app.post("/fault/batch")
async def set_batch(on: bool = True):
    """Start or stop the scheduled-job burn. This does not publish a fault gauge."""
    faults.set_batch(on)
    _publish_fault_gauges()
    log.info("regime batch=%s", faults.batch_on)
    return faults.snapshot()


@app.post("/fault/reset")
async def reset():
    faults.latency_ms = 0
    faults.error_rate = 0
    faults.retries = 0
    faults.client_retries = 0
    faults.downstream_ms = 0.0
    faults.timeout_ms = 0.0
    faults.db_scan_rows = 0
    faults.db_lock = False
    faults.db_error_rate = 0.0
    faults.external_latency_ms = 0
    faults.external_error_rate = 0
    faults.breaker = False
    faults.set_arrival(1)
    faults.set_batch(False)
    faults.set_cpu(False)
    errors: list[str] = []
    for base, path in ((DB_URL, "/fault/reset"), (EXTERNAL_URL, "/fault/reset")):
        if not base:
            continue
        try:
            await _forward_async(base, path)
        except HTTPException as exc:
            errors.append(str(exc.detail))
    _publish_fault_gauges()
    log.info("faults reset")
    if errors:
        raise HTTPException(status_code=502, detail="; ".join(errors))
    return faults.snapshot()
