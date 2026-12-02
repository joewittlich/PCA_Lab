# Module 1, lesson 1: single faults

**Type:** Live lesson
**Previous:** [Module 0: first on-call](../00-first-on-call/README.md)
**Next:** [Lesson 2: combined faults](lesson-2-combined.md)

One complete lab session: start the stack, drive steady traffic, inject the scripted faults, and finish with a PCA report on disk. Plan on about **40 minutes** after the images are already downloaded. The first `up` on a new machine also pulls about 1.5 GB of images and builds the demo app.

This is the first lesson of [Module 1](README.md). Lesson 2, the three-hour run, comes after it.

## The learner question

How do one-service latency, CPU, and error faults appear in the raw measurements and in reconstruction error?

The result should support an explanation, not assume that a crossing of the threshold identifies a root cause.

## What you need

- Docker is running.
- The first live prerequisites are complete.
- Two terminals use the repository root.
- `uv` or `.venv` can run the analysis commands.

## What you will observe

- A healthy baseline in Grafana.
- One latency fault, one CPU fault, and one error fault.
- The same time window in the reconstruction-error plot.
- Raw measurements and fault flags beside the score.

## Where help is

- [PCA method guide](en-US/pca-method.md) for the score and reconstruction error.
- [Math practice](en-US/pca-math.md) for a two-feature calculation.
- [Report anatomy](../../reports/report-anatomy.md) for artifact names.
- [Troubleshooting](../../reference/troubleshooting.md) for setup or analysis failures.

## Run card

| Setting | Value |
|---|---|
| Stack | Module 1 core stack |
| Dashboard | **SRE PCA Lab - Demo App** |
| Load | `40m 20` |
| Scenario | `scenario` |
| Feature set | `app`, the original 11 descriptors |
| Analysis | `analyze --source prometheus --run latest` |
| Report directory | `reports/` |
| Stop | `load-stop`, then `down` |

Before the lesson, complete [live prerequisites](../../start/live-prerequisites.md). Use [the glossary](../../concepts/glossary.md) if a measurement or artifact name is unfamiliar.

For a concise evidence card, use [the Module 1 learner walkthrough](../../start/learner-walkthrough.md).

Commands below are paired. Use the left column on macOS, Linux, or WSL, and the right column in Windows PowerShell.

## 1. Start the stack

```bash
./scripts/lab.sh up
```

```powershell
.\scripts\lab.ps1 up
```

`up` builds the demo app and starts it with the OpenTelemetry Collector, Prometheus, node-exporter, and Grafana. When it finishes it prints container status and scrape health.

## 2. Confirm every target is up

```bash
./scripts/lab.sh status
```

```powershell
.\scripts\lab.ps1 status
```

Wait until each Prometheus target is `up`: `prometheus`, `node`, `otel-collector`, `otel-app-metrics`, and `demo-app`. If one is still down, wait about 30 seconds and run `status` again.

These pages are useful while the session runs:

| Page | URL |
|---|---|
| Grafana (admin / admin) | http://localhost:3000 |
| Dashboard | SRE PCA Lab → SRE PCA Lab - Demo App |
| Prometheus targets | http://localhost:9090/targets |
| Demo app API | http://localhost:8000/docs |

## 3. Start load and leave it running

In **terminal 1**:

```bash
./scripts/lab.sh load 40m 20
```

```powershell
.\scripts\lab.ps1 load 40m 20
```

This is 40 minutes at about 20 requests per second, with a slow 5-minute wave so the baseline is steady traffic. The command stays in the foreground until k6 exits. Leave it alone. It records the load start, planned end, and rate in `reports/runs/<run_id>.json`.

Forty minutes is longer than the 28-minute scenario on purpose. Start the scenario in the next step within a minute or two, so k6 is still sending traffic through the last recovery gap.

## 4. Run the fault scenario

In **terminal 2**, once k6 is sending requests:

```bash
./scripts/lab.sh scenario
```

```powershell
.\scripts\lab.ps1 scenario
```

The default timeline is about **28 minutes**:

