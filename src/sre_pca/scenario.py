"""`sre-scenario` - a scripted experiment: baseline, then each fault in turn, with recovery gaps.

Run load at the same time (separate terminal):   docker compose --profile load run --rm k6
Default timeline (~28 min):  10 min baseline | latency 3 | gap 3 | cpu 3 | gap 3 | errors 3 | gap 3

The scenario writes reports/runs/<run_id>.json. Analyze that window later with:
  uv run sre-pca --run <run_id>

  uv run sre-scenario
  uv run sre-scenario --baseline-min 5 --fault-min 2 --gap-min 2   # quicker (~17 min)
  uv run sre-scenario --profile long                               # module 1 lesson 2, 3 hours
  uv run sre-scenario --profile dependencies                       # module 2 lesson 1, 36 minutes
  uv run sre-scenario --profile dependencies-long                  # module 2 lesson 2, 95 minutes
  uv run sre-scenario --profile day                                # module 3 lesson 1, 70 minutes
  uv run sre-scenario --profile day-batch                          # module 3 lesson 2, 100 minutes
  uv run sre-scenario --profile morning                            # module 4 lesson 1, 45 minutes
  uv run sre-scenario --profile morning-hops                       # module 4 lesson 2, 55 minutes
  uv run sre-scenario --profile morning-open                       # module 4 lesson 3, 70 minutes
  uv run sre-scenario --profile morning-chaos                      # module 4 bonus, 60 minutes
  uv run sre-scenario --profile morning-tide                       # module 5 tide, 60 minutes
  uv run sre-scenario --profile morning-spike                      # module 5 spike, 60 minutes
  uv run sre-scenario --profile morning-mix-shift                 # module 5 routing mix, 60 minutes
  uv run sre-scenario --profile morning-saturation                # module 5 capacity ramp, 60 minutes
  uv run sre-scenario --profile morning-error-storm               # module 5 clustered errors, 60 minutes

The long profile repeats the three single faults, then adds retries, a downstream timeout,
and a memory leak that stays after the allocator stops. See docs/modules/01-one-service/lesson-2-combined.md.
The dependencies profile is module 2 lesson 1. See docs/modules/02-dependencies/lesson-1-where-it-sits.md.
The dependencies-long profile is module 2 lesson 2. See docs/modules/02-dependencies/lesson-2-wave-and-breaker.md.
The day profile is module 3 lesson 1. See docs/modules/03-regimes/lesson-1-busy-day.md.
The day-batch profile is module 3 lesson 2. See docs/modules/03-regimes/lesson-2-the-job.md.
The morning profiles are module 4. See docs/modules/04-morning/. The morning batch is the
``pipeline`` regime. Chapter ``batch`` is that healthy job. The demo-app ``batch`` kind is unchanged.
"""

from __future__ import annotations

import argparse
import json
import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path

from . import fault, runs
from .chaos_judge import merge_owner_payloads
from .entropy import new_seed
from .fault import set_fault

STEPS = [("latency", "300"), ("cpu", "on"), ("errors", "0.2")]
RAMP_STEP_S = 30.0
LONG_LOAD = "3h30m"
DEPENDENCY_LOAD = "50m"
DEPENDENCY_LONG_LOAD = "2h30m"
DAY_LOAD = "1h40m"
DAY_BATCH_LOAD = "2h30m"
MORNING_LOAD = "70m"
MORNING_HOPS_LOAD = "80m"
MORNING_OPEN_LOAD = "100m"
MORNING_CHAOS_LOAD = "90m"
MORNING_VARIANT_LOAD = "90m"
CHAOS_OWNERS: tuple[tuple[str, str, str], ...] = (
    ("batch", "BATCH_URL", "http://localhost:8022"),
    ("worker", "WORKER_URL", "http://localhost:8024"),
    ("queue", "QUEUE_URL", "http://localhost:8021"),
    ("store", "STORE_URL", "http://localhost:8023"),
    ("sync", "SYNC_URL", "http://localhost:8026"),
    ("auth", "AUTH_URL", "http://localhost:8020"),
    ("catalog", "CATALOG_URL", "http://localhost:8027"),
    ("checkout", "CHECKOUT_URL", "http://localhost:8028"),
)
ARRIVAL_BUSY = "4"
PIPELINE = (("pipeline", "on"),)
# Database error probability for lesson 2. The wave rises from the start to the peak, then returns.
DB_WAVE_START = "0.05"
DB_WAVE_PEAK = "0.80"


@dataclass(frozen=True)
class Chapter:
    """One named stretch of the long session.

    ``faults`` are applied together at the start. ``regimes`` are applied the same way and logged
    as regime events, not faults. ``regime_hold`` applies those regimes and logs them as
    ``hold`` instead of ``ON``, so a job that is already the baseline does not end it.
    ``ramp`` moves one fault from its first value to its last across the chapter. ``wave`` rises
    from its first value to its peak at the midpoint, then returns to the first value.
    ``pulses`` turn one fault on and off inside the chapter, in minutes from the chapter start.
    ``stop_leak`` ends allocation and leaves the memory held.
    """

    name: str
    minutes: float
    role: str
    faults: tuple[tuple[str, str], ...] = ()
    regimes: tuple[tuple[str, str], ...] = ()
    ramp: tuple[str, str, str] | None = None
    wave: tuple[str, str, str] | None = None
    stop_leak: bool = False
    regime_hold: bool = False
    pulses: tuple[tuple[str, str, float, float], ...] = ()


def _scaled_chapters(chapters: list[Chapter], scale: float) -> list[Chapter]:
    """Scale named scenario chapter durations without changing chapter names or operations."""
    if scale <= 0:
        raise ValueError("duration_scale must be greater than 0")
    if scale == 1:
        return chapters
    return [
        replace(
            chapter,
            minutes=chapter.minutes * scale,
            pulses=tuple((kind, value, start * scale, end * scale) for kind, value, start, end in chapter.pulses),
        )
        for chapter in chapters
    ]


def long_chapters() -> list[Chapter]:
    """Three hours: the usual three faults, then retries, a timeout, and a leak that stays."""
    return [
        Chapter("baseline", 30, "baseline"),
        Chapter("latency", 5, "fault", faults=(("latency", "300"),)),
        Chapter("recovery-latency", 10, "recovery"),
        Chapter("cpu", 5, "fault", faults=(("cpu", "on"),)),
        Chapter("recovery-cpu", 10, "recovery"),
        Chapter("errors", 5, "fault", faults=(("errors", "0.2"),)),
        Chapter("recovery-errors", 10, "recovery"),
        Chapter(
            "retry-ramp",
            30,
            "fault",
            faults=(("retries", "2"), ("client_retries", "1")),
            ramp=("errors", "0.05", "0.85"),
        ),
        Chapter(
            "downstream-timeout",
            30,
            "fault",
            faults=(("downstream", "2000"), ("timeout", "1000")),
        ),
        Chapter("leak", 15, "fault", faults=(("leak", "64"),), stop_leak=True),
        Chapter("leak-held", 10, "level_shift"),
        Chapter("healthy-after-leak", 20, "level_shift"),
    ]


