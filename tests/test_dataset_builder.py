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


@pytest.mark.parametrize("isolated", [False, True])
def test_batch_runs_analysis_with_job_specs(tmp_path, monkeypatch, isolated):
    commands = []
    monkeypatch.setattr(dataset_builder, "stack_up", lambda *args: None)
    monkeypatch.setattr(dataset_builder, "stack_down", lambda *args: None)
    monkeypatch.setattr(dataset_builder, "wait_for_prometheus", lambda *args, **kwargs: None)
    monkeypatch.setattr(dataset_builder, "start_load", lambda *args: None)
    monkeypatch.setattr(dataset_builder, "stop_load", lambda *args: None)
    monkeypatch.setattr(dataset_builder, "run_scenario", lambda *args, **kwargs: None)
    monkeypatch.setattr(dataset_builder, "write_source_config", lambda *args: None)
    monkeypatch.setattr(dataset_builder.time, "sleep", lambda _: None)
    monkeypatch.setattr(dataset_builder, "run_command", lambda command, **kwargs: commands.append(command))

    def begin_load(_root, job, rps, context):
        context.runs_dir.mkdir(parents=True, exist_ok=True)
        return runs.begin_load(job.load_duration, rps, context.runs_dir, run_id=context.run_label)

    monkeypatch.setattr(dataset_builder, "begin_load", begin_load)
    monkeypatch.setattr(
        dataset_builder,
        "resolve_latest_run",
        lambda _root, runs_dir=None: runs.resolve_run("latest", runs_dir) if runs_dir else {"run_id": "test-run"},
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
        "--resume", str(path), "--skip-preflight", "--warmup", "0",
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
    with pytest.raises(RuntimeError, match="collector failed"):
        dataset_builder.run_parallel_batch(tmp_path, path, ledger, jobs, args)
    saved = dataset_builder.load_ledger(path)
    assert saved.status == "error"
    assert saved.jobs[0].status == "pending"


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
