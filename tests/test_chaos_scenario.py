"""The morning-chaos profile arms once and does not paint a fault rectangle."""

from datetime import datetime, timedelta, timezone

import pytest

from sre_pca import fault, scenario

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