def dependency_chapters() -> list[Chapter]:
    """36 minutes: a database scan, a database lock, and a black-box external fault."""
    return [
        Chapter("baseline", 10, "baseline"),
        Chapter("db-scan", 5, "fault", faults=(("db_scan", "100000"),)),
        Chapter("recovery-scan", 3, "recovery"),
        Chapter("db-lock", 5, "fault", faults=(("db_lock", "on"),)),
        Chapter("recovery-lock", 3, "recovery"),
        Chapter("external", 5, "fault", faults=(("external_latency", "400"), ("external_errors", "0.4"))),
        Chapter("recovery-external", 5, "recovery"),
    ]


def dependency_long_chapters() -> list[Chapter]:
    """95 minutes: a database error wave with retries, then the same fault behind a breaker."""
    return [
        Chapter("baseline", 20, "baseline"),
        Chapter(
            "retry-wave",
            30,
            "fault",
            faults=(("retries", "2"), ("client_retries", "1")),
            wave=("db_errors", DB_WAVE_START, DB_WAVE_PEAK),
        ),
        Chapter("recovery-wave", 10, "recovery"),
        Chapter(
            "breaker",
            20,
            "fault",
            faults=(("breaker", "on"), ("db_errors", DB_WAVE_PEAK)),
        ),
        Chapter("tail", 15, "unlabeled"),
    ]


def day_chapters() -> list[Chapter]:
    """70 minutes: quiet, then four times the arrivals, twice, with no injected fault."""
    busy = (("arrival", ARRIVAL_BUSY),)
    return [
        Chapter("quiet", 15, "baseline"),
        Chapter("busy", 15, "regime", regimes=busy),
        Chapter("quiet-2", 15, "recovery"),
        Chapter("busy-2", 15, "regime", regimes=busy),
        Chapter("close", 10, "unlabeled"),
    ]


def day_batch_chapters() -> list[Chapter]:
    """100 minutes: one busy stretch, two healthy jobs, then the same job with errors."""
    job = (("batch", "on"),)
    return [
        Chapter("quiet", 15, "baseline"),
        Chapter("busy", 15, "regime", regimes=(("arrival", ARRIVAL_BUSY),)),
        Chapter("after-busy", 10, "recovery"),
        Chapter("batch-1", 10, "regime", regimes=job),
        Chapter("between-1", 10, "recovery"),
        Chapter("batch-2", 10, "regime", regimes=job),
        Chapter("between-2", 10, "recovery"),
        Chapter("batch-bad", 10, "fault", regimes=job, faults=(("errors", "0.2"),)),
        Chapter("tail", 10, "unlabeled"),
    ]


def morning_chapters() -> list[Chapter]:
    """45 minutes: quiet, the healthy morning job, then a consumer that stops acking."""
    return [
        Chapter("quiet", 15, "baseline"),
        Chapter("batch", 15, "regime", regimes=PIPELINE),
        Chapter("stuck", 10, "fault", regimes=PIPELINE, faults=(("worker_ack", "off"),)),
        Chapter("tail", 5, "unlabeled"),
    ]


def morning_hops_chapters() -> list[Chapter]:
    """55 minutes: the job is already on, then the store, the black box, and the token."""
    return [
        Chapter("morning", 15, "baseline", regimes=PIPELINE, regime_hold=True),
        Chapter("deadlock", 8, "fault", regimes=PIPELINE, faults=(("deadlock", "0.25"),)),
        Chapter("after-deadlock", 5, "recovery", regimes=PIPELINE),
        Chapter("files", 8, "fault", regimes=PIPELINE, faults=(("files_errors", "1"),)),
        Chapter("after-files", 5, "recovery", regimes=PIPELINE),
        Chapter("auth", 8, "fault", regimes=PIPELINE, faults=(("auth_refresh", "on"),)),
        Chapter("tail", 6, "unlabeled", regimes=PIPELINE),
    ]


def morning_chaos_chapters() -> list[Chapter]:
    """60 minutes: the pipeline is held. Armed attempts draw. No fault rectangle."""
    return [
        Chapter("chaos", 60, "unlabeled", regimes=PIPELINE, regime_hold=True),
    ]


def morning_tide_chapters() -> list[Chapter]:
    """60 minutes: quiet morning tide, rising peak, falling peak, and recovery."""
    return [
        Chapter("baseline", 10, "baseline", regimes=PIPELINE, regime_hold=True),
        Chapter("tide-rise", 12, "regime", regimes=PIPELINE, regime_hold=True),
        Chapter("tide-peak", 14, "regime", regimes=PIPELINE, regime_hold=True),
        Chapter("tide-fall", 12, "regime", regimes=PIPELINE, regime_hold=True),
        Chapter("tide-recovery", 12, "recovery", regimes=PIPELINE, regime_hold=True),
    ]


def morning_spike_chapters() -> list[Chapter]:
    """60 minutes: warmup, launch spike, herd decay, and retries."""
    return [
        Chapter("baseline", 10, "baseline", regimes=PIPELINE, regime_hold=True),
        Chapter("warmup", 10, "regime", regimes=PIPELINE, regime_hold=True),
        Chapter(
            "launch-spike",
            10,
            "fault",
            regimes=PIPELINE,
            regime_hold=True,
            faults=(("client_retries", "2"), ("queue_throttle", "0.12")),
            pulses=(("poison", "0.03", 2.0, 8.0),),
        ),
        Chapter(
            "herd",
            10,
            "fault",
            regimes=PIPELINE,
            regime_hold=True,
            faults=(("deadlock", "0.12"), ("queue_throttle", "0.08")),
        ),
        Chapter("decay", 10, "recovery", regimes=PIPELINE, regime_hold=True),
        Chapter("recovery", 10, "recovery", regimes=PIPELINE, regime_hold=True),
    ]


def morning_mix_shift_chapters() -> list[Chapter]:
    """60 minutes: three routing/request-mix stages with a constant arrival level."""
    return [
        Chapter("baseline", 10, "baseline", regimes=PIPELINE, regime_hold=True),
        Chapter("route-catalog", 12, "regime", regimes=PIPELINE, regime_hold=True),
        Chapter("route-latest", 12, "regime", regimes=PIPELINE, regime_hold=True),
        Chapter("route-checkout", 12, "regime", regimes=PIPELINE, regime_hold=True),
        Chapter("mix-recovery", 14, "recovery", regimes=PIPELINE, regime_hold=True),
    ]


def morning_saturation_chapters() -> list[Chapter]:
    """60 minutes: slow growth, saturation, partial recovery, and tail drainage."""
    return [
        Chapter("baseline", 10, "baseline", regimes=PIPELINE, regime_hold=True),
        Chapter(
            "capacity-growth",
            12,
            "fault",
            regimes=PIPELINE,
            regime_hold=True,
            faults=(("deadlock", "0.08"),),
            ramp=("disk", "0.05", "0.25"),
        ),
        Chapter(
            "capacity-plateau",
            12,
            "fault",
            regimes=PIPELINE,
            regime_hold=True,
            faults=(("deadlock", "0.18"), ("disk", "0.25"), ("queue_throttle", "0.10")),
        ),
        Chapter(
            "partial-recovery",
            12,
            "recovery",
            regimes=PIPELINE,
            regime_hold=True,
            faults=(("deadlock", "0.06"), ("disk", "0.12"), ("queue_throttle", "0.04")),
        ),
        Chapter("drain-tail", 14, "recovery", regimes=PIPELINE, regime_hold=True),
    ]


