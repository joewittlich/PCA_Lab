import importlib.util
import random
import sys
import threading
from pathlib import Path

import prometheus_client
import pytest
from fastapi import HTTPException

from sre_pca import entropy
from sre_pca.scenario import morning_error_storm_chapters


@pytest.fixture
def service(monkeypatch):
    def load(name):
        registry = prometheus_client.CollectorRegistry()
        for metric in ("Gauge", "Counter", "Histogram"):
            cls = getattr(prometheus_client, metric)
            monkeypatch.setattr(
                prometheus_client, metric,
                lambda *args, _cls=cls, **kwargs: _cls(*args, registry=registry, **kwargs),
            )
        monkeypatch.setitem(sys.modules, "entropy_draw", entropy)
        monkeypatch.setattr(threading.Thread, "start", lambda self: None)
        path = Path(__file__).resolve().parents[1] / "services" / name / "main.py"
        spec = importlib.util.spec_from_file_location(f"test_service_{name}", path)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"cannot load service: {path}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    return load


@pytest.mark.parametrize("armed", [False, True])
def test_files_explicit_fault_applies_with_entropy(service, armed):
    files = service("files")
    if armed:
        files.set_entropy(seed=1)
    files.set_errors(rate=1)
    with pytest.raises(HTTPException) as exc:
        files.read("hot-1")
    assert exc.value.status_code == 500


@pytest.mark.parametrize("armed", [False, True])
def test_files_storm_can_produce_both_errors_and_throttles(service, monkeypatch, armed):
    files = service("files")
    monkeypatch.setattr(files.random, "random", random.Random(123).random)
    if armed:
        files.set_entropy(seed=1)
    settings = dict(next(c for c in morning_error_storm_chapters() if c.name == "files-storm").faults)
    files.set_errors(rate=float(settings["files_errors"]))
    files.set_throttle(rate=float(settings["files_throttle"]))
    outcomes = set()
    for _ in range(500):
        try:
            files.read("hot-1")
        except HTTPException as exc:
            outcomes.add(exc.status_code)
    assert {500, 429} <= outcomes


@pytest.mark.parametrize("armed", [False, True])
def test_auth_explicit_fault_applies_with_entropy(service, armed):
    auth = service("auth")
    if armed:
        auth.set_entropy(seed=1)
    auth.set_refresh(on=True)
    with pytest.raises(HTTPException) as exc:
        auth.issue()
    assert exc.value.status_code == 401


def test_auth_does_not_accept_unknown_token_while_armed(service):
    auth = service("auth")
    auth.set_entropy(seed=1)
    with pytest.raises(HTTPException) as exc:
        auth.refresh("unknown")
    assert exc.value.status_code == 401


@pytest.mark.parametrize("armed", [False, True])
def test_queue_explicit_fault_applies_with_entropy(service, armed):
    queue = service("queue")
    if armed:
        queue.set_entropy(seed=1)
    queue.set_throttle(rate=1)
    with pytest.raises(HTTPException) as exc:
        queue.publish(queue.PublishBody(id="message"))
    assert exc.value.status_code == 429


@pytest.mark.parametrize("armed", [False, True])
def test_store_explicit_faults_apply_with_entropy(service, monkeypatch, armed):
    store = service("store")
    sleeps = []
    monkeypatch.setattr(store.time, "sleep", sleeps.append)
    if armed:
        store.set_entropy(seed=1)
    store.set_disk(used=0.5)
    store._in_slot(False, "latest")
    assert any(delay >= 0.5 * store.DISK_S_AT_FULL for delay in sleeps)
    store.set_deadlock(rate=1)
    with pytest.raises(HTTPException) as exc:
        store._in_slot(True, "read")
    assert exc.value.status_code == 500


@pytest.mark.parametrize("armed", [False, True])
def test_worker_explicit_faults_apply_with_entropy(service, monkeypatch, armed):
    worker = service("worker")
    if armed:
        worker.set_entropy(seed=1)
    calls = []
    monkeypatch.setattr(worker.time, "sleep", lambda _: None)
    monkeypatch.setattr(worker, "exchange", lambda *args: (200, {"message": {"id": "m"}}))
    monkeypatch.setattr(worker, "_settle", lambda path, ident: calls.append((path, ident)))
    worker.set_ack(on=False)
    worker._once()
    assert calls == []
    worker.set_ack(on=True)
    worker.set_poison(rate=1)
    worker._once()
    assert calls == [("/nack", "m")]
