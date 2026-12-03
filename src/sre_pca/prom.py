"""Pull aligned metric time series from the Prometheus HTTP API into pandas."""

from __future__ import annotations

import os
import re
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import requests

PROM_URL = os.getenv("PROM_URL", "http://localhost:9090")

_RATE = "[1m]"
_APP = 'job="demo-app"'

# One PromQL expression per descriptor. Each must return a single series (aggregate if needed).
DEFAULT_QUERIES: dict[str, str] = {
    "req_rate": f"sum(rate(http_requests_total{{{_APP}}}{_RATE}))",
    "error_ratio": (
        f'sum(rate(http_requests_total{{{_APP},status=~"5.."}}{_RATE}))'
        f" / clamp_min(sum(rate(http_requests_total{{{_APP}}}{_RATE})), 1e-9)"
    ),
    "lat_p50": f"histogram_quantile(0.50, sum by (le) (rate(http_request_duration_seconds_bucket{{{_APP}}}{_RATE})))",
    "lat_p95": f"histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{{{_APP}}}{_RATE})))",
    "lat_mean": (
        f"sum(rate(http_request_duration_seconds_sum{{{_APP}}}{_RATE}))"
        f" / clamp_min(sum(rate(http_request_duration_seconds_count{{{_APP}}}{_RATE})), 1e-9)"
    ),
    "inflight": f"avg_over_time(http_requests_in_flight{{{_APP}}}{_RATE})",
    "app_cpu": f"rate(process_cpu_seconds_total{{{_APP}}}{_RATE})",
    "app_rss_mb": f"process_resident_memory_bytes{{{_APP}}} / 1e6",
    "node_cpu_busy": f'1 - avg(rate(node_cpu_seconds_total{{mode="idle"}}{_RATE}))',
    "node_load1": "max(node_load1)",
    "node_mem_used_frac": "max(1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)",
}

_DB = 'job="db"'
DEPENDENCY_QUERIES: dict[str, str] = {
    "db_query_p95": f"histogram_quantile(0.95, sum by (le) (rate(db_query_duration_seconds_bucket{{{_DB}}}{_RATE})))",
    "db_lock_wait": f"histogram_quantile(0.95, sum by (le) (rate(db_lock_wait_seconds_bucket{{{_DB}}}{_RATE})))",
    "db_pool_used_frac": (
        f"avg_over_time(db_pool_in_use{{{_DB}}}{_RATE})"
        f" / clamp_min(avg_over_time(db_pool_size{{{_DB}}}{_RATE}), 1)"
    ),
    "external_lat_p95": (
        "histogram_quantile(0.95, sum by (le) (rate(demo_external_request_duration_seconds_bucket"
        f"{{{_APP}}}{_RATE})))"
    ),
    "external_error_ratio": (
        f'(sum(rate(demo_external_requests_total{{{_APP},status=~"5.."}}{_RATE})) or vector(0))'
        f" / clamp_min(sum(rate(demo_external_requests_total{{{_APP}}}{_RATE})), 1e-9)"
    ),
}

_USER = 'job=~"catalog|checkout"'
_CATALOG = 'job="catalog"'
_CHECKOUT = 'job="checkout"'

# One series each. User RED is the two morning apps. Hop series are the pipeline.
MORNING_USER_QUERIES: dict[str, str] = {
    "user_req_rate": f"sum(rate(http_requests_total{{{_USER}}}{_RATE}))",
    "user_5xx_ratio": (
        f'(sum(rate(http_requests_total{{{_USER},status=~"5.."}}{_RATE})) or vector(0))'
        f" / clamp_min(sum(rate(http_requests_total{{{_USER}}}{_RATE})), 1e-9)"
    ),
    "user_404_ratio": (
        f'(sum(rate(http_requests_total{{{_USER},status="404"}}{_RATE})) or vector(0))'
        f" / clamp_min(sum(rate(http_requests_total{{{_USER}}}{_RATE})), 1e-9)"
    ),
    "user_429_ratio": (
        f'(sum(rate(http_requests_total{{{_USER},status="429"}}{_RATE})) or vector(0))'
        f" / clamp_min(sum(rate(http_requests_total{{{_USER}}}{_RATE})), 1e-9)"
    ),
    "user_401_ratio": (
        f'(sum(rate(http_requests_total{{{_USER},status="401"}}{_RATE})) or vector(0))'
        f" / clamp_min(sum(rate(http_requests_total{{{_USER}}}{_RATE})), 1e-9)"
    ),
    "user_lat_p95": (
        "histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket"
        f"{{{_USER}}}{_RATE})))"
    ),
    "user_inflight": f"sum(avg_over_time(http_requests_in_flight{{{_USER}}}{_RATE}))",
    "catalog_cpu": f"sum(rate(process_cpu_seconds_total{{{_CATALOG}}}{_RATE}))",
    "checkout_cpu": f"sum(rate(process_cpu_seconds_total{{{_CHECKOUT}}}{_RATE}))",
}