def morning_error_storm_chapters() -> list[Chapter]:
    """60 minutes: auth, files, store, and retry storms with a recovery tail."""
    return [
        Chapter("baseline", 10, "baseline", regimes=PIPELINE, regime_hold=True),
        Chapter(
            "auth-storm",
            8,
            "fault",
            regimes=PIPELINE,
            regime_hold=True,
            faults=(("auth_refresh", "on"),),
            pulses=(("files_throttle", "0.15", 3.0, 7.0),),
        ),
        Chapter(
            "files-storm",
            8,
            "fault",
            regimes=PIPELINE,
            regime_hold=True,
            faults=(("files_errors", "0.60"), ("files_throttle", "0.50")),
        ),
        Chapter(
            "store-storm",
            8,
            "fault",
            regimes=PIPELINE,
            regime_hold=True,
            faults=(("deadlock", "0.25"), ("disk", "0.20")),
        ),
        Chapter(
            "retry-tail",
            10,
            "fault",
            regimes=PIPELINE,
            regime_hold=True,
            faults=(("queue_throttle", "0.12"), ("poison", "0.03"), ("client_retries", "2")),
        ),
        Chapter("storm-recovery", 16, "recovery", regimes=PIPELINE, regime_hold=True),
    ]


def morning_open_chapters() -> list[Chapter]:
    """70 minutes: one labeled window with several low-rate mechanisms at once."""
    return [
        Chapter("morning", 15, "baseline", regimes=PIPELINE, regime_hold=True),
        Chapter(
            "open",
            40,
            "fault",
            regimes=PIPELINE,
            faults=(
                ("queue_throttle", "0.08"),
                ("poison", "0.02"),
                ("deadlock", "0.08"),
                ("disk", "0.25"),
            ),
            pulses=(("auth_refresh", "on", 18.0, 20.0),),
        ),
        Chapter("tail", 15, "unlabeled", regimes=PIPELINE),
    ]


def _sleep(minutes: float, label: str) -> None:
    end = time.time() + minutes * 60
    while (left := end - time.time()) > 0:
        print(f"\r  {label}: {left / 60:5.1f} min left ", end="", flush=True)
        time.sleep(min(5, left))
    print()


def _start_chapter(manifest: dict, chapter: Chapter, root: Path, stamp: datetime) -> None:
    manifest.setdefault("chapters", []).append({
        "name": chapter.name,
        "role": chapter.role,
        "start": runs.iso(stamp),
        "end": None,
        "faults": {kind: value for kind, value in chapter.faults},
        "regimes": {kind: value for kind, value in chapter.regimes},
        "ramp": list(chapter.ramp) if chapter.ramp else None,
        "wave": list(chapter.wave) if chapter.wave else None,
        "regime_hold": chapter.regime_hold,
        "pulses": [list(item) for item in chapter.pulses],
    })
    runs.write_manifest(manifest, root, make_latest=False)


def _end_chapter(manifest: dict, root: Path, stamp: datetime) -> None:
    chapters = manifest.get("chapters") or []
    if chapters and chapters[-1].get("end") is None:
        chapters[-1]["end"] = runs.iso(stamp)
        runs.write_manifest(manifest, root, make_latest=False)


def _remember_plan(manifest: dict, chapters: list[Chapter], root: Path) -> None:
    offset = 0.0
    plan = []
    for chapter in chapters:
        plan.append({
            "name": chapter.name,
            "role": chapter.role,
            "offset_min": offset,
            "minutes": chapter.minutes,
            "faults": {kind: value for kind, value in chapter.faults},
            "regimes": {kind: value for kind, value in chapter.regimes},
            "ramp": list(chapter.ramp) if chapter.ramp else None,
            "wave": list(chapter.wave) if chapter.wave else None,
            "regime_hold": chapter.regime_hold,
            "pulses": [list(item) for item in chapter.pulses],
        })
        offset += chapter.minutes
    manifest["plan"] = plan
    runs.write_manifest(manifest, root, make_latest=False)


def _ramp_steps(start: float, end: float, minutes: float) -> list[tuple[float, float]]:
    """Values and sleep lengths, in minutes, covering ``minutes`` exactly."""
    n = max(1, int(round(minutes * 60 / RAMP_STEP_S)))
    sleep = minutes / n
    if n == 1:
        return [(end, sleep)]
    return [(start + (end - start) * i / (n - 1), sleep) for i in range(n)]


def _wave_steps(start: float, peak: float, minutes: float) -> list[tuple[float, float]]:
    """Rise from ``start`` to ``peak`` over the first half, then return to ``start``."""
    half = minutes / 2
    return _ramp_steps(start, peak, half) + _ramp_steps(peak, start, half)


def _release(set_fault: Callable[..., dict]) -> None:
    set_fault("reset")
    set_fault("leak_release")


