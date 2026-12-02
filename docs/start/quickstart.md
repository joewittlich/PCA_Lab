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

- The UTC run ID printed by the scenario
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

## Try PCA without Docker

Generate an offline report:

```bash
./scripts/lab.sh synthetic
```

```powershell
.\scripts\lab.ps1 synthetic
```

This creates generated data and analysis reports without starting the live stack. Use it to inspect the command, plots, and JSON or CSV output.
