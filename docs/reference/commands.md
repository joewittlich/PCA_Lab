# Command reference

Run commands from the repository root unless another working directory is stated.

The shell and PowerShell wrappers set Docker Compose files, Python environment, and common URLs. Prefer the wrapper commands below for a lesson.

## Stack

| Action | Bash or WSL | Windows PowerShell |
|---|---|---|
| Start Module 1 | `./scripts/lab.sh up` | `.\scripts\lab.ps1 up` |
| Start Module 2 | `./scripts/lab.sh up-dependencies` | `.\scripts\lab.ps1 up-dependencies` |
| Start Module 4 | `./scripts/lab.sh up-morning` | `.\scripts\lab.ps1 up-morning` |
| Check status | `./scripts/lab.sh status` | `.\scripts\lab.ps1 status` |
| Stop Module 1 | `./scripts/lab.sh down` | `.\scripts\lab.ps1 down` |
| Stop Module 2 | `./scripts/lab.sh down-dependencies` | `.\scripts\lab.ps1 down-dependencies` |
| Stop Module 4 | `./scripts/lab.sh down-morning` | `.\scripts\lab.ps1 down-morning` |
| Delete volumes | `./scripts/lab.sh nuke` | `.\scripts\lab.ps1 nuke` |

Use `nuke` only when you intentionally want a fresh Prometheus and Grafana history.

Module 1, Module 2, and Module 4 use separate Compose stacks. Stop one stack before starting the next stack that the lesson requires.

## Load

| Action | Bash or WSL | Windows PowerShell |
|---|---|---|
| Run load in the foreground | `./scripts/lab.sh load 40m 20` | `.\scripts\lab.ps1 load 40m 20` |
| Run load in the background | `./scripts/lab.sh load-bg 40m 20` | `.\scripts\lab.ps1 load-bg 40m 20` |
| Stop load | `./scripts/lab.sh load-stop` | `.\scripts\lab.ps1 load-stop` |
| Follow k6 logs | `./scripts/lab.sh logs k6` | `.\scripts\lab.ps1 logs k6` |

The first argument is duration. The second argument is average requests per second.

Set `LOAD_SCRIPT` only for the command that starts the matching load profile:

```bash
LOAD_SCRIPT=/scripts/load-day.js ./scripts/lab.sh load-bg 1h40m 20
```

```powershell
$env:LOAD_SCRIPT = "/scripts/load-day.js"
.\scripts\lab.ps1 load-bg 1h40m 20
Remove-Item Env:LOAD_SCRIPT
```

## Scenario profiles

| Profile | Use |
|---|---|
| No profile | Module 1 latency, CPU, and error faults |
| `long` | Module 1 combined faults |
| `dependencies` | Module 2 dependency positions |
| `dependencies-long` | Module 2 retry wave and breaker |
| `day` | Module 3 busy and quiet levels |
| `day-batch` | Module 3 healthy and ill repeated jobs |
| `morning` | Module 4 pipeline and stuck consumer |
| `morning-hops` | Module 4 store, files, and auth hops |
| `morning-open` | Module 4 overlapping mechanisms |
| `morning-chaos` | Module 4 deterministic chaos judging |

Run the default scenario:

```bash
./scripts/lab.sh scenario
```

```powershell
.\scripts\lab.ps1 scenario
```

Run a named scenario:

```bash
./scripts/lab.sh scenario --profile morning-hops
```

```powershell
.\scripts\lab.ps1 scenario --profile morning-hops
```

## Fault control

Set a fault or a module-specific state:

```bash
./scripts/lab.sh fault latency 300
./scripts/lab.sh fault cpu on
./scripts/lab.sh fault errors 0.2
./scripts/lab.sh fault status
./scripts/lab.sh fault reset
```

```powershell
.\scripts\lab.ps1 fault latency 300
.\scripts\lab.ps1 fault cpu on
.\scripts\lab.ps1 fault errors 0.2
.\scripts\lab.ps1 fault status
.\scripts\lab.ps1 fault reset
```

Reset also clears faults on available morning services. Unavailable morning services do not block
one another; an HTTP error returned by a reachable service is reported.

Use the script usage text for module-specific fault names:

```bash
./scripts/lab.sh help
```

```powershell
.\scripts\lab.ps1 help
```

## Analysis

Analyze the newest run:

```bash
./scripts/lab.sh analyze --source prometheus --run latest
```

```powershell
.\scripts\lab.ps1 analyze --source prometheus --run latest
```

Analyze a specific run ID:

```bash
./scripts/lab.sh analyze --source prometheus --run 20261128T210537Z
```

```powershell
.\scripts\lab.ps1 analyze --source prometheus --run 20261128T210537Z
```

Analyze generated data:

```bash
./scripts/lab.sh synthetic
```

```powershell
.\scripts\lab.ps1 synthetic
```

Common filters:

| Option | Purpose |
|---|---|
| `--features app` | Original 11 application descriptors |
| `--features dependencies` | Application and Module 2 dependency descriptors |
| `--features morning-user` | User-facing morning descriptors |
| `--features morning` | User-facing and pipeline descriptors |
| `--baseline-minutes N` | Fit on the first N minutes of the pulled window |
| `--train-chapters name1,name2` | Fit only on named chapter rows |
| `--deseason stl --period 20` | Remove a repeating cycle retrospectively |
| `--drop a,b` | Leave named descriptors out |
| `--k N` | Keep an exact number of components |
| `--quantile N` | Set the baseline reconstruction-error quantile |

Use the report directory option to keep comparisons separate:

```bash
--reports-dir reports/comparison-a
```

Use [Report anatomy](../reports/report-anatomy.md) to interpret the files.

## Notebook

```bash
./scripts/lab.sh notebook
```

```powershell
.\scripts\lab.ps1 notebook
```

The notebook opens JupyterLab in `notebooks/`.

## Tests

| Action | Bash or WSL | Windows PowerShell |
|---|---|---|
| Run default offline tests | `./scripts/lab.sh test` | `.\scripts\lab.ps1 test` |
| Run live short test | `./scripts/lab.sh test-short` | `.\scripts\lab.ps1 test-short` |
| Run live dependency test | `./scripts/lab.sh test-dependencies` | `.\scripts\lab.ps1 test-dependencies` |

The default test suite excludes live markers. The live tests require the matching stack.

## Direct Python commands

Use uv directly when reproducing or developing:

```bash
uv run sre-pca --run latest
uv run sre-scenario --profile dependencies
uv run sre-fault status
uv run pytest -q
```

## Dataset batch builder

Build each scenario once, keep its manifest and Prometheus data, and reuse the run ID in later
lessons. `--parallel` reduces total wall-clock time only; it does not shorten an individual run.

| Goal | Example |
|---|---|
| Low-resource shared workshop set | `--preset couple-hours` |
| Full module data | `--preset module-5` |
| Faster capture across jobs | `--preset module-5 --isolated --parallel 2 --collector-mode remote-write` |
| Preserve independent sources and aggregate centrally | `--collector-mode federation` |

```bash
uv run sre-build-datasets --preset couple-hours --dry-run
uv run sre-build-datasets --preset couple-hours
uv run sre-build-datasets --preset module-5 --dry-run
uv run sre-build-datasets --profile module1-smoke,module2-short
uv run sre-build-datasets --resume latest
uv run sre-build-datasets --preset module-5 --isolated --parallel 2 --collector-mode remote-write
uv run sre-build-datasets --preset module-5 --isolated --parallel 2 --collector-mode federation
```
