# Live quick start

Use Module 1, lesson 1 for the first live PCA investigation. The question is whether one-service latency, CPU, and error faults produce unusual combinations that the reconstruction-error score identifies.

The complete lesson is [Module 1, lesson 1: single faults](../modules/01-one-service/lesson-1-single-faults.md).

Before this path, complete [live prerequisites](live-prerequisites.md). The Docker image build may take several minutes.

## 1. Start the stack

Terminal 1:

```bash
./scripts/lab.sh up
./scripts/lab.sh status
```

```powershell
.\scripts\lab.ps1 up
.\scripts\lab.ps1 status
```

Wait until the Prometheus targets for `prometheus`, `node`, `otel-collector`, `otel-app-metrics`, and `demo-app` are `up`.

Useful live views:

- Grafana: http://localhost:3000
- Prometheus targets: http://localhost:9090/targets
- Demo app: http://localhost:8000/docs

Login for Grafana is `admin` / `admin`.

## 2. Generate load

Terminal 1:

```bash
./scripts/lab.sh load 40m 20
```

```powershell
.\scripts\lab.ps1 load 40m 20
```

This sends about 20 requests per second for 40 minutes and records a run ID under `reports/runs/`.

Leave load running and open a second terminal.

## 3. Run the first pass

Terminal 2:

```bash
./scripts/lab.sh scenario
```

```powershell
.\scripts\lab.ps1 scenario
```

The default scenario takes about 28 minutes:

| Phase | What to observe |
|---|---|
| 10-minute baseline | Service behavior before faults |
| Latency fault | Increased request time |
| Recovery | Fault cleared |
| CPU fault | CPU burner active |
| Recovery | Fault cleared |
| Error fault | HTTP 500 responses |
| Recovery | Fault cleared |

Open Grafana while the scenario runs. Record:

- The run ID printed by the scenario (UTC for ordinary runs; a batch/job/UTC label for isolated runs)
- A local timestamp
- One raw measurement
- The measurement's unit
- An initial explanation or question

Use “I don't know yet” if the result is not clear.

## 4. Analyze the recorded window

When the scenario prints `scenario done`, analyze the newest manifest:

```bash
./scripts/lab.sh analyze --source prometheus --run latest
```

```powershell
.\scripts\lab.ps1 analyze --source prometheus --run latest
```

The analysis writes:

| Artifact | Evidence it gives |
|---|---|
| `reports/recon_error.png` | Reconstruction error over time and its threshold |
| `reports/raw_metrics.png` | Descriptor measurements with fault shading |
| `reports/pca_scree_scatter.png` | Variance and sample position in the first two PC axes |
| `reports/scores.csv` | One score and anomaly flag per sample |
| `reports/summary.json` | Threshold, baseline, feature set, and chapter results |
| `reports/runs/<run_id>.json` | Load and scenario times |

For a plain-English explanation of PCA and reconstruction error, use [PCA for a new SRE](../modules/01-one-service/en-US/pca-method.md).

## 5. Revisit one result

Return to the original local timestamp and raw measurement.

Record:

