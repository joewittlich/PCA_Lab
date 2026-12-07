# Report anatomy

Use this page to decide which report artifact answers a question.

Keep the run ID, the learner-facing local timestamp, and the raw measurement together.
An ordinary run uses a UTC ID. An isolated batch run uses the descriptive batch-job label stored as
the Prometheus `run_id` external label. Grafana and lesson pages display local time; saved run IDs and JSON preserve the UTC instant.

## Start with the evidence chain

1. Choose a local timestamp and raw measurement.
2. Record the run ID. Use the UTC form for an ordinary run or the descriptive batch-job form for an isolated run.
3. Open `summary.json` to confirm the data window and baseline.
4. Find the nearest timestamp in `scores.csv`.
5. Compare the reconstruction error with `recon_error.png`.
6. Compare the raw reading with Grafana or `raw_metrics.png`.
7. Use chapter results to revise the explanation for that interval.

Do not infer a cause from the flag alone. Use the raw measurement and user-impact indicators to decide what to check next.

## Run manifest

Location:

```text
reports/runs/<run_id>.json
```

What it shows:

- Load start and planned or actual end
- `scenario` start and end
- Fault or regime events
- Named chapter intervals
- The run ID (UTC for ordinary runs, descriptive central label for isolated runs)

Use it for:

- Reopening the correct Prometheus window
- Comparing one run with a later analysis
- Checking whether a chapter was labeled

It does not contain every raw metric. It identifies the context in which raw metrics were recorded.

## Summary

Location:

```text
reports/summary.json
```

Important fields include:

- `source`
- `run_id`
- `query_start` and `query_end`
- `data_start` and `data_end`
- `baseline_start`, `baseline_end`, and `baseline_rule`
- `k`
- `threshold`
- `features`
- `train_chapters`
- `detection`
- `chapters`
- `fault_intervals`

Use it to verify:

- Whether the analysis used live Prometheus or synthetic data
- Whether the baseline selection was a manifest, named chapters, or fallback
- Which features were scored
- How many components were kept
- How many samples were flagged in each chapter
- When the first flag appeared in a chapter

The summary is not the raw series. Use `scores.csv` and the metric plots for row-level values.

## Scores

Location:

```text
reports/scores.csv
```

Each row represents one sample. Useful columns include:

- Timestamp
- `recon_error`
- `anomaly`
- `top_contributor`
- Fault and regime flag columns

Use it to:

- Find the nearest sample to a local timestamp
- Check whether the score crossed the threshold
- Identify the largest residual by name
- Compare the score with fault labels

A `top_contributor` name identifies a metric to investigate. It does not prove that metric caused the service failure.

## Reconstruction-error plot

Location:

```text
reports/recon_error.png
```

Use it to:

- Find a threshold crossing
- Compare score movement with the chapter timeline
- Identify long runs of flagged samples
- Compare healthy and fault periods

Do not read one crossing as one incident. Adjacent samples can describe the same longer event.

## Raw-metric plot

Location:

```text
reports/raw_metrics.png
```

Use it to compare the underlying descriptor series at the same time as the score.

Record the unit for each measurement. Check request success and latency when deciding whether a score may matter to users.

## PCA scree and scatter plot

Location:

```text
reports/pca_scree_scatter.png
```

The scree panel shows how much baseline variance each component explains. The scatter shows samples in the first two components, when at least two are available.

Use it to:

- Check how many components represent the baseline
- Compare baseline and scored samples by direction
- Understand whether the analysis had enough dimensions

Do not assume two plotted components explain every residual. Reconstruction error can involve components not shown on screen.

## Notebook

The notebook at [notebooks/sre_pca_starter.ipynb](../../notebooks/sre_pca_starter.ipynb) recomputes the analysis interactively.

Use it to:

- Inspect standardization
- Read baseline means and scales
- Read loadings
- Trace reconstruction
- Try an inverse transform

It is for re-examining the calculation, not as a substitute for raw service evidence.

## Grafana

Grafana is the live operator view. Use it for:

- Request rate
- Error ratio
- Latency
- CPU and memory
- Dependency and queue behavior
- Fault or regime shading

Grafana's clock is the local time on the computer running the lab. Its host and container signals may differ. On Docker Desktop, node-exporter reports the Docker Linux VM, not the Windows or macOS host directly.

## Trace one result

Example:

1. In Grafana, identify a local timestamp during `latency`.
2. Record `lat_p95` in seconds and the run ID.
3. Open `summary.json` and confirm `source=prometheus` and `baseline_rule=manifest`.
4. Open `scores.csv` near that local timestamp.
5. Check `recon_error` and `anomaly`.
6. Check `top_contributor`.
7. Compare the same minute in `raw_metrics.png` and Grafana.
8. Return to the service question and revise your explanation.

Use [PCA for a new SRE](../modules/01-one-service/en-US/pca-method.md) for the score calculation and interpretation. Use [the glossary](../concepts/glossary.md) for metric and artifact names.
