"""The morning-chaos profile arms once and does not paint a fault rectangle."""

import threading
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from sre_pca import fault, runs, scenario

T0 = datetime(2026, 11, 27, 19, 0, tzinfo=timezone.utc)


def _clock(start):
    state = {"t": start}

    def now():
        return state["t"]

    def sleep(minutes, _label):
        state["t"] = state["t"] + timedelta(minutes=minutes)

    return now, sleep


def test_morning_chaos_arms_between_reset_and_the_pipeline(tmp_path):
    chapter = scenario.morning_chaos_chapters()[0]
    assert [item.name for item in scenario.morning_chaos_chapters()] == ["chaos"]
    assert chapter.minutes == 60
    assert chapter.role == "unlabeled"
    assert chapter.regime_hold is True
    assert chapter.regimes == scenario.PIPELINE
    assert chapter.faults == ()
    assert chapter.pulses == ()

    calls = []
    armed = []
    collected = []

    def set_fault(kind, value=None):
        calls.append((kind, value))
        return {}

    def arm(seed):
        armed.append((seed, list(calls)))

    def collect(manifest, _runs_dir):
        collected.append(manifest["entropy"]["seed"])

    now, sleep = _clock(T0)
    manifest = scenario.run_scenario(
        baseline_min=10, fault_min=3, gap_min=3, runs_dir=tmp_path,
        sleep=sleep, now=now, set_fault=set_fault, profile="morning-chaos",
        entropy_seed=1, arm_entropy=arm, collect=collect,
    )
    events = [event for _stamp, event in manifest["events"]]
    assert events == [
        "chapter chaos start",
        "entropy seed=0000000000000001 armed",
        "regime pipeline=on hold",
        "regime pipeline OFF",
        "chapter chaos end",
        "scenario done",
    ]
    assert manifest["scenario"]["baseline_end"] is None
    assert manifest["entropy"]["seed"] == "0000000000000001"
    assert manifest["entropy"]["armed_at"] is not None
    assert calls == [("reset", None), ("pipeline", "on"), ("reset", None)]
    forbidden = {
        "worker_ack", "poison", "queue_throttle", "deadlock", "disk",
        "files_errors", "files_throttle", "auth_refresh",
    }
    assert forbidden.isdisjoint({kind for kind, _value in calls})
    assert armed == [(1, [("reset", None)])]
    assert collected == ["0000000000000001"]
    assert not any(
        (event.startswith("fault ") or event.startswith("regime ")) and event.endswith(" ON")
        for event in events
    )


def test_other_morning_profiles_do_not_arm(tmp_path):
    def arm(_seed):
        raise AssertionError("arm_entropy")

    def collect(_manifest, _runs_dir):
        raise AssertionError("collect")

    for profile in ("morning", "morning-hops", "morning-open"):
        now, sleep = _clock(T0)
        scenario.run_scenario(
            baseline_min=10, fault_min=3, gap_min=3, runs_dir=tmp_path / profile,
            sleep=sleep, now=now, set_fault=lambda *_args, **_kwargs: {},
            profile=profile, entropy_seed=1, arm_entropy=arm, collect=collect,
        )


def test_arm_entropy_disarms_all_nine_and_raises_runtime_error(monkeypatch):
    bases = fault.entropy_bases()
    assert len(bases) == 9
    assert bases[2].endswith(":8021")
    calls = []

    def call_at(base, path, method="POST", timeout=5, **params):
        calls.append((base, path, params.get("on")))
        if path == "/fault/entropy" and params.get("on") == "true" and base == bases[2]:
            raise SystemExit("third base")
        return {}

    monkeypatch.setattr(fault, "call_at", call_at)
    with pytest.raises(RuntimeError) as caught:
        fault.arm_entropy(1)
    assert isinstance(caught.value.__cause__, SystemExit)
    assert [on for _base, path, on in calls if path == "/fault/entropy" and on == "false"] == ["false"] * 9


