"""Module 3: quiet and busy traffic, then a repeated job."""

from datetime import datetime, timedelta, timezone

import pytest

from sre_pca import cli, fault, scenario

T0 = datetime(2026, 11, 27, 19, 0, tzinfo=timezone.utc)
REGIME_KINDS = {"arrival", "batch"}
DEPENDENCY_KINDS = {"db_scan", "db_lock", "db_errors", "external_latency", "external_errors", "breaker"}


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


def test_day_profile_is_70_minutes_and_the_first_regime_ends_the_baseline(tmp_path):
    chapters = scenario.day_chapters()
    names = [chapter.name for chapter in chapters]
    assert names == ["quiet", "busy", "quiet-2", "busy-2", "close"]
    assert sum(chapter.minutes for chapter in chapters) == 70
    assert chapters[0].role == "baseline" and chapters[0].minutes == 15
    assert chapters[1].regimes == (("arrival", "4"),)
    assert chapters[1].faults == ()
    assert chapters[2].role == "recovery" and chapters[2].regimes == ()

    manifest, calls = _run(tmp_path, "day")
    assert manifest["scenario"]["status"] == "done"
    assert manifest["scenario"]["baseline_end"] == "2026-11-27T19:15:00+00:00"
    assert manifest["scenario"]["end"] == "2026-11-27T20:10:00+00:00"
    assert [chapter["name"] for chapter in manifest["chapters"]] == names
    events = [event for _stamp, event in manifest["events"]]
    assert not any(event.startswith("fault ") for event in events)
    regime_on = [event for event in events if event.startswith("regime ") and event.endswith(" ON")]
    assert regime_on == ["regime arrival=4 ON", "regime arrival=4 ON"]
    assert ("arrival", "4") in calls
    assert REGIME_KINDS.intersection({kind for kind, _value in calls}) == {"arrival"}
    assert DEPENDENCY_KINDS.isdisjoint({kind for kind, _value in calls})


def test_day_batch_profile_trains_on_healthy_jobs_and_faults_only_the_ill_one(tmp_path):
    chapters = scenario.day_batch_chapters()
    names = [chapter.name for chapter in chapters]
    assert names == [
        "quiet", "busy", "after-busy", "batch-1", "between-1", "batch-2", "between-2", "batch-bad", "tail",
    ]
    assert sum(chapter.minutes for chapter in chapters) == 100
    by_plan = {chapter.name: chapter for chapter in chapters}
    assert by_plan["batch-1"].regimes == (("batch", "on"),) and by_plan["batch-1"].faults == ()
    assert by_plan["batch-2"].regimes == (("batch", "on"),) and by_plan["batch-2"].faults == ()
    assert by_plan["after-busy"].role == "recovery" and by_plan["after-busy"].regimes == ()
    assert by_plan["between-1"].role == "recovery" and by_plan["between-1"].regimes == ()
    assert by_plan["between-2"].role == "recovery" and by_plan["between-2"].regimes == ()
    assert by_plan["batch-bad"].regimes == (("batch", "on"),)
    assert by_plan["batch-bad"].faults == (("errors", "0.2"),)
    assert by_plan["tail"].role == "unlabeled"

    manifest, calls = _run(tmp_path, "day-batch")
    assert manifest["scenario"]["baseline_end"] == "2026-11-27T19:15:00+00:00"
    assert manifest["scenario"]["end"] == "2026-11-27T20:40:00+00:00"
    stored = {chapter["name"]: chapter for chapter in manifest["chapters"]}
    assert stored["batch-1"]["regimes"] == {"batch": "on"}
    assert stored["batch-1"]["faults"] == {}
    assert stored["batch-bad"]["faults"] == {"errors": "0.2"}
    assert ("batch", "on") in calls
    assert ("errors", "0.2") in calls
    assert ("arrival", "4") in calls
    events = manifest["events"]
    bad_start = [stamp for stamp, event in events if event == "chapter batch-bad start"]
    errors_on = [stamp for stamp, event in events if event == "fault errors=0.2 ON"]
    assert errors_on == bad_start
    assert not any(event.startswith("fault ") for _stamp, event in events if _stamp < bad_start[0])
    assert DEPENDENCY_KINDS.isdisjoint({kind for kind, _value in calls})


def test_earlier_profiles_do_not_call_regimes(tmp_path):
    for profile in ("default", "long", "dependencies", "dependencies-long"):
        _manifest, calls = _run(tmp_path / profile, profile)
        assert REGIME_KINDS.isdisjoint({kind for kind, _value in calls})


def test_regime_kinds_map_to_app_paths():
    assert fault.describe_fault("arrival", "4") == ("POST", "/fault/arrival", {"scale": 4.0})
    assert fault.describe_fault("batch", "on") == ("POST", "/fault/batch", {"on": "true"})
    assert fault.describe_fault("batch", "off") == ("POST", "/fault/batch", {"on": "false"})
    assert fault.describe_fault("reset") == ("POST", "/fault/reset", {})
    with pytest.raises(SystemExit, match="unknown fault 'nope'"):
        fault.describe_fault("nope")


def test_train_chapters_requires_a_run():
    with pytest.raises(SystemExit, match="requires --run"):
        cli.main(["--train-chapters", "batch-1", "--source", "synthetic"])


def test_split_names_accepts_a_powershell_space():
    assert cli.split_names("batch-1,batch-2") == ["batch-1", "batch-2"]
    assert cli.split_names("batch-1 batch-2") == ["batch-1", "batch-2"]
    assert cli.split_names(None) == []
    assert cli.split_names("") == []


def test_format_contributors_ranks_by_flagged_samples():
    text = cli.format_contributors([
        {"name": "app_cpu", "flagged_samples": 3},
        {"name": "req_rate", "flagged_samples": 37},
    ])
    assert text == "req_rate 37 -> app_cpu 3"
    assert cli.format_contributors([]) == "-"


def test_training_chapter_lines_skip_the_gap():
    manifest = {"chapters": [
        {"name": "batch-1", "start": "2026-11-30T04:43:35+00:00", "end": "2026-11-30T04:53:35+00:00"},
        {"name": "between-1", "start": "2026-11-30T04:53:35+00:00", "end": "2026-11-30T05:03:35+00:00"},
        {"name": "batch-2", "start": "2026-11-30T05:03:35+00:00", "end": "2026-11-30T05:13:35+00:00"},
    ]}
    lines = cli.training_chapter_lines(manifest, ["batch-1", "batch-2"])
    assert [line.split(":")[0].strip() for line in lines] == ["batch-1", "batch-2"]
    assert "between-1" not in " ".join(lines)
