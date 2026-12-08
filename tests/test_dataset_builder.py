import argparse
import json
from pathlib import Path

import pytest

from sre_pca import dataset_builder, prom, runs


def test_job_catalog_covers_all_profiles_and_modules():
    assert set(dataset_builder.PRESETS) == {
        "smoke",
        "couple-hours",
        "module-1",
        "module-2",
        "module-3",
        "module-4",
        "module-5",
        "all",
    }
    assert len(dataset_builder.JOBS) >= 16
    for name, job in dataset_builder.JOBS.items():
        assert job.name == name
        assert job.load_duration
        assert job.load_script.startswith("/scripts/")
        assert job.analyses


def test_module3_day_batch_runs_app_analysis_for_both_batch_chapters(tmp_path, monkeypatch):
    commands = []
    monkeypatch.setattr(dataset_builder, "run_command", lambda command, **kwargs: commands.append(command))

    report_dirs = dataset_builder.run_analysis(
        tmp_path, dataset_builder.JOBS["module3-day-batch"], tmp_path
    )

    assert report_dirs == [str(tmp_path / "app")]
    assert len(commands) == 1
    command = commands[0]
    assert command[command.index("--features") + 1] == "app"
    assert command[command.index("--train-chapters") + 1] == "batch-1,batch-2"


def test_presets_select_expected_jobs():
    smoke = dataset_builder.preset_jobs("smoke")
    assert [job.name for job in smoke] == ["module1-smoke"]

    couple = dataset_builder.preset_jobs("couple-hours")
    assert [job.name for job in couple] == [
        "module1-smoke",
        "module1-default",
        "module2-short",
        "module3-day",
        "module5-saturation",
    ]

    assert len(dataset_builder.preset_jobs("all")) == len(dataset_builder.JOBS)


def test_unknown_profile_is_rejected():
    with pytest.raises(ValueError, match="unknown dataset job"):
        dataset_builder.preset_jobs("smoke", "module1-smoke,not-a-job")


def test_duplicate_profile_is_rejected():
    with pytest.raises(ValueError, match="duplicate dataset job"):
        dataset_builder.preset_jobs("smoke", "module1-smoke,module1-smoke")


def test_compressed_baseline_and_job_steps_are_checked():
    args = argparse.Namespace(duration_scale=0.25, step=None, skip_analysis=False)
    smoke = dataset_builder.configured_job(dataset_builder.JOBS["module1-smoke"], args)
    saturation = dataset_builder.configured_job(dataset_builder.JOBS["module5-saturation"], args)
    assert smoke.step == "5s"
    assert saturation.step == "5s"
    args.step = "15s"
    with pytest.raises(ValueError, match="at least 20 samples"):
        dataset_builder.configured_job(dataset_builder.JOBS["module5-saturation"], args)
    args.duration_scale = 2
    extended = dataset_builder.configured_job(dataset_builder.JOBS["module5-saturation"], args)
    assert runs.parse_duration(extended.load_duration).total_seconds() > 120 * 60


