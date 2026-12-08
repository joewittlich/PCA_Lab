"""`sre-fault` - toggle faults on the demo app (cross-platform alternative to curl).

  uv run sre-fault status
  uv run sre-fault latency 300     # ms added per request (0 = off)
  uv run sre-fault cpu on          # on/off
  uv run sre-fault errors 0.2      # fraction of requests returning 500 (0 = off)
  uv run sre-fault retries 2       # extra server attempts after a failure
  uv run sre-fault client_retries 1
  uv run sre-fault downstream 2000 # ms of downstream delay
  uv run sre-fault timeout 1000    # ms budget; longer downstream becomes HTTP 504
  uv run sre-fault leak 64         # hold 64 MB (0 stops growing, memory stays)
  uv run sre-fault leak_release    # free the held memory
  uv run sre-fault db_scan 100000  # module 2 database full scan (0 = off)
  uv run sre-fault db_lock on
  uv run sre-fault db_errors 0.8   # fraction of database queries that fail (0 = off)
  uv run sre-fault external_latency 400
  uv run sre-fault external_errors 0.4
  uv run sre-fault breaker on      # /api/items fails fast; a bulkhead caps the trial call
  uv run sre-fault arrival 4       # day-load multiplier (1 = quiet). Not a fault gauge
  uv run sre-fault batch on        # scheduled-job burn on the demo app. Not a fault gauge
  uv run sre-fault pipeline on     # module 4 morning batch. Not a fault gauge
  uv run sre-fault worker_ack off  # module 4 worker stops pulling
  uv run sre-fault poison 0.02
  uv run sre-fault queue_throttle 0.08
  uv run sre-fault deadlock 0.25
  uv run sre-fault disk 0.25       # simulated store disk fill, 0 to 1
  uv run sre-fault files_errors 1
  uv run sre-fault files_throttle 0.2
  uv run sre-fault auth_refresh on
  uv run sre-fault reset           # clears every fault except held leak memory
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

APP_URL = os.getenv("APP_URL", "http://localhost:8000")

# Module 4 kinds. `batch` stays the demo-app burn. `pipeline` is the morning producer.
_MORNING: dict[str, tuple[str, str]] = {
    "pipeline": ("BATCH_URL", "http://localhost:8022"),
    "worker_ack": ("WORKER_URL", "http://localhost:8024"),
    "poison": ("WORKER_URL", "http://localhost:8024"),
    "queue_throttle": ("QUEUE_URL", "http://localhost:8021"),
    "deadlock": ("STORE_URL", "http://localhost:8023"),
    "disk": ("STORE_URL", "http://localhost:8023"),
    "files_errors": ("FILES_URL", "http://localhost:8025"),
    "files_throttle": ("FILES_URL", "http://localhost:8025"),
    "auth_refresh": ("AUTH_URL", "http://localhost:8020"),
}


def target_for(kind: str) -> str | None:
    """Base URL for a morning kind, or None when the kind belongs to the demo app."""
    spec = _MORNING.get(kind)
    if spec is None:
        return None
    env_name, default = spec
    return os.getenv(env_name, default)


# Catalog, checkout, and sync take the entropy arm and reset. They are not fault kinds.
_ENTROPY_EXTRA: tuple[tuple[str, str], ...] = (
    ("CATALOG_URL", "http://localhost:8027"),
    ("CHECKOUT_URL", "http://localhost:8028"),
    ("SYNC_URL", "http://localhost:8026"),
)


def morning_bases() -> list[str]:
    """One URL per morning fault target, in a stable order."""
    seen: list[str] = []
    for env_name, default in _MORNING.values():
        base = os.getenv(env_name, default)
        if base not in seen:
            seen.append(base)
    return seen


def entropy_bases() -> list[str]:
    """Nine morning bases. The extra three are not ``describe_fault`` kinds."""
    seen = morning_bases()
    for env_name, default in _ENTROPY_EXTRA:
        base = os.getenv(env_name, default)
        if base not in seen:
            seen.append(base)
    return seen


def call_at(base: str, path: str, method: str = "POST", timeout: float = 5, **params) -> dict:
    q = ("?" + urllib.parse.urlencode(params)) if params else ""
    req = urllib.request.Request(f"{base}{path}{q}", method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace").strip()
        raise SystemExit(f"{method} {base}{path} failed: HTTP {exc.code} {detail}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SystemExit(f"{method} {base}{path} failed: {exc}") from exc


def call(path: str, method: str = "POST", **params) -> dict:
    return call_at(APP_URL, path, method, **params)


def _on(value: str | None) -> str:
    return str((value or "on").lower() in {"on", "1", "true", "yes"}).lower()


def describe_fault(kind: str, value: str | None = None) -> tuple[str, str, dict]:
    """Return (method, path, params) for one fault kind. Unknown kinds raise SystemExit."""
    if kind == "status":
        return "GET", "/fault", {}
    if kind == "reset":
        return "POST", "/fault/reset", {}
    if kind == "latency":
        return "POST", "/fault/latency", {"ms": float(value if value is not None else 300)}
    if kind == "cpu":
        return "POST", "/fault/cpu", {"on": _on(value)}
    if kind == "errors":
        return "POST", "/fault/errors", {"rate": float(value if value is not None else 0.2)}
    if kind == "retries":
        return "POST", "/fault/retries", {"count": int(float(value if value is not None else 2))}
    if kind == "client_retries":
        return "POST", "/fault/client-retries", {"count": int(float(value if value is not None else 1))}
    if kind == "downstream":
        return "POST", "/fault/downstream", {"ms": float(value if value is not None else 2000)}
    if kind == "timeout":
        return "POST", "/fault/timeout", {"ms": float(value if value is not None else 1000)}
    if kind == "leak":
        return "POST", "/fault/leak", {"mb": float(value if value is not None else 64)}
    if kind == "leak_release":
        return "POST", "/fault/leak", {"release": "true"}
    if kind == "db_scan":
        return "POST", "/fault/db-scan", {"rows": float(value if value is not None else 100000)}
    if kind == "db_lock":
        return "POST", "/fault/db-lock", {"on": _on(value)}
    if kind == "db_errors":
        return "POST", "/fault/db-errors", {"rate": float(value if value is not None else 0.8)}
    if kind == "external_latency":
        return "POST", "/fault/external-latency", {"ms": float(value if value is not None else 400)}
    if kind == "external_errors":
        return "POST", "/fault/external-errors", {"rate": float(value if value is not None else 0.4)}
    if kind == "breaker":
        return "POST", "/fault/breaker", {"on": _on(value)}
    if kind == "arrival":
        return "POST", "/fault/arrival", {"scale": float(value if value is not None else 1)}
    if kind == "batch":
        return "POST", "/fault/batch", {"on": _on(value)}
    if kind == "pipeline":
        return "POST", "/fault/run", {"on": _on(value)}
    if kind == "worker_ack":
        return "POST", "/fault/ack", {"on": _on(value)}
    if kind == "poison":
        return "POST", "/fault/poison", {"rate": float(value if value is not None else 0.02)}
    if kind == "queue_throttle":
        return "POST", "/fault/throttle", {"rate": float(value if value is not None else 0.08)}
    if kind == "deadlock":
        return "POST", "/fault/deadlock", {"rate": float(value if value is not None else 0.25)}
    if kind == "disk":
        return "POST", "/fault/disk", {"used": float(value if value is not None else 0.25)}
    if kind == "files_errors":
        return "POST", "/fault/errors", {"rate": float(value if value is not None else 1)}
    if kind == "files_throttle":
        return "POST", "/fault/throttle", {"rate": float(value if value is not None else 0.2)}
    if kind == "auth_refresh":
        return "POST", "/fault/refresh", {"on": _on(value)}
    raise SystemExit(
        f"unknown fault {kind!r}; use status|reset|latency|cpu|errors|retries|"
        "client_retries|downstream|timeout|leak|leak_release|"
        "db_scan|db_lock|db_errors|external_latency|external_errors|breaker|arrival|batch|"
        "pipeline|worker_ack|poison|queue_throttle|deadlock|disk|files_errors|files_throttle|auth_refresh"
    )


def _reset_morning() -> None:
    """Clear available morning services without serially waiting for absent ones."""
    def reset(base: str) -> None:
        try:
            call_at(base, "/fault/reset", timeout=1.0)
        except SystemExit as exc:
            if isinstance(exc.__cause__, urllib.error.HTTPError) or not isinstance(
                exc.__cause__, (urllib.error.URLError, TimeoutError, OSError)
            ):
                raise

    bases = entropy_bases()
    if bases:
        with ThreadPoolExecutor(max_workers=len(bases)) as pool:
            list(pool.map(reset, bases))


def arm_entropy(seed: int) -> None:
    """Arm all nine bases. On failure, disarm every base, then raise ``RuntimeError``.

    ``call_at`` raises ``SystemExit``. That must not leave a half-armed run, and it must
    not be the exception that leaves this function.
    """
    bases = entropy_bases()
    try:
        for base in bases:
            call_at(base, "/fault/entropy", timeout=5, seed=int(seed), on="true")
    except SystemExit as exc:
        for base in bases:
            try:
                call_at(base, "/fault/entropy", timeout=1.0, on="false")
            except SystemExit:
                pass
        raise RuntimeError("entropy arm failed") from exc


def disarm_entropy() -> None:
    """Disarm entropy draws on every morning sidecar without changing ordinary fault fields."""
    for base in entropy_bases():
        try:
            call_at(base, "/fault/entropy", timeout=1.0, on="false")
        except SystemExit:
            pass


def set_fault(kind: str, value: str | None = None) -> dict:
    method, path, params = describe_fault(kind, value)
    if kind == "reset":
        result = call_at(APP_URL, path, method, **params)
        _reset_morning()
        return result
    base = target_for(kind) or APP_URL
    return call_at(base, path, method, **params)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] in {"-h", "--help"}:
        print(__doc__)
        return 0
    print(json.dumps(set_fault(argv[0], argv[1] if len(argv) > 1 else None)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