def run_scenario(
    *,
    baseline_min: float,
    fault_min: float,
    gap_min: float,
    runs_dir: Path,
    sleep: Callable[[float, str], None],
    now: Callable[[], datetime],
    set_fault: Callable[..., dict],
    steps: list[tuple[str, str]] = STEPS,
    profile: str = "default",
    entropy_seed: int | None = None,
    arm_entropy: Callable[[int], None] | None = None,
    collect: Callable[..., object] | None = None,
    duration_scale: float = 1.0,
) -> dict:
    """Drive the fault timeline and record it on a run manifest. ``sleep`` receives minutes."""
    if profile == "long":
        return _run_long(runs_dir=runs_dir, sleep=sleep, now=now, set_fault=set_fault)
    if profile == "dependencies":
        return _run_dependencies(runs_dir=runs_dir, sleep=sleep, now=now, set_fault=set_fault)
    if profile == "dependencies-long":
        return _run_dependencies_long(runs_dir=runs_dir, sleep=sleep, now=now, set_fault=set_fault)
    if profile == "day":
        return _run_named(
            chapters=_scaled_chapters(day_chapters(), duration_scale),
            runs_dir=runs_dir,
            sleep=sleep,
            now=now,
            set_fault=set_fault,
            banner=(
                "Module 3 lesson 1 will take ~{total:.0f} min. "
                f"Start it with load already running, for example load-bg {DAY_LOAD} 20 "
                "with LOAD_SCRIPT=/scripts/load-day.js."
            ),
        )
    if profile == "day-batch":
        return _run_named(
            chapters=_scaled_chapters(day_batch_chapters(), duration_scale),
            runs_dir=runs_dir,
            sleep=sleep,
            now=now,
            set_fault=set_fault,
            banner=(
                "Module 3 lesson 2 will take ~{total:.0f} min. "
                f"Start it with load already running, for example load-bg {DAY_BATCH_LOAD} 20 "
                "with LOAD_SCRIPT=/scripts/load-day.js."
            ),
        )
    if profile == "morning":
        return _run_named(
            chapters=_scaled_chapters(morning_chapters(), duration_scale),
            runs_dir=runs_dir,
            sleep=sleep,
            now=now,
            set_fault=set_fault,
            banner=(
                "Module 4 lesson 1 will take ~{total:.0f} min. "
                f"Start it with load already running, for example load-bg {MORNING_LOAD} 20 "
                "with LOAD_SCRIPT=/scripts/load-morning.js, after up-morning."
            ),
        )
    if profile == "morning-hops":
        return _run_named(
            chapters=_scaled_chapters(morning_hops_chapters(), duration_scale),
            runs_dir=runs_dir,
            sleep=sleep,
            now=now,
            set_fault=set_fault,
            banner=(
                "Module 4 lesson 2 will take ~{total:.0f} min. "
                f"Start it with load already running, for example load-bg {MORNING_HOPS_LOAD} 20 "
                "with LOAD_SCRIPT=/scripts/load-morning.js, after up-morning."
            ),
        )
    if profile == "morning-chaos":
        return _run_chaos(
            runs_dir=runs_dir,
            sleep=sleep,
            now=now,
            set_fault=set_fault,
            entropy_seed=entropy_seed,
            arm_entropy=arm_entropy,
            collect=collect,
            duration_scale=duration_scale,
        )
    if profile == "morning-tide":
        return _run_chaos_variant(
            profile="morning-tide",
            chapters=_scaled_chapters(morning_tide_chapters(), duration_scale),
            load_script="load-morning-tide.js",
            load_duration=MORNING_VARIANT_LOAD,
            runs_dir=runs_dir,
            sleep=sleep,
            now=now,
            set_fault=set_fault,
            entropy_seed=entropy_seed,
            arm_entropy=arm_entropy,
            collect=collect,
        )
    if profile == "morning-spike":
        return _run_chaos_variant(
            profile="morning-spike",
            chapters=_scaled_chapters(morning_spike_chapters(), duration_scale),
            load_script="load-morning-spike.js",
            load_duration=MORNING_VARIANT_LOAD,
            runs_dir=runs_dir,
            sleep=sleep,
            now=now,
            set_fault=set_fault,
            entropy_seed=entropy_seed,
            arm_entropy=arm_entropy,
            collect=collect,
        )
    if profile == "morning-mix-shift":
        return _run_chaos_variant(
            profile="morning-mix-shift",
            chapters=_scaled_chapters(morning_mix_shift_chapters(), duration_scale),
            load_script="load-morning-mix-shift.js",
            load_duration=MORNING_VARIANT_LOAD,
            runs_dir=runs_dir,
            sleep=sleep,
            now=now,
            set_fault=set_fault,
            entropy_seed=entropy_seed,
            arm_entropy=arm_entropy,
            collect=collect,
        )
    if profile == "morning-saturation":
        return _run_chaos_variant(
            profile="morning-saturation",
            chapters=_scaled_chapters(morning_saturation_chapters(), duration_scale),
            load_script="load-morning-saturation.js",
            load_duration=MORNING_VARIANT_LOAD,
            runs_dir=runs_dir,
            sleep=sleep,
            now=now,
            set_fault=set_fault,
            entropy_seed=entropy_seed,
            arm_entropy=arm_entropy,
            collect=collect,
        )
    if profile == "morning-error-storm":
        return _run_chaos_variant(
            profile="morning-error-storm",
            chapters=_scaled_chapters(morning_error_storm_chapters(), duration_scale),
            load_script="load-morning-error-storm.js",
            load_duration=MORNING_VARIANT_LOAD,
            runs_dir=runs_dir,
            sleep=sleep,
            now=now,
            set_fault=set_fault,
            entropy_seed=entropy_seed,
            arm_entropy=arm_entropy,
            collect=collect,
        )
    if profile == "morning-open":
        return _run_named(
            chapters=_scaled_chapters(morning_open_chapters(), duration_scale),
            runs_dir=runs_dir,
            sleep=sleep,
            now=now,
            set_fault=set_fault,
            banner=(
                "Module 4 lesson 3 will take ~{total:.0f} min. "
                f"Start it with load already running, for example load-bg {MORNING_OPEN_LOAD} 20 "
                "with LOAD_SCRIPT=/scripts/load-morning.js, after up-morning."
            ),
        )
    if profile != "default":
        raise ValueError(f"unknown scenario profile {profile!r}")
    return _run_default(
        baseline_min=baseline_min,
        fault_min=fault_min,
        gap_min=gap_min,
        runs_dir=runs_dir,
        sleep=sleep,
        now=now,
        set_fault=set_fault,
        steps=steps,
    )


def _run_default(
    *,
    baseline_min: float,
    fault_min: float,
    gap_min: float,
    runs_dir: Path,
    sleep: Callable[[float, str], None],
    now: Callable[[], datetime],
    set_fault: Callable[..., dict],
    steps: list[tuple[str, str]],
) -> dict:
    manifest = runs.begin_scenario(runs_dir, now())
    chapters = [
        Chapter("baseline", baseline_min, "baseline"),
        *[
            piece
            for index, (kind, value) in enumerate(steps, start=1)
            for piece in (
                Chapter(kind, fault_min, "fault", faults=((kind, value),)),
                Chapter(f"recovery-{index}", gap_min, "recovery"),
            )
        ],
    ]

    def log(event: str) -> None:
        stamp = now()
        print(f"[{runs.local_iso(stamp)}] {event}")
        runs.record_event(manifest, event, runs_dir, now=stamp)

    _remember_plan(manifest, chapters, runs_dir)
    total = baseline_min + len(steps) * (fault_min + gap_min)
    print(f"Scenario will take ~{total:.0f} min. Make sure k6 load is running. Ctrl+C resets faults.")
    print(f"Recording {runs_dir / (manifest['run_id'] + '.json')}")
    try:
        set_fault("reset")
        _start_chapter(manifest, chapters[0], runs_dir, now())
        log("baseline start")
        sleep(baseline_min, "baseline")
        _end_chapter(manifest, runs_dir, now())
        for index, (kind, value) in enumerate(steps):
            fault_chapter = chapters[1 + index * 2]
            recovery = chapters[2 + index * 2]
            _start_chapter(manifest, fault_chapter, runs_dir, now())
            set_fault(kind, value)
            log(f"fault {kind}={value} ON")
            sleep(fault_min, f"fault {kind}")
            set_fault("reset")
            log(f"fault {kind} OFF")
            _end_chapter(manifest, runs_dir, now())
            _start_chapter(manifest, recovery, runs_dir, now())
            sleep(gap_min, "recovery")
            _end_chapter(manifest, runs_dir, now())
        log("scenario done")
    except KeyboardInterrupt:
        _end_chapter(manifest, runs_dir, now())
        set_fault("reset")
        log("interrupted - faults reset")
        raise
    return manifest


