"""Text contract for the nine morning services. The host env does not import FastAPI."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVICES = ("auth", "queue", "batch", "store", "worker", "files", "sync", "catalog", "checkout")
METRIC = re.compile(r"(?:Counter|Gauge|Histogram|Summary)\(\s*\"([^\"]+)\"")


def _text(name: str) -> str:
    return (ROOT / "services" / name / "main.py").read_text(encoding="utf-8")


def test_each_service_exposes_entropy_without_a_prometheus_series():
    for name in SERVICES:
        text = _text(name)
        assert '"/fault/entropy"' in text
        assert '"/entropy/bins"' in text
        for metric in METRIC.findall(text):
            assert "entropy" not in metric


def test_disarmed_rates_are_still_in_the_source():
    assert "deadlock_rate" in _text("store")
    assert "random.random()" in _text("store")
    assert "throttle_rate" in _text("queue")
    assert "random.random()" in _text("queue")
    assert "poison_rate" in _text("worker")
    assert "random.random()" in _text("worker")
    assert "refresh_fail" in _text("auth")
    files = _text("files")
    assert "random.random()" in files
    assert "error_rate" in files and "throttle_rate" in files and "missing_rate" in files


def test_catalog_and_checkout_skip_entropy_with_fault():
    for name in ("catalog", "checkout"):
        text = _text(name)
        assert 'path.startswith("/fault")' in text
        assert 'path.startswith("/entropy")' in text