def test_load_and_scenario_receive_same_profile_clock(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(dataset_builder, "run_command", lambda command, **kwargs: seen.append((command, kwargs)))
    args = argparse.Namespace(duration_scale=0.25, step=None, skip_analysis=False)
    job = dataset_builder.configured_job(dataset_builder.JOBS["module5-saturation"], args)
    dataset_builder.start_load(tmp_path, job, 20, start_at_ms=123456)
    dataset_builder.run_scenario(tmp_path, job, None, runs_dir=tmp_path, start_at_ms=123456)
    assert seen[0][1]["env"]["LOAD_PROFILE_START_MS"] == "123456"
    assert seen[0][1]["env"]["LOAD_PROFILE_SCALE"] == "0.25"
    assert seen[1][0][seen[1][0].index("--start-at-ms") + 1] == "123456"


def test_begin_load_resolves_relative_runs_against_repository_root(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    caller = tmp_path / "elsewhere"
    root.mkdir()
    caller.mkdir()
    monkeypatch.chdir(caller)
    manifest = dataset_builder.begin_load(root, dataset_builder.JOBS["module1-smoke"], 20, runs_dir=Path("custom"))
    assert (root / "custom" / f"{manifest['run_id']}.json").is_file()
    assert not (caller / "custom").exists()


@pytest.mark.parametrize("state", [
    {"Running": False, "Status": "exited", "ExitCode": 1},
    {"Running": False, "Status": "exited", "ExitCode": 0},
])
def test_load_check_rejects_exited_container(tmp_path, monkeypatch, state):
    results = iter([
        argparse.Namespace(stdout="container-id\n"),
        argparse.Namespace(stdout=json.dumps(state)),
    ])
    monkeypatch.setattr(dataset_builder, "run_command", lambda *args, **kwargs: next(results))
    with pytest.raises(RuntimeError, match="load generator is not running"):
        dataset_builder.check_load_running(tmp_path, "core")


def test_load_check_rejects_missing_container(tmp_path, monkeypatch):
    monkeypatch.setattr(
        dataset_builder, "run_command", lambda *args, **kwargs: argparse.Namespace(stdout="")
    )
    with pytest.raises(RuntimeError, match="container is missing"):
        dataset_builder.check_load_running(tmp_path, "core")


def test_preflight_does_not_require_a_running_prometheus(monkeypatch, tmp_path):
    monkeypatch.setattr(dataset_builder.shutil, "which", lambda name: name)
    monkeypatch.setattr(
        dataset_builder.subprocess, "run", lambda *args, **kwargs: argparse.Namespace(returncode=0)
    )
    monkeypatch.setattr(
        dataset_builder.requests, "get", lambda *args, **kwargs: pytest.fail("preflight queried Prometheus")
    )
    assert dataset_builder.preflight(tmp_path) == []


def test_compose_files_match_stack():
    assert dataset_builder.compose_files("core") == ["-f", "docker-compose.yml"]
    assert dataset_builder.compose_files("dependencies") == [
        "-f",
        "docker-compose.yml",
        "-f",
        "docker-compose.dependencies.yml",
    ]
    assert dataset_builder.compose_files("morning") == [
        "-f",
        "docker-compose.yml",
        "-f",
        "docker-compose.morning.yml",
    ]
    with pytest.raises(ValueError, match="unknown stack"):
        dataset_builder.compose_files("other")


def test_ledger_round_trip(tmp_path):
    jobs = dataset_builder.preset_jobs("smoke")
    args = argparse.Namespace(
        stop_on_error=True,
        duration_scale=1.0,
        rps=20,
    )
    ledger = dataset_builder.new_ledger("20261202T170000Z", "smoke", jobs, args)
    ledger.jobs[0].status = "done"
    ledger.jobs[0].run_id = "20261202T170100Z"
    ledger.jobs[0].report_dirs = ["reports/dataset-batches/test/module1-smoke/app"]
    path = tmp_path / "ledger.json"
    dataset_builder.write_ledger(path, ledger)

    loaded = dataset_builder.load_ledger(path)
    assert loaded.batch_id == "20261202T170000Z"
    assert loaded.jobs[0].status == "done"
    assert loaded.jobs[0].run_id == "20261202T170100Z"
    assert json.loads(path.read_text(encoding="utf-8"))["jobs"][0]["module"] == "module1"


def test_parallel_resume_preserves_collector_and_ports(tmp_path, monkeypatch):
    jobs = dataset_builder.preset_jobs("module-5")[:2]
    args = argparse.Namespace(
        stop_on_error=False,
        duration_scale=0.25,
        rps=10,
        parallel=2,
        collector_mode="remote-write",
        central_url="http://localhost:9199",
        central_port=9199,
        base_port=12000,
    )
    ledger = dataset_builder.new_ledger("batch1", "module-5", jobs, args)
    path = tmp_path / "batch1.json"
    dataset_builder.write_ledger(path, ledger)

    monkeypatch.setattr(dataset_builder, "resolve_resume", lambda _root, _resume: path)
    monkeypatch.setattr(dataset_builder, "run_parallel_batch", lambda *_args, **_kwargs: 0)
    monkeypatch.setattr(dataset_builder, "preflight", lambda *_args, **_kwargs: [])
    assert dataset_builder.main([
        "--resume",
        "latest",
        "--skip-preflight",
    ]) == 0
    reopened = dataset_builder.load_ledger(path)
    assert reopened.parallel == 2
    assert reopened.collector_mode == "remote-write"
    assert reopened.central_port == 9199
    assert reopened.base_port == 12000


def test_resume_preserves_single_worker_isolation_and_old_batch_error(tmp_path, capsys):
    args = argparse.Namespace(stop_on_error=True, duration_scale=1.0, rps=20, isolated=True)
    ledger = dataset_builder.new_ledger("batch", "smoke", dataset_builder.preset_jobs("smoke"), args)
    ledger.jobs.append(dataset_builder.BatchJobEntry(
        name="__batch__", module="batch", profile="batch", stack="core", status="error", error="failed"
    ))
    path = tmp_path / "batch.json"
    dataset_builder.write_ledger(path, ledger)
    assert dataset_builder.main(["--resume", str(path), "--dry-run"]) == 0
    assert "Execution mode: isolated" in capsys.readouterr().out


def test_legacy_isolated_ledger_is_inferred_from_its_project(tmp_path, capsys):
    args = argparse.Namespace(stop_on_error=False, duration_scale=1.0, rps=20)
    ledger = dataset_builder.new_ledger("batch", "smoke", dataset_builder.preset_jobs("smoke"), args)
    ledger.jobs[0].project = "batch-module1-smoke"
    data = ledger.to_dict()
    data.pop("isolated")
    path = tmp_path / "legacy.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert dataset_builder.main(["--resume", str(path), "--dry-run"]) == 0
    assert "Execution mode: isolated" in capsys.readouterr().out


def test_dry_run_covers_couple_hours_and_exits_zero(capsys):
    code = dataset_builder.main([
        "--preset",
        "couple-hours",
        "--dry-run",
        "--rps",
        "20",
    ])
    captured = capsys.readouterr().out
    assert code == 0
    assert "module1-smoke" in captured
    assert "module5-saturation" in captured
    assert "Estimated scenario time:" in captured


def test_explicit_full_duration_is_not_replaced_by_preset_default(capsys):
    assert dataset_builder.main(["--preset", "couple-hours", "--duration-scale", "1", "--dry-run"]) == 0
    assert "module5-saturation: stack=morning profile=morning-saturation load=90m rps=20 scenario~60.0m" in (
        capsys.readouterr().out
    )


def test_sequential_batch_records_load_and_honors_paths_and_url(tmp_path, monkeypatch):
    observed = {}
    monkeypatch.setattr(dataset_builder, "stack_up", lambda *args: None)
    monkeypatch.setattr(dataset_builder, "stack_down", lambda *args: None)
    monkeypatch.setattr(
        dataset_builder, "wait_for_prometheus",
        lambda _root, **kwargs: observed.update(ready_url=kwargs["url"]),
    )
    monkeypatch.setattr(
        dataset_builder, "begin_load",
        lambda _root, job, rps, context=None, runs_dir=None: runs.begin_load(job.load_duration, rps, runs_dir),
    )
    monkeypatch.setattr(dataset_builder, "start_load", lambda *args, **kwargs: None)
    monkeypatch.setattr(dataset_builder, "check_load_running", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        dataset_builder, "run_scenario",
        lambda _root, _job, seed, runs_dir, **kwargs: runs.begin_scenario(runs_dir),
    )
    monkeypatch.setattr(
        dataset_builder, "stop_load",
        lambda _root, _stack, runs_dir=None: runs.finish_load(runs_dir),
    )
    monkeypatch.setattr(
        dataset_builder, "run_analysis",
        lambda _root, job, _reports, **kwargs: observed.update(step=job.step, **kwargs) or [],
    )
    monkeypatch.setattr(dataset_builder.time, "sleep", lambda _: None)
    run_root = tmp_path / "custom-runs"
    url = "http://localhost:19191"
    assert dataset_builder.main([
        "--preset", "smoke", "--batch-id", "test", "--reports-dir", str(tmp_path),
        "--runs-dir", str(run_root), "--prom-url", url, "--warmup", "0", "--skip-preflight",
    ]) == 0
    manifest = runs.resolve_run("latest", run_root)
    assert manifest["load"]["rps"] == 20
    assert manifest["load"]["actual_end"]
    assert manifest["scenario"]["start"]
    assert observed == {"ready_url": url, "step": "5s", "runs_dir": run_root, "prom_url": url}
    assert dataset_builder.load_ledger(tmp_path / "test.json").jobs[0].manifest == str(run_root / f"{manifest['run_id']}.json")


def test_stopped_sequential_batch_can_resume(tmp_path, monkeypatch):
    monkeypatch.setattr(dataset_builder, "stack_up", lambda *args: None)
    monkeypatch.setattr(dataset_builder, "stack_down", lambda *args: None)
    monkeypatch.setattr(dataset_builder, "wait_for_prometheus", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        dataset_builder, "begin_load",
        lambda _root, job, rps, context=None, runs_dir=None: runs.begin_load(job.load_duration, rps, runs_dir),
    )
    monkeypatch.setattr(dataset_builder, "start_load", lambda *args, **kwargs: None)
    monkeypatch.setattr(dataset_builder, "check_load_running", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        dataset_builder, "stop_load", lambda _root, _stack, runs_dir=None: runs.finish_load(runs_dir),
    )
    monkeypatch.setattr(dataset_builder.time, "sleep", lambda _: None)
    attempts = []

    def run_scenario(_root, _job, seed, runs_dir, **kwargs):
        attempts.append(1)
        if len(attempts) == 1:
            raise RuntimeError("scenario failed")
        runs.begin_scenario(runs_dir)

    monkeypatch.setattr(dataset_builder, "run_scenario", run_scenario)
    ledger_path = tmp_path / "batch.json"
    assert dataset_builder.main([
        "--preset", "smoke", "--batch-id", "batch", "--reports-dir", str(tmp_path),
        "--runs-dir", str(tmp_path / "runs"), "--warmup", "0", "--skip-preflight",
        "--skip-analysis", "--stop-on-error",
    ]) == 1
    failed = dataset_builder.load_ledger(ledger_path)
    assert failed.status == "error"
    assert [entry.name for entry in failed.jobs] == ["module1-smoke"]
    assert dataset_builder.main([
        "--resume", str(ledger_path), "--warmup", "0", "--skip-preflight", "--skip-analysis",
    ]) == 0
    assert dataset_builder.load_ledger(ledger_path).jobs[0].status == "done"


def test_sequential_batch_retries_readiness_after_startup_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(dataset_builder, "stack_up", lambda *args: None)
    monkeypatch.setattr(dataset_builder, "stack_down", lambda *args: None)
    waits = []

    def wait(*args, **kwargs):
        waits.append(1)
        if len(waits) == 1:
            raise RuntimeError("Prometheus not ready")

    monkeypatch.setattr(dataset_builder, "wait_for_prometheus", wait)
    monkeypatch.setattr(
        dataset_builder, "begin_load",
        lambda _root, job, rps, context=None, runs_dir=None: runs.begin_load(job.load_duration, rps, runs_dir),
    )
    monkeypatch.setattr(dataset_builder, "start_load", lambda *args, **kwargs: None)
    monkeypatch.setattr(dataset_builder, "check_load_running", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        dataset_builder, "run_scenario",
        lambda _root, _job, seed, runs_dir, **kwargs: runs.begin_scenario(runs_dir),
    )
    monkeypatch.setattr(
        dataset_builder, "stop_load", lambda _root, _stack, runs_dir=None: runs.finish_load(runs_dir),
    )
    monkeypatch.setattr(dataset_builder.time, "sleep", lambda _: None)
    assert dataset_builder.main([
        "--profile", "module1-smoke,module1-default", "--batch-id", "batch",
        "--reports-dir", str(tmp_path), "--runs-dir", str(tmp_path / "runs"),
        "--warmup", "0", "--skip-preflight", "--skip-analysis",
    ]) == 1
    saved = dataset_builder.load_ledger(tmp_path / "batch.json")
    assert len(waits) == 2
    assert [entry.status for entry in saved.jobs] == ["error", "done"]


def test_stop_load_attempts_all_cleanup_steps_and_reports_failures(tmp_path, monkeypatch):
    calls = []

    def run(command, **_kwargs):
        calls.append(command)
        if len(calls) in (1, 2):
            raise dataset_builder.subprocess.CalledProcessError(1, command)

    monkeypatch.setattr(dataset_builder, "run_command", run)
    with pytest.raises(RuntimeError, match="load cleanup failed"):
        dataset_builder.stop_load(tmp_path, "core", runs_dir=tmp_path)
    assert len(calls) == 3
    assert "load-end" in calls[-1]


@pytest.mark.parametrize("isolated", [False, True])
def test_batch_runs_analysis_with_job_specs(tmp_path, monkeypatch, isolated):
    commands = []
    monkeypatch.setattr(dataset_builder, "stack_up", lambda *args: None)
    monkeypatch.setattr(dataset_builder, "stack_down", lambda *args: None)
    monkeypatch.setattr(dataset_builder, "wait_for_prometheus", lambda *args, **kwargs: None)
    monkeypatch.setattr(dataset_builder, "start_load", lambda *args, **kwargs: None)
    monkeypatch.setattr(dataset_builder, "check_load_running", lambda *args, **kwargs: None)
    monkeypatch.setattr(dataset_builder, "stop_load", lambda *args, **kwargs: None)
    monkeypatch.setattr(dataset_builder, "run_scenario", lambda *args, **kwargs: None)
    monkeypatch.setattr(dataset_builder, "write_source_config", lambda *args: None)
    monkeypatch.setattr(dataset_builder.time, "sleep", lambda _: None)
    monkeypatch.setattr(dataset_builder, "run_command", lambda command, **kwargs: commands.append(command))

    def begin_load(_root, job, rps, context=None, runs_dir=None):
        target = context.runs_dir if context else runs_dir
        target.mkdir(parents=True, exist_ok=True)
        return runs.begin_load(
            job.load_duration, rps, target, run_id=context.run_label if context else None
        )

    monkeypatch.setattr(dataset_builder, "begin_load", begin_load)
    monkeypatch.setattr(
        dataset_builder,
        "resolve_latest_run",
        lambda _root, runs_dir=None: runs.resolve_run("latest", runs_dir),
    )
    initial_args = argparse.Namespace(stop_on_error=False, duration_scale=0.25, rps=20)
    ledger = dataset_builder.new_ledger(
        "test-batch", "module-5", dataset_builder.preset_jobs("module-5", "module5-saturation"), initial_args
    )
    ledger.jobs[0].status = "error"
    ledger.jobs[0].error = "AttributeError: previous failure"
    ledger.jobs[0].finished_at = "2026-12-07T22:27:14+00:00"
    path = tmp_path / "test-batch.json"
    dataset_builder.write_ledger(path, ledger)
    args = [
        "--resume", str(path), "--skip-preflight", "--warmup", "0", "--runs-dir", str(tmp_path / "runs"),
    ]
    if isolated:
        args.append("--isolated")
    assert dataset_builder.main(args) == 0
    ledger = dataset_builder.load_ledger(path)
    assert ledger.status == "done"
    assert ledger.jobs[0].status == "done"
    assert ledger.jobs[0].error is None
    assert len(ledger.jobs[0].report_dirs) == 2
    analyses = [command for command in commands if "sre_pca.cli" in command]
    assert len(analyses) == 2
    assert [command[command.index("--features") + 1] for command in analyses] == ["morning-user", "morning"]
    assert all("--compare-refit" in command for command in analyses)


def test_parallel_stop_on_error_finalizes_ledger(tmp_path, monkeypatch):
    args = argparse.Namespace(
        stop_on_error=True, duration_scale=1.0, rps=20, parallel=1,
        collector_mode="none", base_port=11000, keep_stack=False,
    )
    jobs = dataset_builder.preset_jobs("smoke")
    ledger = dataset_builder.new_ledger("failed-batch", "smoke", jobs, args)
    path = tmp_path / "failed-batch.json"

    def fail_job(_root, _ledger, _path, entry, _context, _args, _lock):
        entry.status = "error"
        entry.error = "RuntimeError: simulated failure"
        raise RuntimeError("simulated failure")

    monkeypatch.setattr(dataset_builder, "run_job_isolated", fail_job)
    with pytest.raises(RuntimeError, match="simulated failure"):
        dataset_builder.run_parallel_batch(tmp_path, path, ledger, jobs, args)
    saved = dataset_builder.load_ledger(path)
    assert saved.status == "error"
    assert saved.jobs[0].error == "RuntimeError: simulated failure"


def test_isolated_cleanup_failure_marks_job_and_batch_failed(tmp_path, monkeypatch):
    args = argparse.Namespace(
        stop_on_error=False, duration_scale=1.0, rps=20, parallel=1, collector_mode="none",
        central_url="http://localhost:9099", base_port=11000, keep_stack=False, step=None,
        skip_analysis=True, warmup=0, runs_dir=None,
    )
    jobs = dataset_builder.preset_jobs("smoke")
    ledger = dataset_builder.new_ledger("batch", "smoke", jobs, args)
    path = tmp_path / "batch.json"
    monkeypatch.setattr(dataset_builder, "write_source_config", lambda *args: None)
    monkeypatch.setattr(dataset_builder, "stack_up", lambda *args: None)
    monkeypatch.setattr(dataset_builder, "wait_for_prometheus", lambda *args, **kwargs: None)
    monkeypatch.setattr(dataset_builder, "start_load", lambda *args, **kwargs: None)
    monkeypatch.setattr(dataset_builder, "check_load_running", lambda *args, **kwargs: None)
    monkeypatch.setattr(dataset_builder, "stop_load", lambda *args: None)
    monkeypatch.setattr(dataset_builder, "run_scenario", lambda *args, **kwargs: None)
    monkeypatch.setattr(dataset_builder, "stack_down", lambda *args: (_ for _ in ()).throw(RuntimeError("down failed")))
    monkeypatch.setattr(
        dataset_builder, "begin_load",
        lambda _root, job, rps, context: runs.begin_load(
            job.load_duration, rps, context.runs_dir, run_id=context.run_label
        ),
    )
    assert dataset_builder.run_parallel_batch(tmp_path, path, ledger, jobs, args) == 1
    saved = dataset_builder.load_ledger(path)
    assert saved.status == "partial"
    assert saved.jobs[0].status == "error"
    assert "down failed" in saved.jobs[0].error


def test_parallel_collector_start_failure_finalizes_ledger(tmp_path, monkeypatch):
    args = argparse.Namespace(
        stop_on_error=True, duration_scale=1.0, rps=20, parallel=1,
        collector_mode="remote-write", base_port=11000, keep_stack=False,
    )
    jobs = dataset_builder.preset_jobs("smoke")
    ledger = dataset_builder.new_ledger("failed-batch", "smoke", jobs, args)
    path = tmp_path / "failed-batch.json"

    def fail_start(*_args):
        raise RuntimeError("collector failed")

    monkeypatch.setattr(dataset_builder, "start_central_collector", fail_start)
    monkeypatch.setattr(dataset_builder, "check_collector_available", lambda *_args: None)
    stopped = []
    monkeypatch.setattr(dataset_builder, "stop_central_collector", lambda _root, project: stopped.append(project))
    with pytest.raises(RuntimeError, match="collector failed"):
        dataset_builder.run_parallel_batch(tmp_path, path, ledger, jobs, args)
    saved = dataset_builder.load_ledger(path)
    assert saved.status == "error"
    assert saved.error == "RuntimeError: collector failed"
    assert saved.jobs[0].status == "pending"
    assert stopped == [saved.collector_project]
    assert stopped[0].startswith("sre-pca-central-")


def test_existing_batch_collector_is_not_stopped(tmp_path, monkeypatch):
    args = argparse.Namespace(
        stop_on_error=True, duration_scale=1.0, rps=20, parallel=1,
        collector_mode="remote-write", base_port=11000, keep_stack=False,
    )
    jobs = dataset_builder.preset_jobs("smoke")
    ledger = dataset_builder.new_ledger("batch", "smoke", jobs, args)
    ledger.collector_project = "sre-pca-central-existing"
    monkeypatch.setattr(
        dataset_builder, "run_command", lambda *args, **kwargs: argparse.Namespace(stdout="existing-container")
    )
    stopped = []
    monkeypatch.setattr(dataset_builder, "stop_central_collector", lambda *args: stopped.append(args))
    with pytest.raises(RuntimeError, match="already exists"):
        dataset_builder.run_parallel_batch(tmp_path, tmp_path / "batch.json", ledger, jobs, args)
    assert stopped == []


def test_collector_project_and_container_are_batch_specific(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(
        dataset_builder, "run_command",
        lambda command, **kwargs: calls.append((command, kwargs)),
    )
    monkeypatch.setattr(dataset_builder, "wait_for_prometheus", lambda *args, **kwargs: None)
    args = argparse.Namespace(collector_mode="remote-write", central_port=9099, central_url="http://localhost:9099")
    project = "sre-pca-central-batch-one"
    dataset_builder.start_central_collector(tmp_path, tmp_path / "config", [], args, project)
    dataset_builder.stop_central_collector(tmp_path, project)
    assert all(call[0][call[0].index("-p") + 1] == project for call in calls)
    assert all(call[1]["env"]["CENTRAL_PROMETHEUS_NAME"] == f"{project}-prometheus" for call in calls)


def test_resume_reuses_recorded_collector_project(tmp_path, monkeypatch):
    args = argparse.Namespace(
        stop_on_error=False, duration_scale=1.0, rps=20, parallel=1,
        collector_mode="remote-write", base_port=11000, keep_stack=False,
    )
    jobs = dataset_builder.preset_jobs("smoke")
    ledger = dataset_builder.new_ledger("batch", "smoke", jobs, args)
    ledger.collector_project = "sre-pca-central-original"
    ledger.jobs[0].status = "done"
    calls = []
    monkeypatch.setattr(dataset_builder, "check_collector_available", lambda _root, project: calls.append(project))
    monkeypatch.setattr(dataset_builder, "start_central_collector", lambda *_args: None)
    monkeypatch.setattr(dataset_builder, "stop_central_collector", lambda _root, project: calls.append(project))
    path = tmp_path / "moved-ledger.json"
    assert dataset_builder.run_parallel_batch(tmp_path, path, ledger, jobs, args) == 0
    assert calls == ["sre-pca-central-original", "sre-pca-central-original"]
    assert dataset_builder.load_ledger(path).collector_project == "sre-pca-central-original"


@pytest.mark.parametrize("isolated", [False, True])
@pytest.mark.parametrize("failed_check", [1, 2])
def test_batch_marks_exited_load_as_failed(tmp_path, monkeypatch, isolated, failed_check):
    monkeypatch.setattr(dataset_builder, "stack_up", lambda *args: None)
    monkeypatch.setattr(dataset_builder, "stack_down", lambda *args: None)
    monkeypatch.setattr(dataset_builder, "wait_for_prometheus", lambda *args, **kwargs: None)
    monkeypatch.setattr(dataset_builder, "write_source_config", lambda *args: None)
    monkeypatch.setattr(dataset_builder, "start_load", lambda *args, **kwargs: None)
    monkeypatch.setattr(dataset_builder, "stop_load", lambda *args, **kwargs: None)
    monkeypatch.setattr(dataset_builder.time, "sleep", lambda _: None)
    checks = []

    def check(*args):
        checks.append(1)
        if len(checks) == failed_check:
            raise RuntimeError("load generator exited")

    def begin(_root, job, rps, context=None, runs_dir=None):
        target = context.runs_dir if context else runs_dir
        return runs.begin_load(job.load_duration, rps, target, run_id=context.run_label if context else None)

    monkeypatch.setattr(dataset_builder, "check_load_running", check)
    monkeypatch.setattr(dataset_builder, "begin_load", begin)
    monkeypatch.setattr(dataset_builder, "run_scenario", lambda *args, **kwargs: None)
    options = [
        "--preset", "smoke", "--batch-id", "batch", "--reports-dir", str(tmp_path),
        "--runs-dir", str(tmp_path / "runs"), "--warmup", "0", "--skip-preflight", "--skip-analysis",
    ]
    if isolated:
        options.append("--isolated")
    assert dataset_builder.main(options) == 1
    saved = dataset_builder.load_ledger(tmp_path / "batch.json")
    assert saved.jobs[0].status == "error"
    assert "load generator exited" in saved.jobs[0].error


def test_isolated_context_allocates_unique_ports_and_run_ids(tmp_path):
    jobs = dataset_builder.preset_jobs("module-5")[:2]
    contexts = [
        dataset_builder.make_run_context("batch1", job, index, tmp_path, 11000, tmp_path / "reports")
        for index, job in enumerate(jobs)
    ]
    assert contexts[0].project != contexts[1].project
    assert contexts[0].run_label != contexts[1].run_label
    assert contexts[0].ports["PROMETHEUS_PORT"] != contexts[1].ports["PROMETHEUS_PORT"]
    assert contexts[0].runs_dir != contexts[1].runs_dir
    assert contexts[0].service_environment()["PROM_URL"].endswith(
        str(contexts[0].ports["PROMETHEUS_PORT"])
    )
    runs_dir = contexts[0].runs_dir
    manifest = runs.begin_load(
        "40m",
        "20",
        runs_dir,
        now=runs.parse_time("2026-12-03T02:00:00Z"),
        run_id=contexts[0].run_label,
    )
    assert manifest["run_id"] == contexts[0].run_label
    assert (runs_dir / f"{contexts[0].run_label}.json").is_file()

def test_isolated_context_ids_remain_unique_across_two_batches(tmp_path):
    job = dataset_builder.preset_jobs("module-5")[0]
    first = dataset_builder.make_run_context("batch-a", job, 0, tmp_path, 11000, tmp_path / "reports")
    second = dataset_builder.make_run_context("batch-b", job, 0, tmp_path, 11000, tmp_path / "reports")
    assert first.run_label != second.run_label
    assert first.project != second.project


def test_source_prometheus_config_adds_labels_and_remote_write(tmp_path):
    config = dataset_builder.source_prometheus_config(
        "morning",
        "batch-module5-saturation",
        module="module5",
        profile="morning-saturation",
        collector_mode="remote-write",
        central_url="http://host.docker.internal:9099",
        root=Path(__file__).resolve().parents[1],
    )
    assert 'run_id: "batch-module5-saturation"' in config
    assert 'lab_scenario: "morning-saturation"' in config
    assert "remote_write:" in config
    assert "host.docker.internal:9099/api/v1/write" in config
    assert 'job_name: catalog' in config


def test_central_federation_config_targets_each_source():
    jobs = dataset_builder.preset_jobs("module-5")[:2]
    contexts = [
        dataset_builder.make_run_context("batch1", job, index, Path.cwd(), 11000, Path("reports"))
        for index, job in enumerate(jobs)
    ]
    config = dataset_builder.central_prometheus_config(contexts, federate=True)
    assert config.count("    honor_labels: true") == len(contexts)
    for context in contexts:
        assert context.run_label in config
        assert str(context.ports["PROMETHEUS_PORT"]) in config

    remote_config = dataset_builder.central_prometheus_config(contexts, federate=False)
    assert "federate-" not in remote_config


def test_prom_queries_can_filter_central_data_by_run_label():
    app = prom.queries_for("app", "batch-module5-saturation")
    assert 'run_id="batch-module5-saturation"' in app["req_rate"]
    assert 'run_id="batch-module5-saturation"' in app["node_load1"]
    assert 'run_id="batch-module5-saturation"' in prom.with_run_label(
        prom.FAULT_QUERY,
        "batch-module5-saturation",
    )