MORNING_HOP_QUERIES: dict[str, str] = {
    "queue_depth": 'max(queue_depth{job="queue"})',
    "dlq_rate": f'(sum(rate(queue_dlq_total{{job="queue"}}{_RATE})) or vector(0))',
    "batch_cpu": f'sum(rate(process_cpu_seconds_total{{job="batch"}}{_RATE}))',
    "store_lock_wait": (
        'histogram_quantile(0.95, sum by (le) (rate(store_lock_wait_seconds_bucket{job="store"}'
        f"{_RATE})))"
    ),
    "store_pool_wait": (
        'histogram_quantile(0.95, sum by (le) (rate(store_pool_wait_seconds_bucket{job="store"}'
        f"{_RATE})))"
    ),
    "store_disk_used_frac": 'max(store_disk_used_frac{job="store"})',
    "sync_error_ratio": (
        '(sum(rate(sync_requests_total{job="sync",op="upsert",status=~"5.."}'
        f"{_RATE})) or vector(0))"
        ' / clamp_min(sum(rate(sync_requests_total{job="sync",op="upsert"}'
        f"{_RATE})), 1e-9)"
    ),
    "sync_lat_p95": (
        "histogram_quantile(0.95, sum by (le) (rate(sync_request_duration_seconds_bucket"
        f'{{job="sync",op="upsert"}}{_RATE})))'
    ),
    "auth_refresh_failures": (
        f'(sum(rate(auth_refresh_total{{job="auth",result="fail"}}{_RATE})) or vector(0))'
    ),
}

FEATURE_SETS: dict[str, dict[str, str]] = {
    "app": DEFAULT_QUERIES,
    "dependencies": {**DEFAULT_QUERIES, **DEPENDENCY_QUERIES},
    "morning-user": MORNING_USER_QUERIES,
    "morning": {**MORNING_USER_QUERIES, **MORNING_HOP_QUERIES},
}


def with_run_label(expr: str, run_id: str | None) -> str:
    """Add a PCA Lab run label to every Prometheus vector selector in an expression."""
    if not run_id:
        return expr
    escaped = re.sub(r"([\"\\\\])", r"\\\1", run_id)
    matcher = f'run_id="{escaped}"'

    def add_braced(match: re.Match[str]) -> str:
        metric, body = match.group(1), match.group(2)
        return f"{metric}{{{matcher},{body}}}" if body.strip() else f"{metric}{{{matcher}}}"

    result = re.sub(r"\b([A-Za-z_:][A-Za-z0-9_:]*)\{([^}]*)\}", add_braced, expr)
    for metric in (
        "node_load1",
        "node_memory_MemAvailable_bytes",
        "node_memory_MemTotal_bytes",
    ):
        result = re.sub(
            rf"\b({metric})\b(?!\s*\{{)",
            rf"\1{{{matcher}}}",
            result,
        )
    return result


def queries_for(features: str, run_id: str | None = None) -> dict[str, str]:
    if features not in FEATURE_SETS:
        raise ValueError(f"unknown feature set {features!r}")
    return {name: with_run_label(expr, run_id) for name, expr in FEATURE_SETS[features].items()}

FAULT_QUERY = f"max by (type) (demo_fault_active{{{_APP}}})"


def is_up(url: str = PROM_URL, timeout: float = 2.0) -> bool:
    try:
        return requests.get(f"{url}/-/ready", timeout=timeout).ok
    except requests.RequestException:
        return False


def query_range(expr: str, start: datetime, end: datetime, step: str = "15s", url: str = PROM_URL) -> list[dict]:
    r = requests.get(
        f"{url}/api/v1/query_range",
        params={"query": expr, "start": start.timestamp(), "end": end.timestamp(), "step": step},
        timeout=30,
    )
    r.raise_for_status()
    body = r.json()
    if body.get("status") != "success":
        raise RuntimeError(f"Prometheus error for {expr!r}: {body}")
    return body["data"]["result"]


def _to_series(result: list[dict], name: str) -> pd.Series:
    if not result:
        # An empty RangeIndex would collapse a later DatetimeIndex join into object timestamps.
        return pd.Series(dtype=float, name=name, index=pd.DatetimeIndex([], tz="UTC"))
    if len(result) > 1:
        raise ValueError(f"query for {name!r} returned {len(result)} series; aggregate it to one")
    vals = np.array(result[0]["values"], dtype=object)
    idx = pd.to_datetime(vals[:, 0].astype(float), unit="s", utc=True)
    data = pd.to_numeric(pd.Series(vals[:, 1]), errors="coerce").replace([np.inf, -np.inf], np.nan).to_numpy()
    return pd.Series(data, index=idx, name=name)


def fetch_metrics(
    minutes: float = 60,
    step: str = "15s",
    end: datetime | None = None,
    queries: dict[str, str] | None = None,
    url: str = PROM_URL,
    start: datetime | None = None,
    run_label: str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (metrics, faults): two DataFrames on the same UTC time index.

    faults has one 0/1 column per injected fault type (fault_latency, fault_cpu, fault_errors).
    With ``start`` omitted, the range is the ``minutes`` before ``end`` (default: now)."""
    queries = queries or DEFAULT_QUERIES
    queries = {name: with_run_label(expr, run_label) for name, expr in queries.items()}
    end = end or datetime.now(timezone.utc)
    if end.tzinfo is None:
        end = end.replace(tzinfo=timezone.utc)
    if start is None:
        start = end - timedelta(minutes=minutes)
    elif start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)
    cols = {name: _to_series(query_range(q, start, end, step, url), name) for name, q in queries.items()}
    df = pd.DataFrame(cols).sort_index()

    fault_cols = {}
    for series in query_range(with_run_label(FAULT_QUERY, run_label), start, end, step, url):
        ftype = series["metric"].get("type", "unknown")
        fault_cols[f"fault_{ftype}"] = _to_series([series], f"fault_{ftype}")
    faults = pd.DataFrame(fault_cols).reindex(df.index).fillna(0).astype(int)
    for c in ("fault_latency", "fault_cpu", "fault_errors"):
        if c not in faults:
            faults[c] = 0
    return df, faults[sorted(faults.columns)]