def _run_long(
    *,
    runs_dir: Path,
    sleep: Callable[[float, str], None],
    now: Callable[[], datetime],
    set_fault: Callable[..., dict],
) -> dict:
    chapters = long_chapters()
    manifest = runs.begin_scenario(runs_dir, now())

    def log(event: str) -> None:
        stamp = now()
        print(f"[{runs.local_iso(stamp)}] {event}")
        runs.record_event(manifest, event, runs_dir, now=stamp)

    _remember_plan(manifest, chapters, runs_dir)
    total = sum(chapter.minutes for chapter in chapters)
    print(f"Long session will take ~{total:.0f} min. Start it with load already running, for example load {LONG_LOAD} 20.")
    print("Ctrl+C resets faults and releases the leak.")
    print(f"Recording {runs_dir / (manifest['run_id'] + '.json')}")
    offset = 0.0
    for chapter in chapters:
        print(f"  {offset:6.0f} min  {chapter.name} ({chapter.minutes:.0f} min, {chapter.role})")
        offset += chapter.minutes
    try:
        for chapter in chapters:
            _play_chapter(chapter, manifest, runs_dir, sleep, now, set_fault, log)
        log("scenario done")
        try:
            set_fault("leak_release")
        except OSError as exc:
            print(f"[sre-scenario] scenario is recorded; could not release the leak: {exc}")
        else:
            log("fault leak released")
    except KeyboardInterrupt:
        _end_chapter(manifest, runs_dir, now())
        _release(set_fault)
        log("interrupted - faults reset")
        raise
    return manifest


def _run_dependencies(
    *,
    runs_dir: Path,
    sleep: Callable[[float, str], None],
    now: Callable[[], datetime],
    set_fault: Callable[..., dict],
) -> dict:
    chapters = dependency_chapters()
    manifest = runs.begin_scenario(runs_dir, now())

    def log(event: str) -> None:
        stamp = now()
        print(f"[{runs.local_iso(stamp)}] {event}")
        runs.record_event(manifest, event, runs_dir, now=stamp)

    _remember_plan(manifest, chapters, runs_dir)
    total = sum(chapter.minutes for chapter in chapters)
    print(f"Module 2 lesson 1 will take ~{total:.0f} min. Start it with load already running, for example load {DEPENDENCY_LOAD} 20.")
    print("Ctrl+C resets faults.")
    print(f"Recording {runs_dir / (manifest['run_id'] + '.json')}")
    offset = 0.0
    for chapter in chapters:
        print(f"  {offset:6.0f} min  {chapter.name} ({chapter.minutes:.0f} min, {chapter.role})")
        offset += chapter.minutes
    try:
        for chapter in chapters:
            _play_chapter(chapter, manifest, runs_dir, sleep, now, set_fault, log)
        log("scenario done")
    except KeyboardInterrupt:
        _end_chapter(manifest, runs_dir, now())
        _release(set_fault)
        log("interrupted - faults reset")
        raise
    return manifest


def _run_dependencies_long(
    *,
    runs_dir: Path,
    sleep: Callable[[float, str], None],
    now: Callable[[], datetime],
    set_fault: Callable[..., dict],
) -> dict:
    chapters = dependency_long_chapters()
    manifest = runs.begin_scenario(runs_dir, now())

    def log(event: str) -> None:
        stamp = now()
        print(f"[{runs.local_iso(stamp)}] {event}")
        runs.record_event(manifest, event, runs_dir, now=stamp)

    _remember_plan(manifest, chapters, runs_dir)
    total = sum(chapter.minutes for chapter in chapters)
    print(
        f"Module 2 lesson 2 will take ~{total:.0f} min. "
        f"Start it with load already running, for example load-bg {DEPENDENCY_LONG_LOAD} 20."
    )
    print("Ctrl+C resets faults.")
    print(f"Recording {runs_dir / (manifest['run_id'] + '.json')}")
    offset = 0.0
    for chapter in chapters:
        print(f"  {offset:6.0f} min  {chapter.name} ({chapter.minutes:.0f} min, {chapter.role})")
        offset += chapter.minutes
    try:
        for chapter in chapters:
            _play_chapter(chapter, manifest, runs_dir, sleep, now, set_fault, log)
        log("scenario done")
    except KeyboardInterrupt:
        _end_chapter(manifest, runs_dir, now())
        _release(set_fault)
        log("interrupted - faults reset")
        raise
    return manifest


def _chaos_owner_urls() -> list[tuple[str, str]]:
    return [(name, os.getenv(env_name, default)) for name, env_name, default in CHAOS_OWNERS]


def _fetch_owner_bins(base: str, since: int, close: bool) -> list[dict] | None:
    try:
        body = fault.call_at(
            base, "/entropy/bins", method="GET", timeout=2.0,
            since=since, close=1 if close else 0,
        )
    except SystemExit:
        return None
    if not body.get("entropy_on", True):
        return None
    return list(body.get("bins") or [])


