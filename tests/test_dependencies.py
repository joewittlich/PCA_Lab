"""Module 2: chapter plans, fault calls, and the dependency feature set."""

from datetime import datetime, timedelta, timezone

import pandas as pd

from sre_pca import fault, prom, scenario

T0 = datetime(2026, 11, 27, 19, 0, tzinfo=timezone.utc)
NEW_KINDS = {"db_scan", "db_lock", "db_errors", "external_latency", "external_errors", "breaker"}


def _clock(start):
    state = {"t": start}

    def now():
        return state["t"]

    def sleep(minutes, _label):
        state["t"] = state["t"] + timedelta(minutes=minutes)

    return now, sleep


def test_dependency_profile_is_36_minutes_and_names_each_recovery(tmp_path):
    chapters = scenario.dependency_chapters()
    names = [chapter.name for chapter in chapters]
    assert names == [
        "baseline", "db-scan", "recovery-scan", "db-lock", "recovery-lock", "external", "recovery-external",
    ]
    assert len(names) == len(set(names))
    assert sum(chapter.minutes for chapter in chapters) == 36
    assert chapters[0].role == "baseline" and chapters[0].minutes == 10

    now, sleep = _clock(T0)
    calls = []

    def set_fault(kind, value=None):
        calls.append((kind, value))
        return {}

    manifest = scenario.run_scenario(
        baseline_min=10, fault_min=3, gap_min=3, runs_dir=tmp_path,
        sleep=sleep, now=now, set_fault=set_fault, profile="dependencies",
    )
    assert manifest["scenario"]["status"] == "done"
    assert manifest["scenario"]["baseline_end"] == "2026-11-27T19:10:00+00:00"
    assert manifest["scenario"]["end"] == "2026-11-27T19:36:00+00:00"
    assert [chapter["name"] for chapter in manifest["chapters"]] == names
    assert ("db_scan", "100000") in calls
    assert ("db_lock", "on") in calls
    assert ("external_latency", "400") in calls
    assert ("external_errors", "0.4") in calls
    assert {"breaker", "db_errors"}.isdisjoint({kind for kind, _value in calls})
    events = [event for _, event in manifest["events"]]
    assert "fault db_scan=100000 ON" in events
    assert "fault db_lock=on ON" in events
    assert events[-1] == "scenario done"


def test_dependency_long_profile_is_95_minutes_and_waves_before_the_breaker(tmp_path):
    chapters = scenario.dependency_long_chapters()
    names = [chapter.name for chapter in chapters]
    assert names == ["baseline", "retry-wave", "recovery-wave", "breaker", "tail"]
    assert len(names) == len(set(names))
    assert sum(chapter.minutes for chapter in chapters) == 95
    assert chapters[0].role == "baseline" and chapters[0].minutes == 20
    assert chapters[-1].role == "unlabeled" and chapters[-1].minutes == 15
    lesson1 = {"db-scan", "db-lock", "external", "recovery-scan", "recovery-lock", "recovery-external"}
    assert lesson1.isdisjoint(names)

    wave = chapters[1]
    assert wave.faults == (("retries", "2"), ("client_retries", "1"))
    assert wave.wave == ("db_errors", scenario.DB_WAVE_START, scenario.DB_WAVE_PEAK)
    assert "breaker" not in {kind for kind, _value in wave.faults}
    breaker = chapters[3]
    assert breaker.faults[0] == ("breaker", "on")
    assert ("db_errors", scenario.DB_WAVE_PEAK) in breaker.faults
    assert "retries" not in {kind for kind, _value in breaker.faults}
    assert "client_retries" not in {kind for kind, _value in breaker.faults}

    now, sleep = _clock(T0)
    calls = []

    def set_fault(kind, value=None):
        calls.append((kind, value))
        return {}

    manifest = scenario.run_scenario(
        baseline_min=10, fault_min=3, gap_min=3, runs_dir=tmp_path,
        sleep=sleep, now=now, set_fault=set_fault, profile="dependencies-long",
    )
    assert manifest["scenario"]["status"] == "done"
    assert manifest["scenario"]["baseline_end"] == "2026-11-27T19:20:00+00:00"
    assert manifest["scenario"]["end"] == "2026-11-27T20:35:00+00:00"
    by_name = {chapter["name"]: chapter for chapter in manifest["chapters"]}
    assert by_name["retry-wave"]["start"] == "2026-11-27T19:20:00+00:00"
    assert by_name["retry-wave"]["end"] == "2026-11-27T19:50:00+00:00"
    assert by_name["recovery-wave"]["end"] == "2026-11-27T20:00:00+00:00"
    assert by_name["breaker"]["start"] == "2026-11-27T20:00:00+00:00"
    assert by_name["breaker"]["end"] == "2026-11-27T20:20:00+00:00"
    assert by_name["tail"]["end"] == manifest["scenario"]["end"]
    assert manifest["plan"][1]["wave"] == ["db_errors", scenario.DB_WAVE_START, scenario.DB_WAVE_PEAK]
    assert "breaker" not in manifest["plan"][1]["faults"]
    assert manifest["plan"][3]["faults"]["breaker"] == "on"

    groups = []
    current = []
    for kind, value in calls:
        if kind == "reset":
            if current:
                groups.append(current)
                current = []
        else:
            current.append((kind, value))
    assert [kind for kind, _value in groups[0][:2]] == ["retries", "client_retries"]
    wave_values = [float(value) for kind, value in groups[0] if kind == "db_errors"]
    half_steps = round(15 * 60 / scenario.RAMP_STEP_S)
    assert len(wave_values) == half_steps * 2
    assert abs(wave_values[0] - float(scenario.DB_WAVE_START)) < 1e-9
    assert abs(wave_values[-1] - float(scenario.DB_WAVE_START)) < 1e-9
    assert abs(max(wave_values) - float(scenario.DB_WAVE_PEAK)) < 1e-9
    mid = len(wave_values) // 2
    assert wave_values[:mid] == sorted(wave_values[:mid])
    assert wave_values[mid:] == sorted(wave_values[mid:], reverse=True)
    assert "breaker" not in {kind for kind, _value in groups[0]}
    assert groups[1][0] == ("breaker", "on")
    assert ("db_errors", scenario.DB_WAVE_PEAK) in groups[1]
    assert len([kind for kind, _value in groups[1] if kind == "db_errors"]) == 1
    assert {"retries", "client_retries"}.isdisjoint({kind for kind, _value in groups[1]})

    events = manifest["events"]
    breaker_on = [stamp for stamp, event in events if event == "fault breaker=on ON"]
    breaker_start = [stamp for stamp, event in events if event == "chapter breaker start"]
    assert breaker_on == breaker_start
    assert not any(event.startswith("fault breaker") for _stamp, event in events if _stamp < breaker_start[0])