def test_reset_morning_attempts_all_services_concurrently(monkeypatch):
    bases = ["available", "unavailable", "also-available"]
    barrier = threading.Barrier(len(bases), timeout=5)
    calls = []
    monkeypatch.setattr(fault, "entropy_bases", lambda: bases)

    def call_at(base, path, timeout):
        calls.append((base, path, timeout))
        barrier.wait()
        if base == "unavailable":
            raise SystemExit("not reachable") from urllib.error.URLError(ConnectionRefusedError())
        return {}

    monkeypatch.setattr(fault, "call_at", call_at)
    fault._reset_morning()
    assert sorted(calls) == sorted((base, "/fault/reset", 1.0) for base in bases)


def test_reset_morning_reports_http_errors_after_attempting_all_services(monkeypatch):
    bases = ["broken", "available"]
    barrier = threading.Barrier(len(bases), timeout=5)
    calls = []
    monkeypatch.setattr(fault, "entropy_bases", lambda: bases)

    def call_at(base, path, timeout):
        calls.append(base)
        barrier.wait()
        if base == "broken":
            error = urllib.error.HTTPError(base, 500, "server error", {}, None)
            raise SystemExit("reset failed") from error
        return {}

    monkeypatch.setattr(fault, "call_at", call_at)
    with pytest.raises(SystemExit, match="reset failed"):
        fault._reset_morning()
    assert sorted(calls) == sorted(bases)


@pytest.mark.parametrize("error", [SystemExit("unexpected exit"), ValueError("invalid response")])
def test_reset_morning_propagates_unexpected_errors(monkeypatch, error):
    monkeypatch.setattr(fault, "entropy_bases", lambda: ["service"])

    def call_at(*args, **kwargs):
        raise error

    monkeypatch.setattr(fault, "call_at", call_at)
    with pytest.raises(type(error), match=str(error)):
        fault._reset_morning()


def test_reset_morning_accepts_no_optional_services(monkeypatch):
    monkeypatch.setattr(fault, "entropy_bases", lambda: [])
    fault._reset_morning()


def test_all_module5_variant_chapters_use_a_60_minute_timeline():
    profiles = (
        (scenario.morning_tide_chapters, ["baseline", "tide-rise", "tide-peak", "tide-fall", "tide-recovery"]),
        (scenario.morning_spike_chapters, ["baseline", "warmup", "launch-spike", "herd", "decay", "recovery"]),
        (scenario.morning_mix_shift_chapters, ["baseline", "route-catalog", "route-latest", "route-checkout", "mix-recovery"]),
        (scenario.morning_saturation_chapters, ["baseline", "capacity-growth", "capacity-plateau", "partial-recovery", "drain-tail"]),
        (scenario.morning_error_storm_chapters, ["baseline", "auth-storm", "files-storm", "store-storm", "retry-tail", "storm-recovery"]),
    )
    for factory, names in profiles:
        chapters = factory()
        assert [chapter.name for chapter in chapters] == names
        assert sum(chapter.minutes for chapter in chapters) == 60
        assert chapters[0].role == "baseline"
        assert chapters[0].minutes == 10
        assert all(chapter.regime_hold for chapter in chapters)


def test_named_profile_duration_scale_is_applied():
    scaled = scenario._scaled_chapters(scenario.morning_tide_chapters(), 0.25)
    assert sum(chapter.minutes for chapter in scaled) == 15
    assert [chapter.name for chapter in scaled] == [
        "baseline",
        "tide-rise",
        "tide-peak",
        "tide-fall",
        "tide-recovery",
    ]
    spike = scenario._scaled_chapters(scenario.morning_spike_chapters(), 0.25)
    assert spike[2].pulses == (("poison", "0.03", 0.5, 2.0),)