- What changed for users or capacity
- Whether the score crossed its threshold
- What the [top contributor](../modules/01-one-service/en-US/pca-method.md#how-the-lab-gets-a-score) measured
- What the score adds to the raw chart
- What remains uncertain
- One check you would run next

Use [Report anatomy](../reports/report-anatomy.md) if you are not sure which file answers a part of the question.

## 6. Stop load and the stack

Stop load before its duration ends:

```bash
./scripts/lab.sh load-stop
```

```powershell
.\scripts\lab.ps1 load-stop
```

Stop the stack while keeping Prometheus and Grafana data:

```bash
./scripts/lab.sh down
```

```powershell
.\scripts\lab.ps1 down
```

Use `nuke` only when you intentionally want to delete Prometheus and Grafana volumes.

## Build a saved dataset batch

Use the dataset builder when you want Prometheus and run manifests for several lessons without
starting each scenario by hand. Generate a dataset once, keep the manifest and Prometheus data,
then let every learner reuse the saved run IDs. A learner does not need to run k6 for the same
lesson again.

```bash
uv run sre-build-datasets --preset couple-hours --dry-run
uv run sre-build-datasets --preset couple-hours
```

```powershell
uv run sre-build-datasets --preset couple-hours --dry-run
uv run sre-build-datasets --preset couple-hours
```

The `couple-hours` preset runs a short Module 1 smoke, a complete Module 1 default scenario,
Module 2 dependencies, the Module 3 day profile, and the Module 5 saturation profile. Named
chapters use a shorter duration scale for this preset, while run manifests preserve the actual
measured window.

Choose the amount of work before starting:

| Goal | Command | Result |
|---|---|---|
| Fast smoke | `--preset smoke` | One five-minute Module 1 run |
| Shared workshop set | `--preset couple-hours` | Five representative jobs in about 102 scenario minutes |
| One module | `--preset module-1` through `--preset module-5` | Every job for that module |
| One explicit set | `--profile module1-smoke,module2-short` | Only the named jobs |
| Every live scenario | `--preset all` | Complete catalog; expect a long sequential run |

Other presets:

| Preset | Scope |
|---|---|
| `smoke` | Five-minute end-to-end Module 1 data |
| `module-1` | Smoke, default, and long Module 1 scenarios |
| `module-2` | Short and long dependency scenarios |
| `module-3` | Busy-day and scheduled-batch scenarios |
| `module-4` | Job, hops, overlap, and chaos scenarios |
| `module-5` | Five new traffic profiles |
| `all` | Every named live scenario |

Use `--profile module1-smoke,module2-short` to select jobs explicitly. Use `--dry-run` to see the
stack, load script, load duration, scenario profile, and estimated scenario time. Use
`--duration-scale 0.25` for a faster named-profile run, or `--duration-scale 1` for full chapters.

The duration scale shortens chapter time in the generated evidence. It does not make that evidence
equivalent to a full-duration lesson. Use full duration for final facilitator recordings and a
compressed preset for setup, teaching practice, or repeatable smoke data.
For Module 5 batches, the builder starts the load profile and scenario on the same scheduled clock,
scales both timelines, and leaves 30 seconds in addition to the requested warmup for startup.
The compressed baseline uses a 5-second query step. The builder checks whether the selected step and
baseline duration can provide at least 20 samples at the 5-second scrape interval; missing data can
still leave too few usable samples when the report is built.

The batch writes a ledger under `reports/dataset-batches/`. Resume an interrupted batch with:

```bash
uv run sre-build-datasets --resume latest
```

The ledger records each run ID, manifest path, report directories, status, and error. The tool
stops the load after each scenario and switches Compose stacks as jobs require. It does not delete
Prometheus or Grafana volumes.
Use `--runs-dir` to choose a manifest root and `--prom-url` to choose the sequential Prometheus
endpoint. Isolated jobs use their own Prometheus endpoints and put runs below the chosen root by
batch and job. Relative manifest paths are resolved from the repository root. The builder checks
that k6 is running after startup and after the scenario; an exited or missing load generator fails
the job, even with `--skip-analysis`. `--step` overrides each job's default sampling step. List each
selected job only once.

When the optional archetype dependency is installed, entropy jobs also produce archetype reports.
Module 5 fits their frozen boundary on the named `baseline` chapter. Module 4's chaos run has no
such chapter, so its fit uses the automatic baseline rule, as its PCA reports do. Check
`baseline_rule` in the archetype summary: a `first_fraction` fit can include unlabeled chaos and
is not necessarily a healthy reference.

If a job fails, the batch status is `partial` when the remaining jobs are allowed to continue.
With `--stop-on-error`, the status is `error`; already-running parallel jobs may finish before the
batch exits. For an isolated batch, resume retries jobs that are not done.

## Parallel isolated datasets with a central collector

When one sequential run is too slow, use one isolated Compose project per job so services, faults,
entropy, and Prometheus storage cannot leak between simultaneous runs:

```bash
uv run sre-build-datasets --preset module-5 --isolated --parallel 2 \
  --collector-mode remote-write --dry-run
```

Remove `--dry-run` to start the jobs. The builder assigns a project name, unique host ports, a
separate `reports/dataset-batches/<batch>/<job>/runs/` directory, and a `run_id` external label to
every source Prometheus series. Resume records this collector mode, parallelism, central URL, and
port range so `--resume latest` continues with the original topology.

Parallelism is a wall-clock optimization, not a data shortcut. Five 60-minute jobs with
`--parallel 2` still contain 300 minutes of scenario data and require about three waves, plus build
and analysis time. Plan CPU, RAM, Docker disk, and host-port capacity accordingly.

Use one of these collector choices:

| Collector mode | Best for | Behavior |
|---|---|---|
| `remote-write` | One central continuously updated dataset | Each source sends its labeled samples to the central Prometheus |
| `federation` | Independent source retention with periodic central aggregation | The central Prometheus scrapes each source's `/federate` endpoint |

`--collector-mode remote-write` sends source samples continuously to
`http://localhost:9099/api/v1/write`. `--collector-mode federation` keeps the sources independent
and lets the central Prometheus scrape each source's `/federate` endpoint.

The central collector is started with remote-write receive enabled. Each batch has its own Compose
project and persistent volume; its project name is recorded as `collector_project` in the batch
ledger. Resuming the same batch reuses that volume. If a collector was left running with
`--keep-stack`, stop that batch's project before resuming:

```bash
docker compose -p <collector_project> -f docker-compose.central.yml down
```

This does not delete its volume. Data from older batches using the shared `sre-pca-central` project
remains in that project's volume; it is not automatically combined with a new batch's volume.
Use `--keep-stack` when you want to query the central collector after a batch finishes. Query the
running collector by run:

```text
run_id=\"batch-module5-saturation\"
```

The analysis CLI accepts `--run-label` for this selector:

```bash
uv run sre-pca --source prometheus --prom-url http://localhost:9099 \
  --run-label batch-module5-saturation --start <utc-start> --end <utc-end>
```

Use `--central-port`, `--central-url`, and `--base-port` when the defaults conflict with local
services.

## Try PCA without Docker

Generate an offline report:

```bash
./scripts/lab.sh synthetic
```

```powershell
.\scripts\lab.ps1 synthetic
```

This creates generated data and analysis reports without starting the live stack. Use it to inspect the command, plots, and JSON or CSV output.