def _write_chaos_lines(path: Path, seen: set[int], grouped: dict[int, dict[str, dict | None]], owners: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        for stamp in sorted(grouped):
            if stamp in seen:
                continue
            rows = grouped[stamp]
            if any(owner not in rows for owner in owners):
                continue
            merged = merge_owner_payloads({owner: rows.get(owner) for owner in owners})
            merged["t"] = datetime.fromtimestamp(stamp, timezone.utc).isoformat()
            handle.write(json.dumps(merged) + "\n")
            seen.add(stamp)


def _start_chaos_collector(path: Path):
    """Poll closed bins until the returned finisher runs one ``close=1``."""
    seen: set[int] = set()
    owners = _chaos_owner_urls()
    names = [name for name, _base in owners]
    stop = threading.Event()

    def grouped(close: bool) -> dict[int, dict[str, dict | None]]:
        found: dict[int, dict[str, dict | None]] = {}
        for name, base in owners:
            rows = _fetch_owner_bins(base, 0, close)
            if rows is None:
                continue
            for row in rows:
                found.setdefault(int(row["t"]), {})[name] = row
        return found

    def loop() -> None:
        while not stop.wait(15):
            _write_chaos_lines(path, seen, grouped(False), names)

    thread = threading.Thread(target=loop, name="chaos-bins", daemon=True)
    thread.start()

    def finish() -> None:
        stop.set()
        thread.join(timeout=2)
        # One close=1. A missing owner is a gap, not a skipped line and not zeros.
        final = grouped(True)
        forced: dict[int, dict[str, dict | None]] = {}
        for stamp, rows in final.items():
            forced[stamp] = {name: rows.get(name) for name in names}
        _write_chaos_lines(path, seen, forced, names)

    return finish


def _run_chaos(
    *,
    runs_dir: Path,
    sleep: Callable[[float, str], None],
    now: Callable[[], datetime],
    set_fault: Callable[..., dict],
    entropy_seed: int | None,
    arm_entropy: Callable[[int], None] | None,
    collect: Callable[..., object] | None,
    duration_scale: float = 1.0,
) -> dict:
    """One held pipeline. Draws start with the arm, not with a fault rectangle."""
    chapters = _scaled_chapters(morning_chaos_chapters(), duration_scale)
    manifest = runs.begin_scenario(runs_dir, now())
    seed = new_seed() if entropy_seed is None else int(entropy_seed)
    seed_hex = f"{seed:016x}"

    def log(event: str) -> None:
        stamp = now()
        print(f"[{runs.local_iso(stamp)}] {event}")
        runs.record_event(manifest, event, runs_dir, now=stamp)

    _remember_plan(manifest, chapters, runs_dir)
    load = manifest.get("load") or {}
    if load.get("start"):
        gap = now() - runs.parse_time(load["start"])
        if gap.total_seconds() > 120:
            print("[sre-scenario] load started more than 2 minutes before the scenario. The training window includes that quiet prefix.")
    print(f"Module 4 bonus will take ~{chapters[0].minutes:.0f} min.")
    print(
        f"Start it with load already running, for example load-bg {MORNING_CHAOS_LOAD} 20 "
        "with LOAD_SCRIPT=/scripts/load-morning.js, after up-morning."
    )
    print("Ctrl+C resets faults and disarms the draws.")
    print(f"Recording {runs_dir / (manifest['run_id'] + '.json')}")
    print(f"  {0:6.0f} min  chaos (60 min, unlabeled)")
    bins_path = Path(runs_dir) / f"{manifest['run_id']}.entropy.jsonl"
    manifest["entropy"] = {
        "engine": "splitmix64-v1",
        "seed": seed_hex,
        "bins": str(bins_path).replace("\\", "/"),
        "armed_at": None,
        "disarmed_at": None,
    }
    runs.write_manifest(manifest, runs_dir, make_latest=False)
    arm = arm_entropy if arm_entropy is not None else fault.arm_entropy
    chapter = chapters[0]
    finisher = None
    try:
        set_fault("reset")
        _start_chapter(manifest, chapter, runs_dir, now())
        log("chapter chaos start")
        try:
            arm(seed)
        except Exception:
            set_fault("reset")
            raise
        manifest["entropy"]["armed_at"] = runs.iso(now())
        runs.write_manifest(manifest, runs_dir, make_latest=False)
        log(f"entropy seed={seed_hex} armed")
        set_fault("pipeline", "on")
        log("regime pipeline=on hold")
        if collect is None:
            finisher = _start_chaos_collector(bins_path)
        else:
            returned = collect(manifest, runs_dir)
            finisher = returned if callable(returned) else None
        sleep(chapter.minutes, chapter.name)
        if finisher is not None:
            finisher()
        set_fault("reset")
        manifest["entropy"]["disarmed_at"] = runs.iso(now())
        runs.write_manifest(manifest, runs_dir, make_latest=False)
        log("regime pipeline OFF")
        _end_chapter(manifest, runs_dir, now())
        log("chapter chaos end")
        log("scenario done")
    except KeyboardInterrupt:
        if finisher is not None:
            finisher()
        _end_chapter(manifest, runs_dir, now())
        set_fault("reset")
        log("interrupted - faults reset")
        raise
    return manifest


def _clear_variant_fault(kind: str, set_fault: Callable[..., dict]) -> None:
    """Return an explicit morning fault to its off state without calling reset."""
    values = {
        "worker_ack": "on",
        "auth_refresh": "off",
        "client_retries": "0",
        "retries": "0",
        "poison": "0",
        "queue_throttle": "0",
        "deadlock": "0",
        "disk": "0",
        "files_errors": "0",
        "files_throttle": "0",
        "latency": "0",
        "cpu": "off",
        "errors": "0",
    }
    set_fault(kind, values.get(kind, "0"))


def _reset_variant_faults(set_fault: Callable[..., dict]) -> None:
    """Clear explicit variant faults without calling reset and disarming entropy."""
    for kind in (
        "worker_ack",
        "client_retries",
        "retries",
        "poison",
        "queue_throttle",
        "deadlock",
        "disk",
        "files_errors",
        "files_throttle",
        "auth_refresh",
        "latency",
        "cpu",
        "errors",
    ):
        _clear_variant_fault(kind, set_fault)


def _play_variant_chapter(
    chapter: Chapter,
    manifest: dict,
    runs_dir: Path,
    sleep: Callable[[float, str], None],
    now: Callable[[], datetime],
    set_fault: Callable[..., dict],
    log: Callable[[str], None],
    profile: str,
    first_experimental_chapter: bool,
) -> None:
    """Play a traffic/fault chapter while leaving the entropy sidecars armed."""
    _start_chapter(manifest, chapter, runs_dir, now())
    log(f"chapter {chapter.name} start")
    if chapter.role == "baseline":
        log("baseline start")
    else:
        log(f"regime traffic-profile={profile} ON")

    active: list[str] = []
    for kind, value in chapter.faults:
        set_fault(kind, value)
        log(f"fault {kind}={value} ON")
        if kind not in active:
            active.append(kind)
    steps: list[tuple[float, float]] | None = None
    stepped: str | None = None
    if chapter.ramp:
        kind, raw_start, raw_end = chapter.ramp
        steps = _ramp_steps(float(raw_start), float(raw_end), chapter.minutes)
        stepped = kind
    elif chapter.wave:
        kind, raw_start, raw_peak = chapter.wave
        steps = _wave_steps(float(raw_start), float(raw_peak), chapter.minutes)
        stepped = kind
    if steps is not None and stepped is not None:
        first = True
        for value, pause in steps:
            rendered = f"{value:.3f}"
            set_fault(stepped, rendered)
            log(f"fault {stepped}={rendered} ON" if first else f"fault {stepped}={rendered}")
            first = False
            sleep(pause, f"{chapter.name} {stepped}")
        if stepped not in active:
            active.append(stepped)
    elif chapter.pulses:
        _play_pulses(chapter, sleep, set_fault, log, active)
    else:
        sleep(chapter.minutes, chapter.name)

    for kind in active:
        _clear_variant_fault(kind, set_fault)
        log(f"fault {kind} OFF")
    _end_chapter(manifest, runs_dir, now())
    log(f"chapter {chapter.name} end")


def _run_chaos_variant(
    *,
    profile: str,
    chapters: list[Chapter],
    load_script: str,
    load_duration: str,
    runs_dir: Path,
    sleep: Callable[[float, str], None],
    now: Callable[[], datetime],
    set_fault: Callable[..., dict],
    entropy_seed: int | None,
    arm_entropy: Callable[[int], None] | None,
    collect: Callable[..., object] | None,
) -> dict:
    """Run a named chaos variant with a quiet baseline and persistent entropy sidecars."""
    manifest = runs.begin_scenario(runs_dir, now())
    seed = new_seed() if entropy_seed is None else int(entropy_seed)
    seed_hex = f"{seed:016x}"

    def log(event: str) -> None:
        stamp = now()
        print(f"[{runs.local_iso(stamp)}] {event}")
        runs.record_event(manifest, event, runs_dir, now=stamp)

    _remember_plan(manifest, chapters, runs_dir)
    manifest["profile"] = profile
    total = sum(chapter.minutes for chapter in chapters)
    print(f"Module 5 {profile} will take ~{total:.0f} min.")
    print(
        f"Start it with load already running, for example load-bg {load_duration} 20 "
        f"with LOAD_SCRIPT=/scripts/{load_script}, after up-morning."
    )
    print("Ctrl+C resets explicit faults and disarms the entropy sidecars.")
    print(f"Recording {runs_dir / (manifest['run_id'] + '.json')}")

    bins_path = Path(runs_dir) / f"{manifest['run_id']}.entropy.jsonl"
    manifest["entropy"] = {
        "engine": "splitmix64-v1",
        "profile": profile,
        "load_script": load_script,
        "seed": seed_hex,
        "bins": str(bins_path).replace("\\", "/"),
        "armed_at": None,
        "disarmed_at": None,
    }
    runs.write_manifest(manifest, runs_dir, make_latest=False)

    arm = arm_entropy if arm_entropy is not None else fault.arm_entropy
    finisher = None
    baseline = chapters[0]
    try:
        set_fault("pipeline", "on")
        log("regime pipeline=on hold")
        _start_chapter(manifest, baseline, runs_dir, now())
        log("chapter baseline start")
        log("baseline start")
        sleep(baseline.minutes, baseline.name)
        _end_chapter(manifest, runs_dir, now())
        log("chapter baseline end")

        try:
            arm(seed)
        except Exception:
            set_fault("reset")
            raise
        manifest["entropy"]["armed_at"] = runs.iso(now())
        runs.write_manifest(manifest, runs_dir, make_latest=False)
        log(f"entropy seed={seed_hex} armed")

        if collect is None:
            finisher = _start_chaos_collector(bins_path)
        else:
            returned = collect(manifest, runs_dir)
            finisher = returned if callable(returned) else None

        for chapter_index, chapter in enumerate(chapters[1:], start=1):
            _play_variant_chapter(
                chapter,
                manifest,
                runs_dir,
                sleep,
                now,
                set_fault,
                log,
                profile,
                first_experimental_chapter=chapter_index == 1,
            )

        if finisher is not None:
            finisher()
        fault.disarm_entropy()
        _reset_variant_faults(set_fault)
        manifest["entropy"]["disarmed_at"] = runs.iso(now())
        runs.write_manifest(manifest, runs_dir, make_latest=False)
        set_fault("pipeline", "off")
        log("regime pipeline=off")
        log("scenario done")
    except BaseException as exc:
        try:
            try:
                if finisher is not None:
                    finisher()
                fault.disarm_entropy()
                _reset_variant_faults(set_fault)
            finally:
                set_fault("pipeline", "off")
        finally:
            _end_chapter(manifest, runs_dir, now())
            if isinstance(exc, KeyboardInterrupt):
                log("interrupted - entropy and pipeline cleanup attempted")
            else:
                log("failed - entropy and pipeline cleanup attempted")
        raise
    return manifest


def _run_named(
    *,
    chapters: list[Chapter],
    runs_dir: Path,
    sleep: Callable[[float, str], None],
    now: Callable[[], datetime],
    set_fault: Callable[..., dict],
    banner: str,
) -> dict:
    """Play a fixed chapter list. Used by the module 3 profiles."""
    manifest = runs.begin_scenario(runs_dir, now())

    def log(event: str) -> None:
        stamp = now()
        print(f"[{runs.local_iso(stamp)}] {event}")
        runs.record_event(manifest, event, runs_dir, now=stamp)

    _remember_plan(manifest, chapters, runs_dir)
    total = sum(chapter.minutes for chapter in chapters)
    print(banner.format(total=total))
    print("Ctrl+C resets faults.")
    print(f"Recording {runs_dir / (manifest['run_id'] + '.json')}")
    offset = 0.0
    for chapter in chapters:
        print(f"  {offset:6.0f} min  {chapter.name} ({chapter.minutes:.0f} min, {chapter.role})")
        offset += chapter.minutes
    try:
        for chapter in chapters:
            _play_chapter(chapter, manifest, runs_dir, sleep, now, set_fault, log)
        log("scenario done")
    except KeyboardInterrupt:
        _end_chapter(manifest, runs_dir, now())
        _release(set_fault)
        log("interrupted - faults reset")
        raise
    return manifest


def _pulse_off(value: str) -> str:
    try:
        float(value)
    except ValueError:
        return "off"
    return "0"


def _play_pulses(
    chapter: Chapter,
    sleep: Callable[[float, str], None],
    set_fault: Callable[..., dict],
    log: Callable[[str], None],
    active: list[str],
) -> None:
    """Sleep through the chapter, turning each pulse on and off at its minute marks."""
    marks: list[tuple[float, int, str, str]] = []
    for kind, value, start, end in chapter.pulses:
        marks.append((float(start), 0, kind, value))
        marks.append((float(end), 1, kind, _pulse_off(value)))
    marks.sort()
    cursor = 0.0
    for minute, action, kind, value in marks:
        minute = min(max(minute, cursor), chapter.minutes)
        pause = minute - cursor
        if pause > 0:
            sleep(pause, chapter.name)
            cursor = minute
        set_fault(kind, value)
        if action == 0:
            log(f"fault {kind}={value} ON")
            if kind not in active:
                active.append(kind)
        else:
            log(f"fault {kind}={value}")
    tail = chapter.minutes - cursor
    if tail > 0:
        sleep(tail, chapter.name)


def _play_chapter(
    chapter: Chapter,
    manifest: dict,
    runs_dir: Path,
    sleep: Callable[[float, str], None],
    now: Callable[[], datetime],
    set_fault: Callable[..., dict],
    log: Callable[[str], None],
) -> None:
    set_fault("reset")
    _start_chapter(manifest, chapter, runs_dir, now())
    log(f"chapter {chapter.name} start")
    if chapter.role == "baseline":
        log("baseline start")
    active_regimes: list[str] = []
    for kind, value in chapter.regimes:
        set_fault(kind, value)
        if chapter.regime_hold:
            log(f"regime {kind}={value} hold")
        else:
            log(f"regime {kind}={value} ON")
        active_regimes.append(kind)
    active: list[str] = []
    for kind, value in chapter.faults:
        set_fault(kind, value)
        log(f"fault {kind}={value} ON")
        active.append(kind)
    steps: list[tuple[float, float]] | None = None
    stepped: str | None = None
    if chapter.ramp:
        kind, raw_start, raw_end = chapter.ramp
        steps = _ramp_steps(float(raw_start), float(raw_end), chapter.minutes)
        stepped = kind
    elif chapter.wave:
        kind, raw_start, raw_peak = chapter.wave
        steps = _wave_steps(float(raw_start), float(raw_peak), chapter.minutes)
        stepped = kind
    if steps is not None and stepped is not None:
        first = True
        for value, pause in steps:
            rendered = f"{value:.3f}"
            set_fault(stepped, rendered)
            log(f"fault {stepped}={rendered} ON" if first else f"fault {stepped}={rendered}")
            first = False
            sleep(pause, f"{chapter.name} {stepped}")
        if stepped not in active:
            active.append(stepped)
    elif chapter.pulses:
        _play_pulses(chapter, sleep, set_fault, log, active)
    else:
        sleep(chapter.minutes, chapter.name)
    if chapter.stop_leak:
        set_fault("leak", "0")
        if "leak" not in active:
            active.append("leak")
    set_fault("reset")
    for kind in active_regimes:
        log(f"regime {kind} OFF")
    for kind in active:
        log(f"fault {kind} OFF")
    _end_chapter(manifest, runs_dir, now())
    log(f"chapter {chapter.name} end")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="sre-scenario", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument(
        "--profile",
        choices=[
            "default", "long", "dependencies", "dependencies-long", "day", "day-batch",
            "morning", "morning-hops", "morning-open", "morning-chaos",
            "morning-tide", "morning-spike", "morning-mix-shift",
            "morning-saturation", "morning-error-storm",
        ],
        default="default",
    )
    p.add_argument("--seed", default=None, help="chaos profile only: 16 hex chars, or a decimal integer")
    p.add_argument("--baseline-min", type=float, default=10)
    p.add_argument("--fault-min", type=float, default=3)
    p.add_argument("--gap-min", type=float, default=3)
    p.add_argument(
        "--duration-scale",
        type=float,
        default=1.0,
        help="scale named chapter durations for batch or accelerated runs",
    )
    p.add_argument("--runs-dir", default=str(runs.RUNS_DIR))
    p.add_argument("--start-at-ms", type=int, default=None, help=argparse.SUPPRESS)
    a = p.parse_args(argv)
    if a.start_at_ms is not None:
        remaining = a.start_at_ms / 1000 - time.time()
        if remaining < -1:
            raise SystemExit("scheduled scenario start was missed; retry the run")
        if remaining > 0:
            time.sleep(remaining)
    if a.profile != "default" and (a.baseline_min != 10 or a.fault_min != 3 or a.gap_min != 3):
        print(
            f"[sre-scenario] --profile {a.profile} uses its own timeline. "
            "--baseline-min, --fault-min, and --gap-min apply to the default profile."
        )
    runs_dir = Path(a.runs_dir)
    try:
        manifest = run_scenario(
            baseline_min=a.baseline_min,
            fault_min=a.fault_min,
            gap_min=a.gap_min,
            runs_dir=runs_dir,
            sleep=_sleep,
            now=runs.utcnow,
            set_fault=set_fault,
            profile=a.profile,
            entropy_seed=None if a.seed is None else _parse_seed(a.seed),
            duration_scale=a.duration_scale,
        )
    except KeyboardInterrupt:
        return 0
    print(f"\nWrote {runs_dir / (manifest['run_id'] + '.json')}")
    if a.profile == "long":
        print(f"Now analyze it:  uv run sre-pca --run {manifest['run_id']} --reports-dir reports/long-run")
        print("Compare a second pass with the traffic wave removed:")
        print(f"  uv run sre-pca --run {manifest['run_id']} --deseason stl --period 20 --reports-dir reports/long-run-deseason")
    elif a.profile == "dependencies":
        run_id = manifest["run_id"]
        print(f"Now analyze it:  uv run sre-pca --run {run_id} --features app --reports-dir reports/module2-short-app")
        print(f"  uv run sre-pca --run {run_id} --features dependencies --reports-dir reports/module2-short")
    elif a.profile == "dependencies-long":
        run_id = manifest["run_id"]
        print(f"Now analyze it:  uv run sre-pca --run {run_id} --features app --reports-dir reports/module2-long-app")
        print(f"  uv run sre-pca --run {run_id} --features dependencies --reports-dir reports/module2-long")
    elif a.profile == "day":
        run_id = manifest["run_id"]
        print(f"Now analyze it:  uv run sre-pca --run {run_id} --reports-dir reports/module3-day")
        print(
            f"  uv run sre-pca --run {run_id} --deseason stl --period 120 "
            "--reports-dir reports/module3-day-deseason"
        )
    elif a.profile == "day-batch":
        run_id = manifest["run_id"]
        print(f"Now analyze it:  uv run sre-pca --run {run_id} --reports-dir reports/module3-batch")
        print(
            f"  uv run sre-pca --run {run_id} --train-chapters batch-1,batch-2 "
            "--reports-dir reports/module3-batch-model"
        )
    elif a.profile == "morning":
        run_id = manifest["run_id"]
        print(
            f"Now analyze it:  uv run sre-pca --run {run_id} --features morning-user "
            "--reports-dir reports/module4-morning-user"
        )
        print(
            f"  uv run sre-pca --run {run_id} --features morning --train-chapters batch "
            "--reports-dir reports/module4-morning-job"
        )
    elif a.profile == "morning-hops":
        run_id = manifest["run_id"]
        print(
            f"Now analyze it:  uv run sre-pca --run {run_id} --features morning-user "
            "--reports-dir reports/module4-hops-user"
        )
        print(
            f"  uv run sre-pca --run {run_id} --features morning "
            "--reports-dir reports/module4-hops"
        )
    elif a.profile == "morning-open":
        run_id = manifest["run_id"]
        print(
            f"Now analyze it:  uv run sre-pca --run {run_id} --features morning-user "
            "--reports-dir reports/module4-open-user"
        )
        print(
            f"  uv run sre-pca --run {run_id} --features morning "
            "--reports-dir reports/module4-open"
        )
    elif a.profile == "morning-chaos":
        run_id = manifest["run_id"]
        print(f"Seed {manifest.get('entropy', {}).get('seed')}")
        print(
            f"Now analyze it:  uv run sre-pca --run {run_id} --features morning-user "
            "--reports-dir reports/module4-chaos-user"
        )
        print(
            f"  uv run sre-pca --run {run_id} --features morning "
            "--reports-dir reports/module4-chaos"
        )
        print(
            "  uv run sre-chaos-judge --run "
            f"{run_id} --user-dir reports/module4-chaos-user "
            "--morning-dir reports/module4-chaos --reports-dir reports/module4-chaos-judge"
        )
    elif a.profile in {
        "morning-tide",
        "morning-spike",
        "morning-mix-shift",
        "morning-saturation",
        "morning-error-storm",
    }:
        run_id = manifest["run_id"]
        print(f"Seed {manifest.get('entropy', {}).get('seed')}")
        print(
            f"Now analyze it:  uv run sre-pca --run {run_id} --features morning-user "
            f"--compare-refit --reports-dir reports/module5-{a.profile}-user"
        )
        print(
            f"  uv run sre-pca --run {run_id} --features morning "
            f"--compare-refit --train-chapters baseline "
            f"--reports-dir reports/module5-{a.profile}-morning"
        )
        print(
            f"  uv run sre-archetypes --run {run_id} --features morning "
            "--train-chapters baseline --compare-refit --n-archetypes 3 "
            f"--reports-dir reports/module5-{a.profile}-archetypes"
        )
        print(
            f"  uv run sre-chaos-diversity --run {run_id} "
            f"--reports-dir reports/module5-{a.profile}-diversity"
        )
    else:
        print(f"Now analyze it:  uv run sre-pca --run {manifest['run_id']}")
    return 0


def _parse_seed(text: str) -> int:
    raw = text.strip().lower()
    if raw.startswith("0x"):
        return int(raw, 16)
    if len(raw) == 16 and all(char in "0123456789abcdef" for char in raw):
        return int(raw, 16)
    return int(raw, 10)


if __name__ == "__main__":
    raise SystemExit(main())