def test_scheduled_scenario_waits_for_profile_start(tmp_path, monkeypatch):
    sleeps = []
    monkeypatch.setattr(scenario.time, "time", lambda: 100.0)
    monkeypatch.setattr(scenario.time, "sleep", sleeps.append)
    monkeypatch.setattr(scenario, "run_scenario", lambda **kwargs: {"run_id": "scheduled"})
    assert scenario.main(["--start-at-ms", "102000", "--runs-dir", str(tmp_path)]) == 0
    assert sleeps == [2.0]
    with pytest.raises(SystemExit, match="scheduled scenario start was missed"):
        scenario.main(["--start-at-ms", "98000", "--runs-dir", str(tmp_path)])


def test_module5_variant_runs_keep_entropy_armed_through_the_experimental_chapters(tmp_path, monkeypatch):
    monkeypatch.setattr(fault, "disarm_entropy", lambda: None)
    calls = []
    armed = []
    collected = []

    def set_fault(kind, value=None):
        calls.append((kind, value))
        return {}

    def arm(seed):
        armed.append(seed)

    def collect(manifest, _runs_dir):
        collected.append(manifest["run_id"])

    now, sleep = _clock(T0)
    manifest = scenario.run_scenario(
        baseline_min=10,
        fault_min=3,
        gap_min=3,
        runs_dir=tmp_path,
        sleep=sleep,
        now=now,
        set_fault=set_fault,
        profile="morning-saturation",
        entropy_seed=123,
        arm_entropy=arm,
        collect=collect,
    )

    events = [event for _stamp, event in manifest["events"]]
    assert armed == [123]
    assert collected == [manifest["run_id"]]
    assert manifest["profile"] == "morning-saturation"
    assert manifest["entropy"]["profile"] == "morning-saturation"
    assert manifest["entropy"]["load_script"] == "load-morning-saturation.js"
    assert manifest["entropy"]["armed_at"] is not None
    assert manifest["entropy"]["disarmed_at"] is not None
    assert manifest["scenario"]["baseline_end"] is not None
    assert ("pipeline", "on") in calls
    assert ("pipeline", "off") in calls
    armed_index = events.index("entropy seed=000000000000007b armed")
    pipeline_index = events.index("regime pipeline=on hold")
    assert pipeline_index < events.index("baseline start") < armed_index
    assert any(kind == "disk" and value is not None for kind, value in calls)
    assert any(kind == "deadlock" and value is not None for kind, value in calls)
    assert any(event == "entropy seed=000000000000007b armed" for event in events)
    assert any(event.startswith("regime traffic-profile=morning-saturation") for event in events)


@pytest.mark.parametrize("profile", [
    "morning-tide", "morning-spike", "morning-mix-shift",
    "morning-saturation", "morning-error-storm",
])
def test_module5_baseline_runs_with_the_pipeline_enabled(profile, tmp_path, monkeypatch):
    monkeypatch.setattr(fault, "disarm_entropy", lambda: None)
    now, advance = _clock(T0)
    pipeline = False
    baseline_states = []

    def set_fault(kind, value=None):
        nonlocal pipeline
        if kind == "pipeline":
            pipeline = value == "on"
        return {}

    def sleep(minutes, label):
        if label == "baseline":
            baseline_states.append(pipeline)
        advance(minutes, label)

    manifest = scenario.run_scenario(
        baseline_min=10, fault_min=3, gap_min=3, runs_dir=tmp_path,
        sleep=sleep, now=now, set_fault=set_fault, profile=profile,
        entropy_seed=1, arm_entropy=lambda _seed: None, collect=lambda *_args: None,
    )
    assert baseline_states == [True]
    assert manifest["chapters"][0]["regimes"] == {"pipeline": "on"}
    assert not pipeline


