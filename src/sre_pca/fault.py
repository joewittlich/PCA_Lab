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
  uv run sre-fault batch on        # scheduled-job burn. Not a fault gauge
  uv run sre-fault reset           # clears every fault except held leak memory
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

APP_URL = os.getenv("APP_URL", "http://localhost:8000")


def call(path: str, method: str = "POST", **params) -> dict:
    q = ("?" + urllib.parse.urlencode(params)) if params else ""
    req = urllib.request.Request(f"{APP_URL}{path}{q}", method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace").strip()
        raise SystemExit(f"{method} {APP_URL}{path} failed: HTTP {exc.code} {detail}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SystemExit(f"{method} {APP_URL}{path} failed: {exc}") from exc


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
    raise SystemExit(
        f"unknown fault {kind!r}; use status|reset|latency|cpu|errors|retries|"
        "client_retries|downstream|timeout|leak|leak_release|"
        "db_scan|db_lock|db_errors|external_latency|external_errors|breaker|arrival|batch"
    )


def set_fault(kind: str, value: str | None = None) -> dict:
    method, path, params = describe_fault(kind, value)
    return call(path, method, **params)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] in {"-h", "--help"}:
        print(__doc__)
        return 0
    print(json.dumps(set_fault(argv[0], argv[1] if len(argv) > 1 else None)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