def test_module1_profiles_do_not_call_dependency_faults(tmp_path):
    for profile in ("default", "long"):
        calls = []
        now, sleep = _clock(T0)

        def set_fault(kind, value=None, sink=calls):
            sink.append(kind)
            return {}

        scenario.run_scenario(
            baseline_min=10, fault_min=3, gap_min=3, runs_dir=tmp_path / profile,
            sleep=sleep, now=now, set_fault=set_fault, profile=profile,
        )
        assert NEW_KINDS.isdisjoint(calls)


def test_dependency_faults_map_to_app_paths():
    assert fault.describe_fault("db_scan", "100000") == ("POST", "/fault/db-scan", {"rows": 100000.0})
    assert fault.describe_fault("db_lock", "off") == ("POST", "/fault/db-lock", {"on": "false"})
    assert fault.describe_fault("db_errors", "0.8") == ("POST", "/fault/db-errors", {"rate": 0.8})
    assert fault.describe_fault("external_latency", "400") == ("POST", "/fault/external-latency", {"ms": 400.0})
    assert fault.describe_fault("external_errors", "0.4") == ("POST", "/fault/external-errors", {"rate": 0.4})
    assert fault.describe_fault("breaker", "on") == ("POST", "/fault/breaker", {"on": "true"})


def test_features_default_is_the_eleven_descriptors():
    assert list(prom.FEATURE_SETS["app"]) == list(prom.DEFAULT_QUERIES)
    assert len(prom.DEFAULT_QUERIES) == 11
    dependency = list(prom.FEATURE_SETS["dependencies"])
    assert dependency[:11] == list(prom.DEFAULT_QUERIES)
    assert dependency[11:] == [
        "db_query_p95", "db_lock_wait", "db_pool_used_frac", "external_lat_p95", "external_error_ratio",
    ]
    assert 'job="db"' in prom.DEPENDENCY_QUERIES["db_query_p95"]
    assert 'job="demo-app"' in prom.DEPENDENCY_QUERIES["external_lat_p95"]
    pool = prom.DEPENDENCY_QUERIES["db_pool_used_frac"]
    assert pool.count('job="db"') == 2
    assert "max(db_pool_size" not in pool
    assert "or vector(0)" in prom.DEPENDENCY_QUERIES["external_error_ratio"]


def test_empty_prometheus_series_keeps_a_utc_index():
    empty = prom._to_series([], "db_pool_used_frac")
    assert isinstance(empty.index, pd.DatetimeIndex)
    assert str(empty.index.tz) == "UTC"
    filled = prom._to_series([{"metric": {}, "values": [[1_700_000_000, "1"]]}], "db_query_p95")
    frame = pd.DataFrame({"db_query_p95": filled, "db_pool_used_frac": empty})
    assert isinstance(frame.index, pd.DatetimeIndex)
