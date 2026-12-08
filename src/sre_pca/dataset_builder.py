"""Build replayable dataset sets by running one or more lab scenarios."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path

import requests

from . import runs

STACK_CORE = "core"
STACK_DEPENDENCIES = "dependencies"
STACK_MORNING = "morning"


@dataclass(frozen=True)
class AnalysisSpec:
    features: str
    extra_args: tuple[str, ...] = ()


@dataclass(frozen=True)
class DatasetJob:
    name: str
    module: str
    stack: str
    profile: str
    load_script: str
    load_duration: str
    rps: int = 20
    duration_scale: float = 1.0
    scenario_extra: tuple[str, ...] = ()
    step: str = "15s"
    analyses: tuple[AnalysisSpec, ...] = ()
    entropy: bool = False
    archetype_train_chapters: str | None = None


@dataclass(frozen=True)
class RunContext:
    project: str
    run_label: str
    stack: str
    base_port: int
    ports: dict[str, int]
    runs_dir: Path
    config_dir: Path
    reports_dir: Path

    @property
    def prometheus_url(self) -> str:
        return f"http://localhost:{self.ports['PROMETHEUS_PORT']}"

    def environment(self) -> dict[str, str]:
        env = dict(os.environ)
        env["COMPOSE_PROJECT_NAME"] = self.project
        env["CONTAINER_PREFIX"] = f"{self.project}-"
        env["PARALLEL_CONFIG_DIR"] = str(self.config_dir)
        env.update({name: str(port) for name, port in self.ports.items()})
        return env

    def service_environment(self) -> dict[str, str]:
        env = self.environment()
        env.update({
            "PROM_URL": self.prometheus_url,
            "APP_URL": f"http://localhost:{self.ports['APP_PORT']}",
            "BATCH_URL": f"http://localhost:{self.ports['BATCH_PORT']}",
            "WORKER_URL": f"http://localhost:{self.ports['WORKER_PORT']}",
            "QUEUE_URL": f"http://localhost:{self.ports['QUEUE_PORT']}",
            "STORE_URL": f"http://localhost:{self.ports['STORE_PORT']}",
            "SYNC_URL": f"http://localhost:{self.ports['SYNC_PORT']}",
            "AUTH_URL": f"http://localhost:{self.ports['AUTH_PORT']}",
            "CATALOG_URL": f"http://localhost:{self.ports['CATALOG_PORT']}",
            "CHECKOUT_URL": f"http://localhost:{self.ports['CHECKOUT_PORT']}",
            "FILES_URL": f"http://localhost:{self.ports['FILES_PORT']}",
        })
        return env


def _analysis(features: str, *extra_args: str) -> AnalysisSpec:
    return AnalysisSpec(features=features, extra_args=tuple(extra_args))


JOBS: dict[str, DatasetJob] = {
    "module1-smoke": DatasetJob(
        name="module1-smoke",
        module="module1",
        stack=STACK_CORE,
        profile="default",
        load_script="/scripts/load.js",
        load_duration="6m",
        scenario_extra=("--baseline-min", "3", "--fault-min", "0.4", "--gap-min", "0.2666667"),
        step="5s",
        analyses=(_analysis("app"),),
    ),
    "module1-default": DatasetJob(
        name="module1-default",
        module="module1",
        stack=STACK_CORE,
        profile="default",
        load_script="/scripts/load.js",
        load_duration="40m",
        analyses=(_analysis("app"),),
    ),
    "module1-long": DatasetJob(
        name="module1-long",
        module="module1",
        stack=STACK_CORE,
        profile="long",
        load_script="/scripts/load.js",
        load_duration="210m",
        analyses=(_analysis("app"),),
    ),
    "module2-short": DatasetJob(
        name="module2-short",
        module="module2",
        stack=STACK_DEPENDENCIES,
        profile="dependencies",
        load_script="/scripts/load.js",
        load_duration="50m",
        analyses=(_analysis("app"), _analysis("dependencies")),
    ),
    "module2-long": DatasetJob(
        name="module2-long",
        module="module2",
        stack=STACK_DEPENDENCIES,
        profile="dependencies-long",
        load_script="/scripts/load.js",
        load_duration="150m",
        analyses=(_analysis("app"), _analysis("dependencies")),
    ),
    "module3-day": DatasetJob(
        name="module3-day",
        module="module3",
        stack=STACK_CORE,
        profile="day",
        load_script="/scripts/load-day.js",
        load_duration="100m",
        analyses=(_analysis("app"),),
    ),
    "module3-day-batch": DatasetJob(
        name="module3-day-batch",
        module="module3",
        stack=STACK_CORE,
        profile="day-batch",
        load_script="/scripts/load-day.js",
        load_duration="150m",
        analyses=(_analysis("app", "--train-chapters", "batch-1,batch-2"),),
    ),
    "module4-job": DatasetJob(
        name="module4-job",
        module="module4",
        stack=STACK_MORNING,
        profile="morning",
        load_script="/scripts/load-morning.js",
        load_duration="70m",
        analyses=(
            _analysis("morning-user"),
            _analysis("morning", "--train-chapters", "batch"),
        ),
    ),
    "module4-hops": DatasetJob(
        name="module4-hops",
        module="module4",
        stack=STACK_MORNING,
        profile="morning-hops",
        load_script="/scripts/load-morning.js",
        load_duration="80m",
        analyses=(_analysis("morning-user"), _analysis("morning")),
    ),
    "module4-open": DatasetJob(
        name="module4-open",
        module="module4",
        stack=STACK_MORNING,
        profile="morning-open",
        load_script="/scripts/load-morning.js",
        load_duration="100m",
        analyses=(_analysis("morning-user"), _analysis("morning")),
    ),
    "module4-chaos": DatasetJob(
        name="module4-chaos",
        module="module4",
        stack=STACK_MORNING,
        profile="morning-chaos",
        load_script="/scripts/load-morning.js",
        load_duration="90m",
        analyses=(_analysis("morning-user"), _analysis("morning")),
        entropy=True,
    ),
}

VARIANT_SPECS = (
    ("module5-tide", "morning-tide", "/scripts/load-morning-tide.js"),
    ("module5-spike", "morning-spike", "/scripts/load-morning-spike.js"),
    ("module5-mix-shift", "morning-mix-shift", "/scripts/load-morning-mix-shift.js"),
    ("module5-saturation", "morning-saturation", "/scripts/load-morning-saturation.js"),
    ("module5-error-storm", "morning-error-storm", "/scripts/load-morning-error-storm.js"),
)

for name, profile, load_script in VARIANT_SPECS:
    JOBS[name] = DatasetJob(
        name=name,
        module="module5",
        stack=STACK_MORNING,
        profile=profile,
        load_script=load_script,
        load_duration="90m",
        analyses=(
            _analysis("morning-user", "--train-chapters", "baseline", "--compare-refit"),
            _analysis("morning", "--train-chapters", "baseline", "--compare-refit"),
        ),
        entropy=True,
        archetype_train_chapters="baseline",
    )


PRESETS: dict[str, tuple[str, ...]] = {
    "smoke": ("module1-smoke",),
    "couple-hours": (
        "module1-smoke",
        "module1-default",
        "module2-short",
        "module3-day",
        "module5-saturation",
    ),
    "module-1": ("module1-smoke", "module1-default", "module1-long"),
    "module-2": ("module2-short", "module2-long"),
    "module-3": ("module3-day", "module3-day-batch"),
    "module-4": (
        "module4-job",
        "module4-hops",
        "module4-open",
        "module4-chaos",
    ),
    "module-5": tuple(name for name, _profile, _script in VARIANT_SPECS),
    "all": tuple(JOBS),
}

PORT_NAMES = (
    "APP_PORT",
    "PROMETHEUS_PORT",
    "GRAFANA_PORT",
    "OTLP_GRPC_PORT",
    "OTLP_HTTP_PORT",
    "OTEL_METRICS_PORT",
    "NODE_EXPORTER_PORT",
    "DB_PORT",
    "EXTERNAL_PORT",
    "AUTH_PORT",
    "QUEUE_PORT",
    "BATCH_PORT",
    "STORE_PORT",
    "WORKER_PORT",
    "FILES_PORT",
    "SYNC_PORT",
    "CATALOG_PORT",
    "CHECKOUT_PORT",
)


def make_run_context(
    batch_id: str,
    job: DatasetJob,
    index: int,
    root: Path,
    base_port: int,
    reports_dir: Path,
    runs_root: Path | None = None,
) -> RunContext:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    slug = f"{batch_id}-{job.name}-{stamp}-{index}".replace("_", "-").lower()
    base = base_port + index * 100
    ports = {name: base + offset for offset, name in enumerate(PORT_NAMES)}
    runs_dir = (runs_root or reports_dir) / batch_id / job.name / "runs"
    config_dir = reports_dir / batch_id / job.name / "prometheus"
    return RunContext(
        project=slug,
        run_label=slug,
        stack=job.stack,
        base_port=base,
        ports=ports,
        runs_dir=runs_dir,
        config_dir=config_dir,
        reports_dir=reports_dir / batch_id / job.name,
    )


def prometheus_config_name(stack: str) -> str:
    return {
        STACK_CORE: "prometheus.yml",
        STACK_DEPENDENCIES: "prometheus.dependencies.yml",
        STACK_MORNING: "prometheus.morning.yml",
    }[stack]


def source_prometheus_config(
    stack: str,
    run_label: str,
    *,
    module: str,
    profile: str,
    collector_mode: str,
    central_url: str,
    root: Path,
) -> str:
    source = (root / "config" / "prometheus" / prometheus_config_name(stack)).read_text(encoding="utf-8")
    marker = "  evaluation_interval: 5s\n"
    labels = (
        "  external_labels:\n"
        f'    run_id: "{run_label}"\n'
        f'    lab_module: "{module}"\n'
        f'    lab_scenario: "{profile}"\n'
        f'    lab_stack: "{stack}"\n'
    )
    if marker not in source:
        raise ValueError(f"unexpected Prometheus config for {stack}")
    source = source.replace(marker, marker + labels, 1)
    if collector_mode == "remote-write":
        source += (
            "\nremote_write:\n"
            f'  - url: "{central_url.rstrip("/")}/api/v1/write"\n'
        )
    elif collector_mode not in {"none", "federation"}:
        raise ValueError(f"unknown collector mode {collector_mode!r}")
    return source


def central_prometheus_config(
    contexts: list[RunContext],
    *,
    federate: bool = True,
) -> str:
    lines = [
        "global:",
        "  scrape_interval: 15s",
        "  evaluation_interval: 15s",
        "",
        "scrape_configs:",
        "  - job_name: prometheus-central",
        "    static_configs:",
        '      - targets: ["localhost:9090"]',
    ]
    if federate:
        for context in contexts:
            lines += [
                f"  - job_name: federate-{context.run_label}",
                "    honor_labels: true",
                '    metrics_path: "/federate"',
                "    params:",
                '      "match[]": [\'{__name__=~".+"}\']',
                "    static_configs:",
                f'      - targets: ["host.docker.internal:{context.ports["PROMETHEUS_PORT"]}"]',
            ]
    return "\n".join(lines) + "\n"


@dataclass
class BatchJobEntry:
    name: str
    module: str
    profile: str
    stack: str
    status: str = "pending"
    run_id: str | None = None
    manifest: str | None = None
    report_dirs: list[str] = field(default_factory=list)
    started_at: str | None = None
    finished_at: str | None = None
    error: str | None = None
    project: str | None = None
    run_label: str | None = None
    prometheus_port: int | None = None
    prometheus_url: str | None = None


@dataclass
class BatchLedger:
    batch_id: str
    preset: str
    created_at: str
    updated_at: str
    status: str
    stop_on_error: bool
    duration_scale: float
    rps: int | None
    parallel: int = 1
    collector_mode: str = "none"
    collector_project: str | None = None
    central_url: str | None = None
    central_port: int = 9099
    base_port: int = 11000
    isolated: bool | None = None
    runs_dir: str | None = None
    prom_url: str | None = None
    step: str | None = None
    error: str | None = None
    jobs: list[BatchJobEntry] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def split_profiles(value: str | None) -> list[str]:
    if not value:
        return []
    names = []
    for item in value.replace(",", " ").split():
        if item in JOBS:
            if item in names:
                raise ValueError(f"duplicate dataset job {item!r}")
            names.append(item)
        else:
            raise ValueError(f"unknown dataset job {item!r}; choose: {', '.join(JOBS)}")
    return names


def preset_jobs(preset: str, profiles: str | None = None) -> list[DatasetJob]:
    if profiles:
        names = split_profiles(profiles)
    elif preset not in PRESETS:
        raise ValueError(f"unknown preset {preset!r}; choose: {', '.join(PRESETS)}")
    else:
        names = list(PRESETS[preset])
    return [JOBS[name] for name in names]


def compose_files(stack: str) -> list[str]:
    files = ["-f", "docker-compose.yml"]
    if stack == STACK_DEPENDENCIES:
        files += ["-f", "docker-compose.dependencies.yml"]
    elif stack == STACK_MORNING:
        files += ["-f", "docker-compose.morning.yml"]
    elif stack != STACK_CORE:
        raise ValueError(f"unknown stack {stack!r}")
    return files


def compose_args(
    root: Path,
    stack: str,
    *args: str,
    context: RunContext | None = None,
) -> list[str]:
    del root
    files = compose_files(stack)
    prefix: list[str] = ["docker", "compose"]
    if context is not None:
        prefix += ["-p", context.project, *files, "-f", "docker-compose.isolated.yml"]
    else:
        prefix += files
    return [*prefix, *args]


def run_command(
    command: list[str],
    *,
    cwd: Path,
    env: dict[str, str] | None = None,
    capture: bool = False,
) -> subprocess.CompletedProcess:
    return subprocess.run(
        command,
        cwd=cwd,
        env=env,
        check=True,
        text=True,
        capture_output=capture,
    )


def preflight(root: Path, prom_url: str = "http://localhost:9090") -> list[str]:
    del prom_url
    problems = []
    if shutil.which("docker") is None:
        problems.append("docker executable not found")
    elif subprocess.run(
        ["docker", "info"],
        check=False,
        capture_output=True,
        text=True,
    ).returncode != 0:
        problems.append("Docker engine is not running")
    if shutil.which("uv") is None and not (root / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")).is_file():
        problems.append("uv or a .venv Python interpreter not found")
    return problems


def stack_up(root: Path, stack: str, context: RunContext | None = None) -> None:
    run_command(
        compose_args(root, stack, "up", "-d", "--build", context=context),
        cwd=root,
        env=context.environment() if context else None,
    )


def stack_down(root: Path, stack: str, context: RunContext | None = None) -> None:
    run_command(
        compose_args(root, stack, "down", "--remove-orphans", context=context),
        cwd=root,
        env=context.environment() if context else None,
    )


def begin_load(
    root: Path, job: DatasetJob, rps: int, context: RunContext | None = None,
    runs_dir: Path | None = None,
) -> dict:
    runs_dir = context.runs_dir if context else (runs_dir or runs.RUNS_DIR)
    if not runs_dir.is_absolute():
        runs_dir = root / runs_dir
    env = context.service_environment() if context else None
    command = [
            sys.executable,
            "-m",
            "sre_pca.runs",
            "--runs-dir",
            str(runs_dir),
            "load-start",
            "--duration",
            job.load_duration,
            "--rps",
            str(rps),
        ]
    if context is not None:
        command += ["--run-id", context.run_label]
    run_command(
        command,
        cwd=root,
        env=env,
    )
    return runs.resolve_run("latest", runs_dir)


def start_load(
    root: Path, job: DatasetJob, rps: int, context: RunContext | None = None,
    start_at_ms: int | None = None,
) -> None:
    env = context.environment() if context else dict(os.environ)
    env["LOAD_DURATION"] = job.load_duration
    env["LOAD_RPS"] = str(rps)
    env["LOAD_SCRIPT"] = job.load_script
    if start_at_ms is not None:
        env["LOAD_PROFILE_START_MS"] = str(start_at_ms)
        env["LOAD_PROFILE_SCALE"] = str(job.duration_scale)
    run_command(
        compose_args(root, job.stack, "--profile", "load", "up", "-d", "k6", context=context),
        cwd=root,
        env=env,
    )


def check_load_running(root: Path, stack: str, context: RunContext | None = None) -> None:
    env = context.environment() if context else None
    result = run_command(
        compose_args(root, stack, "--profile", "load", "ps", "--all", "--quiet", "k6", context=context),
        cwd=root,
        env=env,
        capture=True,
    )
    container_id = result.stdout.strip()
    if not container_id:
        raise RuntimeError("load generator container is missing")
    result = run_command(
        ["docker", "inspect", "--format", "{{json .State}}", container_id],
        cwd=root,
        env=env,
        capture=True,
    )
    state = json.loads(result.stdout)
    if not state["Running"]:
        raise RuntimeError(
            f"load generator is not running (status: {state['Status']}, exit code: {state['ExitCode']})"
        )


def stop_load(
    root: Path, stack: str, context: RunContext | None = None, runs_dir: Path | None = None,
) -> None:
    env = context.environment() if context else None
    errors = []
    try:
        run_command(compose_args(root, stack, "--profile", "load", "stop", "k6", context=context), cwd=root, env=env)
    except (subprocess.CalledProcessError, OSError) as exc:
        errors.append(str(exc))
    try:
        run_command(compose_args(root, stack, "--profile", "load", "rm", "-f", "k6", context=context), cwd=root, env=env)
    except (subprocess.CalledProcessError, OSError) as exc:
        errors.append(str(exc))
    try:
        load_end = [
            sys.executable,
            "-m",
            "sre_pca.runs",
        ]
        if context is not None or runs_dir is not None:
            load_end += ["--runs-dir", str(context.runs_dir if context else runs_dir)]
        load_end += ["load-end"]
        if context is not None:
            load_end += ["--run-id", context.run_label]
        run_command(
            load_end,
            cwd=root,
            env=context.service_environment() if context else None,
        )
    except (subprocess.CalledProcessError, OSError) as exc:
        errors.append(str(exc))
    if errors:
        raise RuntimeError("load cleanup failed: " + "; ".join(errors))


def wait_for_prometheus(root: Path, timeout: float = 90.0, url: str = "http://localhost:9090") -> None:
    del root
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            response = requests.get(f"{url.rstrip('/')}/-/ready", timeout=2)
            if response.status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(2)
    raise RuntimeError("Prometheus did not become ready")


def run_scenario(
    root: Path, job: DatasetJob, seed: int | None, context: RunContext | None = None,
    runs_dir: Path | None = None,
    start_at_ms: int | None = None,
) -> None:
    command = [
        sys.executable,
        "-m",
        "sre_pca.scenario",
        "--profile",
        job.profile,
        "--runs-dir",
        str(context.runs_dir if context else (runs_dir or runs.RUNS_DIR)),
        "--duration-scale",
        str(job.duration_scale),
    ]
    if seed is not None:
        command += ["--seed", str(seed)]
    if start_at_ms is not None:
        command += ["--start-at-ms", str(start_at_ms)]
    command += list(job.scenario_extra)
    run_command(command, cwd=root, env=context.service_environment() if context else None)


def resolve_latest_run(root: Path, runs_dir: Path | None = None) -> dict:
    del root
    return runs.resolve_run("latest", runs_dir or runs.RUNS_DIR)


def run_analysis(
    root: Path,
    job: DatasetJob,
    report_root: Path,
    context: RunContext | None = None,
    runs_dir: Path | None = None,
    prom_url: str = "http://localhost:9090",
) -> list[str]:
    dirs = []
    runs_dir = context.runs_dir if context else (runs_dir or runs.RUNS_DIR)
    env = context.service_environment() if context else None
    analyses = list(job.analyses)
    for index, analysis in enumerate(analyses, start=1):
        name = f"{analysis.features}-{index}" if len(analyses) > 1 else analysis.features
        report_dir = report_root / name
        dirs.append(str(report_dir))
        run_command(
            [
                sys.executable,
                "-m",
                "sre_pca.cli",
                "--source",
                "prometheus",
                "--run",
                "latest",
                "--runs-dir",
                str(runs_dir),
                "--prom-url",
                context.prometheus_url if context else prom_url,
                "--step",
                job.step,
                "--features",
                analysis.features,
                "--reports-dir",
                str(report_dir),
                *analysis.extra_args,
            ],
            cwd=root,
            env=env,
        )
    if job.entropy:
        manifest = resolve_latest_run(root, runs_dir)
        entropy = manifest.get("entropy") or {}
        if entropy:
            directories = {Path(directory).name: directory for directory in dirs}
            user_dir = directories.get("morning-user-1")
            if user_dir is None:
                user_dir = directories.get("morning-user")
            morning_dirs = [directory for directory in dirs if "morning-" in Path(directory).name]
            morning_dir = next(
                (directory for directory in morning_dirs if "morning-user" not in Path(directory).name),
                None,
            )
            if user_dir and morning_dir:
                judge_dir = report_root / "chaos-judge"
                dirs.append(str(judge_dir))
                run_command(
                    [
                        sys.executable,
                        "-m",
                        "sre_pca.chaos_judge",
                        "--run",
                        "latest",
                        "--runs-dir",
                        str(runs_dir),
                        "--prom-url",
                        context.prometheus_url if context else prom_url,
                        "--user-dir",
                        user_dir,
                        "--morning-dir",
                        morning_dir,
                        "--reports-dir",
                        str(judge_dir),
                    ],
                    cwd=root,
                    env=env,
                )
            diversity_dir = report_root / "diversity"
            dirs.append(str(diversity_dir))
            run_command(
                [
                    sys.executable,
                    "-m",
                    "sre_pca.diversity",
                    "--run",
                    "latest",
                    "--runs-dir",
                    str(runs_dir),
                    "--reports-dir",
                    str(diversity_dir),
                ],
                cwd=root,
                env=env,
            )
            if importlib.util.find_spec("partipy") is not None:
                archetype_dir = report_root / "archetypes"
                dirs.append(str(archetype_dir))
                run_command(
                    [
                        sys.executable,
                        "-m",
                        "sre_pca.archetypes",
                        "--source",
                        "prometheus",
                        "--run",
                        "latest",
                        "--runs-dir",
                        str(runs_dir),
                        "--prom-url",
                        context.prometheus_url if context else prom_url,
                        "--features",
                        "morning",
                        *(
                            ["--train-chapters", job.archetype_train_chapters]
                            if job.archetype_train_chapters
                            else []
                        ),
                        "--compare-refit",
                        "--n-archetypes",
                        "3",
                        "--step",
                        job.step,
                        "--reports-dir",
                        str(archetype_dir),
                    ],
                    cwd=root,
                    env=env,
                )
    return dirs


def ledger_path(root: Path, batch_id: str) -> Path:
    return root / "reports" / "dataset-batches" / f"{batch_id}.json"


def new_ledger(batch_id: str, preset: str, jobs: list[DatasetJob], args: argparse.Namespace) -> BatchLedger:
    stamp = utc_now()
    return BatchLedger(
        batch_id=batch_id,
        preset=preset,
        created_at=stamp,
        updated_at=stamp,
        status="running",
        stop_on_error=args.stop_on_error,
        duration_scale=args.duration_scale,
        rps=args.rps,
        parallel=getattr(args, "parallel", 1),
        collector_mode=getattr(args, "collector_mode", "none"),
        central_url=getattr(args, "central_url", None),
        central_port=getattr(args, "central_port", 9099),
        base_port=getattr(args, "base_port", 11000),
        isolated=getattr(args, "isolated", False) or getattr(args, "parallel", 1) > 1
        or getattr(args, "collector_mode", "none") != "none",
        runs_dir=getattr(args, "runs_dir", None),
        prom_url=getattr(args, "prom_url", None),
        step=getattr(args, "step", None),
        jobs=[
            BatchJobEntry(name=job.name, module=job.module, profile=job.profile, stack=job.stack)
            for job in jobs
        ],
    )


def write_ledger(path: Path, ledger: BatchLedger) -> None:
    ledger.updated_at = utc_now()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(ledger.to_dict(), indent=2) + "\n", encoding="utf-8")
    latest = path.parent / "latest.json"
    latest.write_text(path.name + "\n", encoding="utf-8")


def start_central_collector(
    root: Path,
    config_dir: Path,
    contexts: list[RunContext],
    args: argparse.Namespace,
    project: str,
) -> None:
    config_dir.mkdir(parents=True, exist_ok=True)
    (config_dir / "prometheus.yml").write_text(
        central_prometheus_config(
            contexts,
            federate=args.collector_mode == "federation",
        ),
        encoding="utf-8",
    )
    env = dict(os.environ)
    env["CENTRAL_CONFIG_DIR"] = str(config_dir)
    env["CENTRAL_PROMETHEUS_PORT"] = str(args.central_port)
    env["CENTRAL_PROMETHEUS_NAME"] = f"{project}-prometheus"
    run_command(
        ["docker", "compose", "-p", project, "-f", "docker-compose.central.yml", "up", "-d"],
        cwd=root,
        env=env,
    )
    wait_for_prometheus(root, url=args.central_url)


def check_collector_available(root: Path, project: str) -> None:
    result = run_command(
        ["docker", "ps", "--all", "--filter", f"label=com.docker.compose.project={project}", "--format", "{{.ID}}"],
        cwd=root,
        capture=True,
    )
    if result.stdout.strip():
        raise RuntimeError(f"central collector project {project} already exists; stop it before resuming")


def stop_central_collector(root: Path, project: str) -> None:
    env = dict(os.environ)
    env["CENTRAL_PROMETHEUS_NAME"] = f"{project}-prometheus"
    run_command(
        ["docker", "compose", "-p", project, "-f", "docker-compose.central.yml", "down"],
        cwd=root,
        env=env,
    )


def write_source_config(
    root: Path,
    context: RunContext,
    job: DatasetJob,
    collector_mode: str,
    central_url: str,
) -> None:
    context.config_dir.mkdir(parents=True, exist_ok=True)
    source_central_url = central_url.replace("localhost", "host.docker.internal", 1)
    (context.config_dir / "prometheus.yml").write_text(
        source_prometheus_config(
            job.stack,
            context.run_label,
            module=job.module,
            profile=job.profile,
            collector_mode=collector_mode,
            central_url=source_central_url,
            root=root,
        ),
        encoding="utf-8",
    )


def load_ledger(path: Path) -> BatchLedger:
    data = json.loads(path.read_text(encoding="utf-8"))
    data.setdefault("parallel", 1)
    data.setdefault("collector_mode", "none")
    data.setdefault("central_url", None)
    data.setdefault("central_port", 9099)
    data.setdefault("base_port", 11000)
    jobs = [BatchJobEntry(**entry) for entry in data["jobs"]]
    data["jobs"] = jobs
    return BatchLedger(**data)


def resolve_resume(root: Path, resume: str) -> Path:
    candidate = Path(resume)
    if candidate.is_file():
        return candidate
    latest = root / "reports" / "dataset-batches" / "latest.json"
    if resume == "latest" and latest.is_file():
        name = latest.read_text(encoding="utf-8").strip()
        candidate = latest.parent / name
        if candidate.is_file():
            return candidate
    candidate = root / "reports" / "dataset-batches" / f"{resume}.json"
    if candidate.is_file():
        return candidate
    raise FileNotFoundError(f"batch ledger not found: {resume}")


def print_plan(jobs: list[DatasetJob], duration_scale: float, rps: int) -> None:
    total = 0.0
    full_minutes = {
        "default": 28.0,
        "long": 180.0,
        "dependencies": 36.0,
        "dependencies-long": 95.0,
        "day": 70.0,
        "day-batch": 100.0,
        "morning": 45.0,
        "morning-hops": 55.0,
        "morning-open": 70.0,
        "morning-chaos": 60.0,
        "morning-tide": 60.0,
        "morning-spike": 60.0,
        "morning-mix-shift": 60.0,
        "morning-saturation": 60.0,
        "morning-error-storm": 60.0,
    }
    for job in jobs:
        scenario_minutes = full_minutes.get(job.profile, 60.0)
        if job.profile in {
            "day",
            "day-batch",
            "morning",
            "morning-hops",
            "morning-open",
            "morning-chaos",
            "morning-tide",
            "morning-spike",
            "morning-mix-shift",
            "morning-saturation",
            "morning-error-storm",
        }:
            scenario_minutes *= duration_scale
        if job.profile == "default" and job.scenario_extra:
            scenario_minutes = 5.0
        total += scenario_minutes
        print(
            f"{job.name}: stack={job.stack} profile={job.profile} "
            f"load={job.load_duration} rps={rps} scenario~{scenario_minutes:.1f}m "
            f"load_script={job.load_script}"
        )
    print(f"Estimated scenario time: {total:.1f} minutes")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sre-build-datasets",
        description="Run repeatable dataset-generation batches for PCA Lab lessons.",
    )
    parser.add_argument("--preset", default="couple-hours", choices=tuple(PRESETS))
    parser.add_argument("--profile", "--job", dest="profiles", default=None,
                        help="comma-separated dataset job names; overrides --preset")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--resume", default=None)
    parser.add_argument("--batch-id", default=None)
    parser.add_argument("--rps", type=int, default=20)
    parser.add_argument("--duration-scale", type=float, default=None)
    parser.add_argument("--step", default=None, help="override each job's sampling step")
    parser.add_argument("--runs-dir", default=None)
    parser.add_argument("--reports-dir", default="reports/dataset-batches")
    parser.add_argument("--prom-url", default=None)
    parser.add_argument("--warmup", type=float, default=15.0)
    parser.add_argument("--stop-on-error", action="store_true")
    parser.add_argument("--keep-stack", action="store_true")
    parser.add_argument("--skip-analysis", action="store_true")
    parser.add_argument("--skip-preflight", action="store_true")
    parser.add_argument("--isolated", action="store_true",
                        help="use project-per-run Compose even with one job")
    parser.add_argument("--parallel", type=int, default=1,
                        help="maximum isolated jobs to run concurrently")
    parser.add_argument(
        "--collector-mode",
        choices=("none", "remote-write", "federation"),
        default="none",
    )
    parser.add_argument("--central-url", default=None)
    parser.add_argument("--central-port", type=int, default=9099)
    parser.add_argument("--base-port", type=int, default=11000)
    return parser


def configured_job(job: DatasetJob, args: argparse.Namespace) -> DatasetJob:
    scale = (
        args.duration_scale
        if job.profile not in {"default", "long", "dependencies", "dependencies-long"}
        else job.duration_scale
    )
    step = args.step or ("5s" if job.module == "module5" and scale < 0.5 else job.step)
    if job.module == "module5" and not args.skip_analysis:
        seconds = runs.parse_duration(step).total_seconds()
        if seconds < 5 or 600 * scale / seconds < 20:
            raise ValueError(
                f"{job.name}: baseline needs at least 20 samples at the 5s scrape resolution; "
                "adjust --step or --duration-scale"
            )
    load_duration = job.load_duration
    if job.module == "module5":
        required = 3600 * scale + max(0.0, getattr(args, "warmup", 15.0)) + 30 + 300
        if runs.parse_duration(load_duration).total_seconds() < required:
            load_duration = f"{math.ceil(required)}s"
    return replace(job, duration_scale=scale, step=step, load_duration=load_duration)


def profile_start_ms(job: DatasetJob, warmup: float) -> int | None:
    if job.module != "module5":
        return None
    return int((time.time() + max(0.0, warmup) + 30.0) * 1000)


def run_job_isolated(
    root: Path,
    ledger: BatchLedger,
    batch_ledger: Path,
    entry: BatchJobEntry,
    context: RunContext,
    args: argparse.Namespace,
    ledger_lock: threading.Lock,
) -> None:
    job = configured_job(JOBS[entry.name], args)
    entry.status = "running"
    entry.started_at = utc_now()
    entry.finished_at = None
    entry.error = None
    entry.project = context.project
    entry.run_label = context.run_label
    entry.prometheus_port = context.ports["PROMETHEUS_PORT"]
    entry.prometheus_url = context.prometheus_url
    with ledger_lock:
        write_ledger(batch_ledger, ledger)

    failure: Exception | None = None
    stack_attempted = False
    load_attempted = False
    try:
        write_source_config(root, context, job, args.collector_mode, args.central_url)
        stack_attempted = True
        stack_up(root, job.stack, context)
        wait_for_prometheus(root, url=context.prometheus_url)
        manifest_load = begin_load(root, job, args.rps, context)
        actual_run_id = str(manifest_load["run_id"])
        manifest_path = context.runs_dir / f"{actual_run_id}.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["data_run_id"] = context.run_label
        manifest["module"] = job.module
        manifest["profile"] = job.profile
        manifest["compose_project"] = context.project
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

        load_attempted = True
        start_at_ms = profile_start_ms(job, args.warmup)
        start_load(root, job, args.rps, context, start_at_ms)
        check_load_running(root, job.stack, context)
        if start_at_ms is None:
            time.sleep(args.warmup)
        run_scenario(root, job, seed=None, context=context, start_at_ms=start_at_ms)
        check_load_running(root, job.stack, context)
        manifest = resolve_latest_run(root, context.runs_dir)
        entry.run_id = manifest["run_id"]
        entry.manifest = str(context.runs_dir / f"{manifest['run_id']}.json")

        report_root = context.reports_dir
        report_root.mkdir(parents=True, exist_ok=True)
        if not args.skip_analysis:
            entry.report_dirs = run_analysis(root, job, report_root, context)
        entry.status = "done"
        entry.finished_at = utc_now()
    except Exception as exc:
        failure = exc
        entry.status = "error"
        entry.error = f"{type(exc).__name__}: {exc}"
        entry.finished_at = utc_now()
    finally:
        cleanups = []
        if load_attempted:
            cleanups.append(lambda: stop_load(root, job.stack, context))
        if stack_attempted and not args.keep_stack:
            cleanups.append(lambda: stack_down(root, job.stack, context))
        for cleanup in cleanups:
            try:
                cleanup()
            except Exception as exc:
                failure = failure or exc
                entry.status = "error"
                message = f"cleanup: {type(exc).__name__}: {exc}"
                entry.error = f"{entry.error}; {message}" if entry.error else message
                entry.finished_at = utc_now()
        with ledger_lock:
            write_ledger(batch_ledger, ledger)
    if entry.status == "error":
        print(f"[dataset-builder] {entry.name}: {entry.error}", file=sys.stderr)
    if failure is not None and args.stop_on_error:
        raise failure


def run_parallel_batch(
    root: Path,
    batch_ledger: Path,
    ledger: BatchLedger,
    jobs: list[DatasetJob],
    args: argparse.Namespace,
) -> int:
    contexts = [
        make_run_context(
            ledger.batch_id,
            job,
            index,
            root,
            args.base_port,
            batch_ledger.parent,
            Path(args.runs_dir) if getattr(args, "runs_dir", None) else None,
        )
        for index, job in enumerate(jobs)
    ]
    pending = [(entry, context) for entry, context in zip(ledger.jobs, contexts) if entry.status != "done"]
    ledger_lock = threading.Lock()
    collector_started = False
    digest = hashlib.sha256(str(batch_ledger.resolve()).encode("utf-8")).hexdigest()[:16]
    collector_project = ledger.collector_project or f"sre-pca-central-{digest}"
    try:
        if args.collector_mode != "none":
            if ledger.collector_project is None and any(entry.status == "done" for entry in ledger.jobs):
                print(
                    "[dataset-builder] completed jobs from a legacy batch may have central data in "
                    "the old sre-pca-central volume; it is not included in this batch's collector",
                    file=sys.stderr,
                )
            check_collector_available(root, collector_project)
            ledger.collector_project = collector_project
            collector_started = True
            start_central_collector(
                root,
                batch_ledger.parent / ledger.batch_id / "central-prometheus",
                contexts,
                args,
                collector_project,
            )
        with ThreadPoolExecutor(max_workers=args.parallel) as pool:
            futures = {
                pool.submit(
                    run_job_isolated,
                    root,
                    ledger,
                    batch_ledger,
                    entry,
                    context,
                    args,
                    ledger_lock,
                ): entry.name
                for entry, context in pending
            }
            for future in as_completed(futures):
                try:
                    future.result()
                except Exception as exc:
                    if args.stop_on_error:
                        for other in futures:
                            other.cancel()
                        raise
                    entry = next(entry for entry in ledger.jobs if entry.name == futures[future])
                    entry.status = "error"
                    entry.error = f"{type(exc).__name__}: {exc}"
                    print(f"[dataset-builder] {entry.name}: {entry.error}", file=sys.stderr)
        ledger.status = "done" if all(entry.status == "done" for entry in ledger.jobs) else "partial"
    except Exception as exc:
        ledger.status = "error"
        ledger.error = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        try:
            if not args.keep_stack and collector_started:
                stop_central_collector(root, collector_project)
        except Exception as exc:
            ledger.status = "error"
            message = f"collector cleanup: {type(exc).__name__}: {exc}"
            ledger.error = f"{ledger.error}; {message}" if ledger.error else message
            raise
        finally:
            write_ledger(batch_ledger, ledger)

    return 0 if ledger.status == "done" else 1


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.central_url is None:
        args.central_url = f"http://localhost:{args.central_port}"
    root = Path(__file__).resolve().parents[2]
    rps = args.rps
    if args.resume is None and args.duration_scale is None:
        args.duration_scale = 0.25 if args.preset == "couple-hours" and not args.profiles else 1.0

    if args.resume:
        ledger_path = resolve_resume(root, args.resume)
        ledger = load_ledger(ledger_path)
        batch_ledger = ledger_path
        old_errors = [entry for entry in ledger.jobs if entry.name == "__batch__"]
        if old_errors:
            ledger.error = old_errors[-1].error
            ledger.jobs = [entry for entry in ledger.jobs if entry.name != "__batch__"]
        jobs = [JOBS[entry.name] for entry in ledger.jobs]
        args.preset = ledger.preset
        rps = ledger.rps or rps
        args.duration_scale = ledger.duration_scale
        args.stop_on_error = ledger.stop_on_error
        args.parallel = ledger.parallel
        args.collector_mode = ledger.collector_mode
        args.central_url = ledger.central_url or args.central_url
        args.central_port = ledger.central_port
        args.base_port = ledger.base_port
        args.runs_dir = args.runs_dir or ledger.runs_dir
        args.prom_url = args.prom_url or ledger.prom_url
        args.step = args.step or ledger.step
        if ledger.isolated is None:
            inferred = any(entry.project for entry in ledger.jobs) or ledger.parallel > 1 or ledger.collector_mode != "none"
            if not inferred and not args.isolated:
                print("[dataset-builder] legacy ledger has no isolation mode; assuming sequential", file=sys.stderr)
            args.isolated = args.isolated or inferred
        else:
            args.isolated = args.isolated or ledger.isolated
    else:
        args.prom_url = args.prom_url or "http://localhost:9090"
        jobs = preset_jobs(args.preset, args.profiles)
        batch_id = args.batch_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        ledger_path = Path(args.reports_dir)
        if ledger_path.is_absolute():
            batch_ledger = ledger_path / f"{batch_id}.json"
        else:
            batch_ledger = root / ledger_path / f"{batch_id}.json"
        ledger = new_ledger(batch_id, args.preset, jobs, args)

    if args.runs_dir:
        args.runs_dir = str((root / args.runs_dir).resolve())
    args.prom_url = args.prom_url or "http://localhost:9090"
    args.rps = rps
    if not math.isfinite(args.duration_scale) or args.duration_scale <= 0:
        raise SystemExit("--duration-scale must be finite and greater than 0")
    if args.parallel < 1:
        raise SystemExit("--parallel must be at least 1")
    if not math.isfinite(args.warmup) or args.warmup < 0:
        raise SystemExit("--warmup must be finite and not negative")
    isolated = args.isolated or args.parallel > 1 or args.collector_mode != "none"
    if isolated and args.prom_url != "http://localhost:9090":
        raise SystemExit("--prom-url cannot be used with isolated jobs; each job has its own Prometheus")
    try:
        for job in jobs:
            configured_job(job, args)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    ledger.isolated = isolated
    ledger.runs_dir = args.runs_dir
    ledger.prom_url = args.prom_url
    ledger.step = args.step
    ledger.error = None

    if args.dry_run:
        print_plan([configured_job(job, args) for job in jobs], args.duration_scale, rps)
        if isolated:
            print(
                f"Execution mode: isolated project-per-run; parallel={args.parallel}; "
                f"collector={args.collector_mode}"
            )
        return 0

    if not args.skip_preflight:
        problems = preflight(root, args.prom_url)
        if problems:
            for problem in problems:
                print(f"[dataset-builder] {problem}", file=sys.stderr)
            return 2

    write_ledger(batch_ledger, ledger)
    if isolated:
        return run_parallel_batch(root, batch_ledger, ledger, jobs, args)
    active_stack: str | None = None
    stack_ready = False
    runs_dir = Path(args.runs_dir) if args.runs_dir else root / runs.RUNS_DIR
    batch_failure = False
    try:
        for job_entry in ledger.jobs:
            job = JOBS[job_entry.name]
            if job_entry.status == "done":
                continue
            job = configured_job(job, args)
            job_entry.status = "running"
            job_entry.started_at = utc_now()
            job_entry.finished_at = None
            job_entry.error = None
            write_ledger(batch_ledger, ledger)

            load_attempted = False
            try:
                if active_stack != job.stack or not stack_ready:
                    if active_stack is not None:
                        stack_down(root, active_stack)
                    active_stack = job.stack
                    stack_ready = False
                    stack_up(root, job.stack)
                    wait_for_prometheus(root, url=args.prom_url)
                    stack_ready = True

                begin_load(root, job, rps, runs_dir=runs_dir)
                load_attempted = True
                start_at_ms = profile_start_ms(job, args.warmup)
                start_load(root, job, rps, start_at_ms=start_at_ms)
                check_load_running(root, job.stack)
                if start_at_ms is None:
                    time.sleep(args.warmup)
                run_scenario(root, job, seed=None, runs_dir=runs_dir, start_at_ms=start_at_ms)
                check_load_running(root, job.stack)
                manifest = resolve_latest_run(root, runs_dir)
                job_entry.run_id = manifest["run_id"]
                job_entry.manifest = str(runs_dir / f"{manifest['run_id']}.json")
                report_root = batch_ledger.parent / ledger.batch_id / job.name
                report_root.mkdir(parents=True, exist_ok=True)
                if not args.skip_analysis:
                    job_entry.report_dirs = run_analysis(root, job, report_root, runs_dir=runs_dir, prom_url=args.prom_url)
                job_entry.status = "done"
                job_entry.finished_at = utc_now()
            except Exception as exc:
                job_entry.status = "error"
                job_entry.error = f"{type(exc).__name__}: {exc}"
                job_entry.finished_at = utc_now()
            finally:
                if load_attempted:
                    try:
                        stop_load(root, job.stack, runs_dir=runs_dir)
                    except Exception as exc:
                        message = f"cleanup: {type(exc).__name__}: {exc}"
                        job_entry.error = f"{job_entry.error}; {message}" if job_entry.error else message
                        job_entry.status = "error"
                        job_entry.finished_at = utc_now()
                write_ledger(batch_ledger, ledger)
            if job_entry.status == "error":
                print(f"[dataset-builder] {job_entry.name}: {job_entry.error}", file=sys.stderr)
            if job_entry.status == "error" and args.stop_on_error:
                ledger.error = job_entry.error
                batch_failure = True
                break
    except Exception as exc:
        ledger.error = f"{type(exc).__name__}: {exc}"
        batch_failure = True
    finally:
        if not args.keep_stack and active_stack is not None:
            try:
                stack_down(root, active_stack)
            except Exception as exc:
                message = f"cleanup: {type(exc).__name__}: {exc}"
                ledger.error = f"{ledger.error}; {message}" if ledger.error else message
                batch_failure = True

    ledger.status = "error" if batch_failure else (
        "done" if all(entry.status == "done" for entry in ledger.jobs) else "partial"
    )
    if ledger.error:
        print(f"[dataset-builder] batch: {ledger.error}", file=sys.stderr)
    write_ledger(batch_ledger, ledger)
    return 0 if ledger.status == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())