| Phase | Length | What changes |
|---|---|---|
| Baseline | 10 min | Faults cleared. This is the normal window PCA trains on. |
| Latency | 3 min | +300 ms on each request |
| Recovery | 3 min | Faults off |
| CPU | 3 min | Background CPU burner on |
| Recovery | 3 min | Faults off |
| Errors | 3 min | About 20% of requests return HTTP 500 |
| Recovery | 3 min | Faults off, then `scenario done` |

Each toggle is published as `demo_fault_active` and appended to the run manifest. The scenario writes its start, the time of the first fault, and its finish time into the load's manifest (or into a new file that copies the load block). Press Ctrl+C if you need to stop early. The scenario turns every fault off, records `scenario.end`, and marks the run `interrupted`.

## 5. Analyze the recorded run

While the scenario runs, look at request rate, latency, errors, and CPU in Grafana. Compare the healthy stretch with one fault or recovery period. Record the local time window and one raw measurement with its units. Describe what changed. Keep the run ID printed by the scenario with your notes.

Still in **terminal 2**, when you see `scenario done`, run the command it prints. That command names the run id. The same window is also:

```bash
./scripts/lab.sh analyze --source prometheus --run latest
```

```powershell
.\scripts\lab.ps1 analyze --source prometheus --run latest
```

`--run latest` reads `reports/runs/<run_id>.json` and queries Prometheus for that interval: from two minutes before the load started until two minutes after the scenario finished. You can run it after you come back. Prometheus keeps the series for 15 days. `--minutes 30` does not use the manifest. It is the 30 minutes before the moment you launch `analyze`.

Training uses the loaded stretch up to two minutes before the first fault. That stretch has to leave at least 20 samples, which is about seven minutes of loaded time before the first fault at a 15-second step. The default 10-minute baseline does. A shorter one falls back to the first 40% of the pulled window, and `summary.json` records that as `baseline_rule` `first_fraction`. Samples after the scenario finishes are reported as `after_run` and stay out of the baseline and the held-out normal row.

`--source prometheus` fails if Prometheus is down or almost empty. The default `auto` source would silently switch to generated data and ignore the manifest baseline.

The command keeps enough components to explain 90% of baseline variance and sets the anomaly threshold at the 0.99 quantile of baseline reconstruction error.

Use [Report anatomy](../../reports/report-anatomy.md) to map each artifact to the evidence it supports.

## 6. Make two passes through the report

### First pass: observe and ask

Open `reports/recon_error.png` first. Find the window you recorded from Grafana. The threshold is the line the score must cross to flag a sample. What did the score do around that time? Write one sentence about what you think happened or one question the score raises. “I don’t know yet” is a starting point. Choose a reading you can use to check your first idea.

The terminal prints the source, row count, components kept, threshold, loadings, a detection table, and one inverse-transform example. A finished live run says `source=prometheus`.

The same run writes:

| File | What it shows |
|---|---|
| `reports/summary.json` | Source, components, threshold, detection rates, query window, baseline bounds, fault intervals, and one row per recorded chapter |
| `reports/scores.csv` | Reconstruction error, anomaly flag, and fault flags per sample |
| `reports/pca_scree_scatter.png` | Variance by component, and the samples in the PC1/PC2 plane |
| `reports/recon_error.png` | Reconstruction error over time, with the threshold and fault shading |
| `reports/raw_metrics.png` | The descriptor series, with the same fault shading |
| `reports/runs/<run_id>.json` | Load and scenario start/end, the first fault time, and the event list |

### Choose help for your question

