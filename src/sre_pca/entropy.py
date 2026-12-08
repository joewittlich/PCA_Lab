"""Per-attempt draws for the morning chaos lesson.

SplitMix64 only. No numpy Generator and no ``random.Random``. Morning images copy this
file to ``/srv/entropy_draw.py`` and import it when entropy is armed.
"""

from __future__ import annotations

import os
import threading
import time

MASK64 = (1 << 64) - 1
HIST_EDGES = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0)

STREAMS: dict[str, int] = {
    "publish_throttle": 1,
    "pull_skip": 2,
    "poison": 3,
    "deadlock_read": 4,
    "deadlock_write": 5,
    "disk_read": 6,
    "disk_write": 7,
    "disk_changes": 8,
    "disk_latest": 9,
    "files_read_500": 10,
    "files_read_429": 11,
    "files_read_404": 12,
    "files_upsert_500": 13,
    "files_upsert_429": 14,
    "files_upsert_404": 15,
    "auth_issue": 16,
    "auth_refresh": 17,
}

OWNERS: dict[str, tuple[str, ...]] = {
    "catalog": ("user_n", "user_status", "user_hist", "latest_404"),
    "checkout": ("user_n", "user_status", "user_hist", "checkout_files_final"),
    "store": ("store_read_status", "disk_read_s_max", "pool_wait_s_max"),
    "batch": ("publish",),
    "worker": ("worker",),
    "queue": ("dlq", "queue_depth_end"),
    "sync": ("files_upsert",),
    "auth": ("auth",),
}


def splitmix64(x: int) -> int:
    z = (x + 0x9E3779B97F4A7C15) & MASK64
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
    return (z ^ (z >> 31)) & MASK64


def mix(seed: int, stream: int, n: int) -> int:
    """Uniform 64-bit word. ``n=0`` is reserved for the stream's width."""
    x = seed + (0xD1B54A32D192ED03 * stream) + (0x9E3779B97F4A7C15 * n)
    return splitmix64(x & MASK64)


def width(seed: int, stream: str) -> int:
    """Sparsity exponent, 4..12 inclusive. A function of the seed, not a lesson rate."""
    return 4 + (mix(seed, STREAMS[stream], 0) % 9)


def fires(seed: int, stream: str, n: int) -> bool:
    if n < 1:
        raise ValueError("n starts at 1; n=0 selects the width")
    word = mix(seed, STREAMS[stream], n)
    return (word & ((1 << width(seed, stream)) - 1)) == 0


def disk_fraction(seed: int, stream: str, n: int) -> float:
    """0 when the draw does not fire, else ``(byte + 1) / 256`` in (0, 1]."""
    if not fires(seed, stream, n):
        return 0.0
    word = mix(seed, STREAMS[stream], n)
    byte = (word >> width(seed, stream)) & 0xFF
    return (byte + 1) / 256


def decide_files(fired_500: bool, fired_429: bool, fired_404: bool) -> int | None:
    """500, then 429, then 404, matching ``files._maybe_fail``."""
    if fired_500:
        return 500
    if fired_429:
        return 429
    if fired_404:
        return 404
    return None


def new_seed() -> int:
    return int.from_bytes(os.urandom(8), "big")


def hist_bin(seconds: float) -> int:
    """Raw histogram cell. Upper edge 0.25 is cell 5 and is not the slow tail."""
    for index, edge in enumerate(HIST_EDGES):
        if seconds <= edge:
            return index
    return len(HIST_EDGES)


def bucket_floor(now: float | None = None) -> int:
    stamp = time.time() if now is None else now
    return int(stamp) // 15 * 15


class Session:
    """One armed process: per-stream counters and the open 15-second bin."""

    def __init__(self, seed: int, template):
        self.seed = int(seed)
        self._template = template
        self._counters: dict[str, int] = {}
        self._lock = threading.Lock()
        self._bins = _BinStore(template)

    def take(self, stream: str) -> int:
        """Next n for this stream. Starts at 1. The lock is not held across sleep."""
        with self._lock:
            n = self._counters.get(stream, 0) + 1
            self._counters[stream] = n
            return n

    def fires(self, stream: str, n: int) -> bool:
        return fires(self.seed, stream, n)

    def explicit_draw(self, stream: str, n: int) -> float:
        """Independent deterministic draw for an explicitly configured fault."""
        return (mix(self.seed, STREAMS[stream] + 1000, n) >> 11) / (1 << 53)

    def disk_fraction(self, stream: str, n: int) -> float:
        return disk_fraction(self.seed, stream, n)

    def update(self, mutator) -> None:
        self._bins.update(mutator)

    def bins(self, since: float, close: bool, now: float | None = None) -> list[dict]:
        return self._bins.list_bins(since, close, now)


class _BinStore:
    def __init__(self, template):
        self._template = template
        self._lock = threading.Lock()
        self._open_t: int | None = None
        self._open: dict | None = None
        self._closed: list[dict] = []

    def update(self, mutator) -> None:
        with self._lock:
            self._roll(time.time())
            if self._open is not None:
                mutator(self._open)

    def list_bins(self, since: float, close: bool, now: float | None) -> list[dict]:
        with self._lock:
            stamp = time.time() if now is None else now
            self._roll(stamp)
            if close and self._open_t is not None and not self._already(self._open_t):
                self._closed.append(self._seal())
                self._open_t += 15
                self._open = self._template()
            return [dict(row) for row in self._closed if row["t"] >= since]

    def _already(self, t: int) -> bool:
        return any(row["t"] == t for row in self._closed)

    def _seal(self) -> dict:
        body = {"t": self._open_t}
        body.update(self._open or {})
        return body

    def _roll(self, now: float) -> None:
        now_t = bucket_floor(now)
        if self._open_t is None:
            self._open_t = now_t
            self._open = self._template()
            return
        while self._open_t < now_t:
            if not self._already(self._open_t):
                self._closed.append(self._seal())
            self._open_t += 15
            self._open = self._template()
