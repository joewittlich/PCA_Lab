# Run and report lifecycle

A run preserves three kinds of time:

- UTC for replay and run identity
- Local computer time for Grafana and learner-facing displays
- Relative chapter time for the scenario

Preserving all three lets an old run open without a new load or scenario.

## Run manifests

[runs.py](../../src/sre_pca/runs.py) writes one JSON file per load or scenario under `reports/runs/`.

A run manifest contains:

- `run_id`
- Load start and planned or actual end
- Scenario start, end, status, and baseline end
- Scenario event list
- Named chapter start and end times
- Chapter faults or regimes

The `latest` file points to the newest usable run.

## Run ID

Ordinary local runs use a run ID formatted as:

```text
20261128T210537Z
```

Isolated parallel dataset runs use the same descriptive identifier in both places:

```text
all-running-20261202-module5-tide-20261203T020713Z-0
```

That value is:

- The manifest and JSON filename
- The Prometheus external `run_id` label
- The central-ledger and report directory key

It combines the batch, job, UTC start stamp, and parallel index. run IDs and isolated labels
both identify a replayable run; isolated labels make central collection unambiguous.

The run ID answers “which saved run?”

It is not the local time shown in Grafana.

## Local clock

Grafana, scenario terminal output, and the notebook use the local computer clock.

The same UTC instant can look different in a timezone or across learner machines.

The lab keeps a local display while storing an exact UTC instant.

## Load and scenario timing

The load block records:

- Start
- Planned end
- Actual end when load stops
- Requests per second
- Duration

The scenario block records:

- Start
- Baseline end
- First fault or regime event
- End
- Status

If a scenario already started, a later load can attach to the same manifest. If the load is no longer active, the scenario may start a new run.

## Analysis window

The CLI can choose:

- `--run latest`
- A run ID
- A manifest path
- `--minutes`
- `--start` and `--end`

With `--run`, it opens the recorded load and scenario window plus a two-minute pad.

With `--minutes`, it looks back from the moment it runs and does not remember an earlier scenario.

## Baseline selection

The baseline rule is written in `summary.json`.

Common values include:

- `manifest`: loaded normal time before the first fault or regime
- `chapters`: named healthy chapter intervals
- `baseline_minutes`: first N minutes of the pulled window
- `first_fraction`: fallback first 40% of the window
- `first_fault`: everything before a detected fault

See [the glossary](../concepts/glossary.md) for definitions.

## Report files

Use [Report anatomy](../reports/report-anatomy.md) for a file-by-file guide.

| Artifact | Purpose |
|---|---|
| `summary.json` | Window, model settings, threshold, baseline, and chapter results |
| `scores.csv` | Reconstruction error and fault state per sample |
| `recon_error.png` | Threshold and score over time |
| `raw_metrics.png` | Descriptors over time |
| `pca_scree_scatter.png` | Component variance and PC1/PC2 position |
| `<run_id>.json` | Replay context and chapter boundaries |

The report directory is not the source of the data. It is a snapshot of the Prometheus query and analysis.

## Parallel dataset collection

The normal lab is one mutable stack at a time. That is correct for interactive lessons and for a
facilitator reproducing one chapter. Do not run multiple scenarios against the same service
instances: their fault state, queues, entropy sessions, and unlabeled Prometheus series would mix.

`sre-build-datasets` supports a safe parallel option:

- One isolated Docker Compose project per job
- Unique host ports
- Separate Prometheus storage and run directory
- Separate k6 and service state
- A `run_id` external label on every source series
- Either remote-write to a central Prometheus or federation from the central collector

```bash
uv run sre-build-datasets --preset module-5 --isolated --parallel 2 \
  --collector-mode remote-write
```

The central collector stores a larger dataset, but learners still select a run by its run ID and
`run_id` label. The isolated source Prometheus may be removed after the run; the central copy remains.

Parallelism changes calendar time, not experiment duration. Two simultaneous one-hour scenarios
finish in about one hour, but each still contains one hour of evidence. A batch of five one-hour
profiles at `--parallel 2` needs roughly three waves plus build and analysis overhead.

For repeat teaching, build once and reuse the saved run IDs. Rerunning every lesson is unnecessary
unless the scenario code, feature set, or evidence question changed.

## Trace a result

Start with a local timestamp:

1. Record the run ID.
2. Open `summary.json`.
3. Confirm `source=prometheus`.
4. Confirm `baseline_rule`.
5. Find the nearest sample in `scores.csv`.
6. Check `recon_error`, `anomaly`, and `top_contributor`.
7. Compare the raw metric in Grafana or `raw_metrics.png`.
8. Check whether request success or latency changed for users.
9. Revise the explanation.

This is a chain of evidence, not proof of one cause.

## Retention

Prometheus retains time series for 15 days in this Compose configuration.

After that period:

- An old run may have no matching raw Prometheus data.
- The manifest can still identify the intended window.
- Saved reports and a saved data snapshot remain usable.

## Interruption

Ctrl+C interrupts a scenario without completing it normally.

The manifest records:

- `scenario.end`
- `status: "interrupted"`
- Faults reset

## Live exporter

The optional [exporter](../../src/sre_pca/exporter.py):

- Fits on a recent Prometheus window.
- Scores the newest complete row.
- Exposes the score and threshold as Prometheus metrics.
- Optionally refits at an interval.

It does not preserve a fitted model or create run manifests.