Use the [method guide](en-US/pca-method.md#find-the-explanation-you-need) when you want to check an idea about the score.

<details>
<summary>Check the expected flags and elevated scores</summary>

At the default quantile, the training baseline usually has few flags. The latency, CPU, and error phases often have more flags. Use the sample counts and check the actual result from your run.

The held-out normal row can stay elevated after the faults. Memory levels such as `app_rss_mb` often settle at a new value, and on Docker Desktop `node_mem_used_frac` moves with the Linux VM. To test that idea after your second pass, replace `RUN_ID` with the ID from your original report and write the comparison to its own directory.

```bash
./scripts/lab.sh analyze --source prometheus --run RUN_ID --drop app_rss_mb,node_mem_used_frac --reports-dir reports/single-faults-no-memory
```

```powershell
.\scripts\lab.ps1 analyze --source prometheus --run RUN_ID --drop app_rss_mb,node_mem_used_frac --reports-dir reports/single-faults-no-memory
```

</details>

To browse the numbers in the lesson page, open `docs/modules/00-first-on-call/en-US/index.html` in a browser and select `reports/scores.csv` or `reports/summary.json`. The page reads the files locally.

### Second pass: revisit and explain

Reopen the original report and find the same local window and raw measurement. Use `scores.csv` to find the nearest sample. Compare the feature with the largest residual to a measurement of user impact, such as the fraction of requests that finish successfully.

Revise your first sentence. What does the PCA score add to the raw reading? Which measurement supports your explanation? If the score stayed high after the label cleared, check how far the metric query looks back. Give a teammate your revised observation, one uncertainty, and a named next check. On your own, write the handoff and read it as the person receiving it.

Save the manifest and both reports before testing a different model setting. See [how to record and repeat the comparison](en-US/pca-mlops.md#start-with-the-tools-the-lab-already-uses).

## 7. Stop

k6 in terminal 1 exits on its own at 40 minutes. To stop it sooner:

```bash
./scripts/lab.sh load-stop
```

```powershell
.\scripts\lab.ps1 load-stop
```

Stop the stack when you are done. This keeps Prometheus and Grafana data for a later session:

```bash
./scripts/lab.sh down
```

```powershell
.\scripts\lab.ps1 down
```

## When you are done

You are complete when you can:

- Point to one local timestamp and one raw measurement with units.
- Explain how the analysis chose its baseline.
- State that the model kept enough components to explain about 90% of baseline variance.
- State that a sample is flagged when reconstruction error exceeds the 99th-percentile baseline threshold.
- Say what the score adds to the raw measurement and what remains uncertain.

## Alternative: shorter session (about 25 minutes)

Use the same `up` and `status` steps. Then:

```bash
./scripts/lab.sh load 25m 20
./scripts/lab.sh scenario --baseline-min 5 --fault-min 2 --gap-min 2
./scripts/lab.sh analyze --source prometheus --run latest
```

```powershell
.\scripts\lab.ps1 load 25m 20
.\scripts\lab.ps1 scenario --baseline-min 5 --fault-min 2 --gap-min 2
.\scripts\lab.ps1 analyze --source prometheus --run latest
```

Load stays in terminal 1. Start the scenario in terminal 2 within a minute. Analyze in terminal 2 with the command the scenario prints, or with `--run latest` while that manifest is still the newest one. The shorter baseline is five minutes, and each fault and recovery gap is two minutes (about 17 minutes total). Five minutes of baseline leaves fewer than 20 samples after the two-minute trim, so this session's `baseline_rule` is `first_fraction`.

## Automated five-minute check

With the stack already up:

```bash
./scripts/lab.sh test-short
```

```powershell
.\scripts\lab.ps1 test-short
```

This pytest session (`tests/test_short_run.py`) starts k6, runs a three-minute baseline and three 24-second faults, and analyzes that manifest. It writes `reports/short-run/record.json` plus the summary, scores, and plots. Ordinary `test` skips it. The three-minute baseline also uses `baseline_rule` `first_fraction`.

## If the session stalls

Use [Troubleshooting](../../reference/troubleshooting.md) for Docker, ports, Prometheus targets, run windows, baseline fallback, synthetic fallback, and missing reports.

## Lesson 2

The three-hour run is the next lesson in this module. It begins with the latency, CPU, and error faults above, then adds retries, a downstream timeout, and a memory leak that stays after its gauge turns off. The steps, the chapter table, and the two analysis commands are in [lesson 2](lesson-2-combined.md).

```bash
./scripts/lab.sh load-bg 3h30m 20
./scripts/lab.sh scenario --profile long
```

```powershell
.\scripts\lab.ps1 load-bg 3h30m 20
.\scripts\lab.ps1 scenario --profile long
```

**Next:** [Lesson 2: combined faults](lesson-2-combined.md)
