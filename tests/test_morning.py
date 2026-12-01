"""Module 4: the morning pipeline. Offline chapter plans only."""

from datetime import datetime, timedelta, timezone

from sre_pca import fault, prom, scenario

T0 = datetime(2026, 11, 27, 19, 0, tzinfo=timezone.utc)
MORNING_KINDS = {
    "pipeline", "worker_ack", "poison", "queue_throttle", "deadlock", "disk",
    "files_errors", "files_throttle", "auth_refresh",
}
EARLIER = ("default", "long", "dependencies", "dependencies-long", "day", "day-batch")


def _clock(start):
    state = {"t": start}

    def now():
        return state["t"]

    def sleep(minutes, _label):
        state["t"] = state["t"] + timedelta(minutes=minutes)

    return now, sleep


def _run(tmp_path, profile):
    calls = []

    def set_fault(kind, value=None):
        calls.append((kind, value))
        return {}

    now, sleep = _clock(T0)
    manifest = scenario.run_scenario(
        baseline_min=10, fault_min=3, gap_min=3, runs_dir=tmp_path,
        sleep=sleep, now=now, set_fault=set_fault, profile=profile,
    )
    return manifest, calls


def _on_stamps(manifest):
    return [
        stamp for stamp, event in manifest["events"]
        if (event.startswith("fault ") or event.startswith("regime ")) and event.endswith(" ON")
    ]


def test_morning_profile_is_the_job_then_a_stuck_consumer(tmp_path):
    chapters = scenario.morning_chapters()
    names = [chapter.name for chapter in chapters]
    assert names == ["quiet", "batch", "stuck", "tail"]
    assert sum(chapter.minutes for chapter in chapters) == 45
    assert chapters[0].role == "baseline" and chapters[0].regimes == ()
    assert chapters[1].role == "regime"
    assert chapters[1].regimes == (("pipeline", "on"),) and chapters[1].faults == ()
    assert chapters[2].faults == (("worker_ack", "off"),)
    assert chapters[2].regimes == (("pipeline", "on"),)
    assert chapters[3].role == "unlabeled" and chapters[3].regimes == ()

    manifest, calls = _run(tmp_path, "morning")
    assert manifest["scenario"]["status"] == "done"
    assert manifest["scenario"]["baseline_end"] == "2026-11-27T19:15:00+00:00"
    assert manifest["scenario"]["end"] == "2026-11-27T19:45:00+00:00"
    kinds = {kind for kind, _value in calls}
    assert "pipeline" in kinds and "worker_ack" in kinds
    assert "batch" not in kinds
    events = [event for _stamp, event in manifest["events"]]
    assert "regime pipeline=on ON" in events
    assert "fault worker_ack=off ON" in events
    assert not any(event.startswith("fault pipeline") for event in events)


def test_morning_hops_keeps_the_pipeline_inside_the_baseline(tmp_path):
    chapters = scenario.morning_hops_chapters()
    names = [chapter.name for chapter in chapters]
    assert names == ["morning", "deadlock", "after-deadlock", "files", "after-files", "auth", "tail"]
    assert sum(chapter.minutes for chapter in chapters) == 55
    assert chapters[0].regime_hold is True
    assert chapters[0].regimes == (("pipeline", "on"),)
    by_name = {chapter.name: chapter for chapter in chapters}
    assert by_name["deadlock"].faults == (("deadlock", "0.25"),)
    assert by_name["files"].faults == (("files_errors", "1"),)
    assert by_name["auth"].faults == (("auth_refresh", "on"),)
    assert by_name["after-deadlock"].role == "recovery"
    assert by_name["tail"].regimes == (("pipeline", "on"),)

    manifest, calls = _run(tmp_path, "morning-hops")
    assert manifest["scenario"]["baseline_end"] == "2026-11-27T19:15:00+00:00"
    assert manifest["scenario"]["end"] == "2026-11-27T19:55:00+00:00"
    assert _on_stamps(manifest)[0] == "2026-11-27T19:15:00+00:00"
    assert any(event == "regime pipeline=on hold" for _stamp, event in manifest["events"])
    assert ("pipeline", "on") in calls
    assert ("batch", "on") not in calls
    assert ("deadlock", "0.25") in calls
    assert ("files_errors", "1") in calls
    assert ("auth_refresh", "on") in calls


