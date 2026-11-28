"""Live wiring check for the module 2 stack.

Confirms fault forwarding, a slow scan, a lock hold, the external client path, and that Prometheus
is scraping the new series. It injects faults and does not start k6. Everyday ``pytest`` skips it.
Run it with the dependency stack already up, and only when a lesson is not in progress:

    uv run pytest -q -m dependencies_smoke
    ./scripts/lab.sh test-dependencies
"""

from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

import pytest

from sre_pca.fault import set_fault

pytestmark = pytest.mark.dependencies_smoke

APP = os.getenv("APP_URL", "http://localhost:8000")
PROM = os.getenv("PROM_URL", "http://localhost:9090")

DB_COUNT = 'sum(db_query_duration_seconds_count{job="db"})'
EXT_COUNT = 'sum(demo_external_requests_total{job="demo-app"})'
FAULT_SCAN = 'demo_fault_active{job="demo-app",type="db_scan"}'
SCRAPE_WAIT_S = 20


def _get_json(url: str, params: dict | None = None) -> dict:
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(url, timeout=5) as response:
        return json.loads(response.read().decode())


def _fault(kind: str, value: str | None = None) -> dict:
    try:
        return set_fault(kind, value)
    except SystemExit as exc:
        pytest.fail(str(exc))


def _get(path: str, timeout: float) -> tuple[int, float]:
    started = time.perf_counter()
    request = urllib.request.Request(f"{APP}{path}")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            response.read()
            return response.status, time.perf_counter() - started
    except urllib.error.HTTPError as exc:
        exc.read()
        return exc.code, time.perf_counter() - started


def _container_running(name: str) -> bool:
    result = subprocess.run(
        ["docker", "inspect", "-f", "{{.State.Running}}", name],
        capture_output=True, text=True, check=False,
    )
    return result.returncode == 0 and result.stdout.strip() == "true"


def _scenario_running() -> bool:
    # Build the names in the probe so the probe's own command line does not match them.
    if os.name == "nt":
        script = (
            "$name = 'sre-' + 'scenario'; $mod = 'sre_pca' + '.scenario'; "
            "Get-CimInstance Win32_Process | "
            "Where-Object { $_.CommandLine -match [regex]::Escape($name) -or $_.CommandLine -match [regex]::Escape($mod) } | "
            "Select-Object -ExpandProperty ProcessId"
        )
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            capture_output=True, text=True, check=False,
        )
        return bool(result.stdout.strip())
    result = subprocess.run(["ps", "-eo", "args"], capture_output=True, text=True, check=False)
    needle_cmd = "sre-" + "scenario"
    needle_mod = "sre_pca" + ".scenario"
    return any(
        needle_cmd in line or needle_mod in line
        for line in result.stdout.splitlines()
        if "ps -eo args" not in line
    )


def _require_dependency_stack() -> None:
    try:
        health = _get_json(f"{APP}/healthz")
        ready = urllib.request.urlopen(f"{PROM}/-/ready", timeout=5)
        ready_status = ready.status
        ready.close()
    except OSError as exc:
        pytest.fail(
            f"Lab stack is not reachable ({exc}). "
            "Start the module 2 stack with scripts/lab.ps1 up-dependencies or scripts/lab.sh up-dependencies"
        )
    assert health.get("ok") is True
    assert ready_status == 200
    payload = _get_json(f"{PROM}/api/v1/targets")
    health_by_job = {
        row["labels"].get("job"): row["health"]
        for row in payload["data"]["activeTargets"]
        if row["labels"].get("job") in {"demo-app", "db", "external"}
    }
    missing = [job for job in ("demo-app", "db", "external") if health_by_job.get(job) != "up"]
    if missing:
        pytest.fail(
            "Prometheus targets not up: " + ", ".join(missing) + ". "
            "Start this stack with scripts/lab.ps1 up-dependencies or scripts/lab.sh up-dependencies"
        )


def _refuse_if_lesson_running() -> None:
    if _container_running("k6") or _scenario_running():
        pytest.fail(
            "A load or scenario is running. This check injects faults. Wait until it finishes, then run test-dependencies."
        )


def _prom_sum(query: str) -> float:
    payload = _get_json(f"{PROM}/api/v1/query", {"query": query})
    result = payload["data"]["result"]
    if not result:
        return 0.0
    return sum(float(row["value"][1]) for row in result)


def _wait_for_increase(query: str, before: float, minimum: float) -> float:
    deadline = time.time() + SCRAPE_WAIT_S
    latest = before
    while time.time() < deadline:
        latest = _prom_sum(query)
        if latest >= before + minimum:
            return latest
        time.sleep(1)
    pytest.fail(f"{query} did not rise by {minimum:g} within {SCRAPE_WAIT_S}s (before {before:g}, latest {latest:g})")


def test_dependency_wiring() -> None:
    _require_dependency_stack()
    _refuse_if_lesson_running()
    db_before = _prom_sum(DB_COUNT)
    external_before = _prom_sum(EXT_COUNT)
    try:
        _fault("reset")

        state = _fault("db_scan", "100000")
        assert state["db_scan_rows"] == 100000
        code, elapsed = _get("/api/items", timeout=10)
        assert code == 200, f"/api/items returned {code} during db_scan"
        assert elapsed >= 0.15, f"db_scan 100000 did not slow /api/items ({elapsed:.3f}s)"

        _fault("db_scan", "0")
        state = _fault("db_lock", "on")
        assert state["db_lock"] is True
        code, elapsed = _get("/api/items", timeout=12)
        assert code == 200, f"/api/items returned {code} during db_lock"
        assert elapsed >= 1.0, f"db_lock did not hold /api/items ({elapsed:.3f}s)"

        _fault("db_lock", "off")
        state = _fault("external_errors", "1")
        assert state["external_error_rate"] == 1
        code, _elapsed = _get("/api/work", timeout=10)
        assert code == 502, f"external errors did not surface as HTTP 502 (got {code})"

        _fault("external_errors", "0")
        state = _fault("external_latency", "300")
        assert state["external_latency_ms"] == 300
        code, elapsed = _get("/api/work", timeout=10)
        assert code == 200, f"/api/work returned {code} with external latency"
        assert elapsed >= 0.2, f"external latency did not slow /api/work ({elapsed:.3f}s)"

        state = _fault("reset")
        assert state["db_scan_rows"] == 0
        assert state["db_lock"] is False
        assert state["external_latency_ms"] == 0
        assert state["external_error_rate"] == 0
        assert state["breaker"] is False

        _wait_for_increase(DB_COUNT, db_before, 2)
        _wait_for_increase(EXT_COUNT, external_before, 2)
        payload = _get_json(f"{PROM}/api/v1/query", {"query": FAULT_SCAN})
        samples = payload["data"]["result"]
        assert samples, "Prometheus has no demo_fault_active series for db_scan"
        assert float(samples[0]["value"][1]) == 0.0
    finally:
        try:
            set_fault("reset")
        except SystemExit:
            pass