def test_module5_baseline_failure_turns_pipeline_off(tmp_path, monkeypatch):
    monkeypatch.setattr(fault, "disarm_entropy", lambda: None)
    calls = []

    def set_fault(kind, value=None):
        calls.append((kind, value))
        return {}

    def fail(_minutes, _label):
        raise RuntimeError("baseline failed")

    with pytest.raises(RuntimeError, match="baseline failed"):
        scenario.run_scenario(
            baseline_min=10, fault_min=3, gap_min=3, runs_dir=tmp_path,
            sleep=fail, now=lambda: T0, set_fault=set_fault, profile="morning-tide",
            entropy_seed=1, arm_entropy=lambda _seed: None, collect=lambda *_args: None,
        )
    assert ("pipeline", "on") in calls
    assert calls[-1] == ("pipeline", "off")
    assert runs.resolve_run("latest", tmp_path)["scenario"]["status"] == "error"


def test_module5_baseline_failure_still_stops_pipeline_if_fault_cleanup_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(fault, "disarm_entropy", lambda: None)
    calls = []

    def set_fault(kind, value=None):
        calls.append((kind, value))
        if kind == "worker_ack":
            raise RuntimeError("fault cleanup failed")
        return {}

    def fail(_minutes, _label):
        raise RuntimeError("baseline failed")

    with pytest.raises(RuntimeError, match="fault cleanup failed"):
        scenario.run_scenario(
            baseline_min=10, fault_min=3, gap_min=3, runs_dir=tmp_path,
            sleep=fail, now=lambda: T0, set_fault=set_fault, profile="morning-tide",
            entropy_seed=1, arm_entropy=lambda _seed: None, collect=lambda *_args: None,
        )
    assert calls[-1] == ("pipeline", "off")
    assert runs.resolve_run("latest", tmp_path)["scenario"]["status"] == "error"


def test_run_scenario_dispatches_all_module5_profiles(monkeypatch, tmp_path):
    seen = []

    def run_variant(**kwargs):
        seen.append(kwargs["profile"])
        return {"run_id": kwargs["profile"], "scenario": {}, "entropy": {}}

    monkeypatch.setattr(scenario, "_run_chaos_variant", run_variant)
    now, sleep = _clock(T0)
    profiles = (
        "morning-tide",
        "morning-spike",
        "morning-mix-shift",
        "morning-saturation",
        "morning-error-storm",
    )
    for profile in profiles:
        result = scenario.run_scenario(
            baseline_min=10,
            fault_min=3,
            gap_min=3,
            runs_dir=tmp_path / profile,
            sleep=sleep,
            now=now,
            set_fault=lambda *_args, **_kwargs: {},
            profile=profile,
            entropy_seed=1,
        )
        assert result["run_id"] == profile
    assert seen == list(profiles)


def test_disarm_entropy_only_calls_entropy_off(monkeypatch):
    calls = []
    monkeypatch.setattr(
        fault,
        "entropy_bases",
        lambda: ["catalog", "checkout", "store"],
    )

    def call_at(base, path, method="POST", timeout=5, **params):
        calls.append((base, path, params.get("on")))
        return {}

    monkeypatch.setattr(fault, "call_at", call_at)
    fault.disarm_entropy()
    assert calls == [
        ("catalog", "/fault/entropy", "false"),
        ("checkout", "/fault/entropy", "false"),
        ("store", "/fault/entropy", "false"),
    ]


def test_module5_load_scripts_exist_and_scenario_choices_are_complete():
    root = Path(__file__).resolve().parents[1]
    scripts = (
        "load-morning-tide.js",
        "load-morning-spike.js",
        "load-morning-mix-shift.js",
        "load-morning-saturation.js",
        "load-morning-error-storm.js",
    )
    for name in scripts:
        path = root / "load" / name
        assert path.is_file(), name
        text = path.read_text(encoding="utf-8")
        assert "constant-arrival-rate" in text
        assert "catalog" in text
        assert "checkout" in text

    source = (root / "src" / "sre_pca" / "scenario.py").read_text(encoding="utf-8")
    for profile in (
        "morning-tide",
        "morning-spike",
        "morning-mix-shift",
        "morning-saturation",
        "morning-error-storm",
    ):
        assert profile in source
