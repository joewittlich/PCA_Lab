# Module 5, lesson 1: frozen versus refit

**Type:** Live or offline lesson
**Previous:** [Module 5 overview](README.md)
**Next:** [Lesson 2: Archetypes and diversity](lesson-2-archetypes-diversity.md)
**Browser lesson:** [Frozen versus refit HTML](lesson-1-frozen-boundary.html)

## The learner question

What is different between keeping an old PCA convention fixed and allowing a later bulk of traffic to rebuild the convention?

Open the [five-minute saved comparison](en-US/saved-comparison.html) to practice both passes before you generate a report. You only need a browser.

Then try [When the model learns the incident](en-US/incident.html) with measurements from a live Saturation run.

## Run card

| Setting | Value |
|---|---|
| Source | Synthetic first; replayable live run later |
| Existing feature set | `app`, `dependencies`, `morning-user`, or `morning` |
| Frozen operation | Fit from the historical baseline |
| Refit operation | Separate fit on all rows or selected named chapters |
| Output | `summary.json`, `scores.csv`, `raw_metrics.csv`, `frozen_model.json`, `refit_model.json` |

Use [setup](../../start/live-prerequisites.md), [PCA method](../01-one-service/en-US/pca-method.md), and [report anatomy](../../reports/report-anatomy.md) if setup or report fields need clarification.

## What you need

- A replayable run or the synthetic source.
- One explicit historical baseline for the frozen fit.
- The bulk refit is a separate model. It is not a mutation of the frozen model.
- Keep the run ID if the source is live.

## What you will observe

- A `frozen_fingerprint` and `refit_fingerprint`.
- A frozen threshold and a refit threshold.
- `inside`, `on`, or `outside` status for both models.
- Rows whose status changed after refit.

## Where help is

- [PCA method guide](../01-one-service/en-US/pca-method.md) for reconstruction error.
- [Report anatomy](../../reports/report-anatomy.md) for summary and CSV fields.
- [Module 5 explorer notebook](../../../notebooks/module5_explorer.ipynb) for frozen/refit plots and the matching raw row.
- [Run schema](../../reference/report-schema.html) for model and boundary fields.
- [Troubleshooting](../../reference/troubleshooting.md) for replay or missing reports.

## 1. Run the synthetic comparison

```powershell
uv run sre-pca --source synthetic --compare-refit --reports-dir reports/module5-synthetic
```

```bash
uv run sre-pca --source synthetic --compare-refit --reports-dir reports/module5-synthetic
```

## 2. Replay a live run

Use the run manifest from an earlier module. Keep the feature set the same for both the frozen and refit fit.

```powershell
uv run sre-pca --source prometheus --run latest --features app --compare-refit --reports-dir reports/module5-app
```

```bash
uv run sre-pca --source prometheus --run latest --features app --compare-refit --reports-dir reports/module5-app
```

To refit only named chapters, add `--refit-train-chapters` with the manifest chapter names:

```text
--refit-train-chapters "baseline,latency"
```

Do not compare this chapter fit to the later all-row refit as though they use the same rule.

## 3. First pass: observe and ask

Open `summary.json` and read the frozen and refit fingerprints, thresholds, and status counts.

Then open `scores.csv` and `raw_metrics.csv`. Join them by the UTC timestamp. Choose one row with:

- A local timestamp.
- A raw measurement.
- A frozen status.
- A refit status.

Record whether the status changed. Do not first explain which mechanism caused it.

<details>
<summary>How to distinguish the two fits</summary>

The frozen fit keeps `mu`, `sigma`, loadings, `k`, and threshold. Mapping one later row does not move those coefficients.

The refit fit rebuilds the same recipe from the selected rows. Putting bulk later data into the fit can move every score, loading, and threshold.
</details>

## 4. Second pass: revise and explain

Return to the same row and revise the observation:

- Did the row move from inside to outside or remain outside?
- Did `k` or threshold change?
- Did the top contributor remain the same?
- Does the frozen or refit result match caller-impact evidence?

A changed status can support the frozen-versus-refit distinction. It does not, by itself, identify a root cause.

## When you are done

You are complete when you can:

- State that two models were compared, not one model changed in place.
- Cite one fingerprint, threshold, and status from the report.
- Explain at least one coefficient or status change.
- Name one remaining uncertainty and one next check.