def test_morning_open_is_one_window_with_a_short_auth_pulse(tmp_path):
    chapters = scenario.morning_open_chapters()
    assert [chapter.name for chapter in chapters] == ["morning", "open", "tail"]
    assert sum(chapter.minutes for chapter in chapters) == 70
    opened = chapters[1]
    assert opened.role == "fault"
    assert opened.minutes == 40
    assert "auth_refresh" not in {kind for kind, _value in opened.faults}
    assert opened.pulses == (("auth_refresh", "on", 18.0, 20.0),)
    assert {kind for kind, _value in opened.faults} == {"queue_throttle", "poison", "deadlock", "disk"}

    manifest, calls = _run(tmp_path, "morning-open")
    assert manifest["scenario"]["baseline_end"] == "2026-11-27T19:15:00+00:00"
    assert manifest["scenario"]["end"] == "2026-11-27T20:10:00+00:00"
    auth_on = [stamp for stamp, event in manifest["events"] if event == "fault auth_refresh=on ON"]
    auth_off = [stamp for stamp, event in manifest["events"] if event == "fault auth_refresh=off"]
    assert auth_on == ["2026-11-27T19:33:00+00:00"]
    assert auth_off == ["2026-11-27T19:35:00+00:00"]
    assert ("auth_refresh", "on") in calls
    assert ("auth_refresh", "off") in calls


def test_earlier_profiles_do_not_call_morning_kinds(tmp_path):
    for profile in EARLIER:
        _manifest, calls = _run(tmp_path / profile, profile)
        assert MORNING_KINDS.isdisjoint({kind for kind, _value in calls})


def test_morning_kinds_map_to_their_own_services():
    assert fault.describe_fault("batch", "on") == ("POST", "/fault/batch", {"on": "true"})
    assert fault.describe_fault("pipeline", "on") == ("POST", "/fault/run", {"on": "true"})
    assert fault.describe_fault("pipeline", "off") == ("POST", "/fault/run", {"on": "false"})
    assert fault.describe_fault("worker_ack", "off") == ("POST", "/fault/ack", {"on": "false"})
    assert fault.describe_fault("poison", "0.02") == ("POST", "/fault/poison", {"rate": 0.02})
    assert fault.describe_fault("queue_throttle", "0.08") == ("POST", "/fault/throttle", {"rate": 0.08})
    assert fault.describe_fault("deadlock", "0.25") == ("POST", "/fault/deadlock", {"rate": 0.25})
    assert fault.describe_fault("disk", "0.25") == ("POST", "/fault/disk", {"used": 0.25})
    assert fault.describe_fault("files_errors", "1") == ("POST", "/fault/errors", {"rate": 1.0})
    assert fault.describe_fault("files_throttle", "0.2") == ("POST", "/fault/throttle", {"rate": 0.2})
    assert fault.describe_fault("auth_refresh", "on") == ("POST", "/fault/refresh", {"on": "true"})
    assert fault.target_for("batch") is None
    assert fault.target_for("latency") is None
    assert fault.target_for("pipeline").endswith(":8022")
    assert fault.target_for("queue_throttle").endswith(":8021")
    assert fault.target_for("files_throttle").endswith(":8025")
    assert fault.target_for("worker_ack") == fault.target_for("poison")
    assert fault.target_for("deadlock") == fault.target_for("disk")


def test_morning_feature_sets_do_not_replace_the_original_eleven():
    assert list(prom.FEATURE_SETS["app"]) == list(prom.DEFAULT_QUERIES)
    assert list(prom.FEATURE_SETS["dependencies"])[11:] == [
        "db_query_p95", "db_lock_wait", "db_pool_used_frac", "external_lat_p95", "external_error_ratio",
    ]
    user = list(prom.MORNING_USER_QUERIES)
    assert user == [
        "user_req_rate", "user_5xx_ratio", "user_404_ratio", "user_429_ratio", "user_401_ratio",
        "user_lat_p95", "user_inflight", "catalog_cpu", "checkout_cpu",
    ]
    hops = [
        "queue_depth", "dlq_rate", "batch_cpu", "store_lock_wait", "store_pool_wait",
        "store_disk_used_frac", "sync_error_ratio", "sync_lat_p95", "auth_refresh_failures",
    ]
    assert list(prom.FEATURE_SETS["morning-user"]) == user
    assert list(prom.FEATURE_SETS["morning"]) == user + hops
    assert 'job=~"catalog|checkout"' in prom.MORNING_USER_QUERIES["user_req_rate"]
    assert "avg_over_time" in prom.MORNING_USER_QUERIES["user_inflight"]
    assert 'job="queue"' in prom.MORNING_HOP_QUERIES["queue_depth"]
    assert 'job="batch"' in prom.MORNING_HOP_QUERIES["batch_cpu"]
    assert 'job="store"' in prom.MORNING_HOP_QUERIES["store_lock_wait"]
    assert 'op="upsert"' in prom.MORNING_HOP_QUERIES["sync_error_ratio"]
    assert 'result="fail"' in prom.MORNING_HOP_QUERIES["auth_refresh_failures"]
    assert "demo-app" not in prom.MORNING_USER_QUERIES["user_req_rate"]
