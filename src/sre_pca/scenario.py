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

The long profile repeats the three single faults, then adds retries, a downstream timeout,
and a memory leak that stays after the allocator stops. See docs/modules/01-one-service/lesson-2-combined.md.
The dependencies profile is module 2 lesson 1. See docs/modules/02-dependencies/lesson-1-where-it-sits.md.
The dependencies-long profile is module 2 lesson 2. See docs/modules/02-dependencies/lesson-2-wave-and-breaker.md.
The day profile is module 3 lesson 1. See docs/modules/03-regimes/lesson-1-busy-day.md.
The day-batch profile is module 3 lesson 2. See docs/modules/03-regimes/lesson-2-the-job.md.
"""

from __future__ import annotations

import argparse
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import runs
from .fault import set_fault

STEPS = [("latency", "300"), ("cpu", "on"), ("errors", "0.2")]
RAMP_STEP_S = 30.0
LONG_LOAD = "3h30m"
DEPENDENCY_LOAD = "50m"
DEPENDENCY_LONG_LOAD = "2h30m"
DAY_LOAD = "1h40m"
DAY_BATCH_LOAD = "2h30m"
ARRIVAL_BUSY = "4"
# Database error probability for lesson 2. The wave rises from the start to the peak, then returns.
DB_WAVE_START = "0.05"
DB_WAVE_PEAK = "0.80"


@dataclass(frozen=True)
class Chapter:
    """One named stretch of the long session.

    ``faults`` are applied together at the start. ``regimes`` are applied the same way and logged
    as regime events, not faults. ``ramp`` moves one fault from its first value
    to its last across the chapter. ``wave`` rises from its first value to its peak at the midpoint,
    then returns to the first value. ``stop_leak`` ends allocation and leaves the memory held.
    """

    name: str
    minutes: float
    role: str
    faults: tuple[tuple[str, str], ...] = ()
    regimes: tuple[tuple[str, str], ...] = ()
    ramp: tuple[str, str, str] | None = None
    wave: tuple[str, str, str] | None = None
    stop_leak: bool = False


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
            chapters=day_chapters(),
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
            chapters=day_batch_chapters(),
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
        choices=["default", "long", "dependencies", "dependencies-long", "day", "day-batch"],
        default="default",
    )
    p.add_argument("--baseline-min", type=float, default=10)
    p.add_argument("--fault-min", type=float, default=3)
    p.add_argument("--gap-min", type=float, default=3)
    p.add_argument("--runs-dir", default=str(runs.RUNS_DIR))
    a = p.parse_args(argv)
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
    else:
        print(f"Now analyze it:  uv run sre-pca --run {manifest['run_id']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
