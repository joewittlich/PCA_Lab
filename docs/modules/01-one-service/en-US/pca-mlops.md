# From a PCA experiment to an on-call tool

**Type:** Operational follow-up
**Related lesson:** [Module 1](../README.md)
**Audience:** Learners comparing or releasing detector evidence

Machine learning operations, or MLOps, covers how a team trains, tests, releases, and monitors a model. This lab already records experiment times, runs an analysis, and exposes an optional live score. Use the exercises below to decide which steps to automate and which decisions need a person to review the evidence. [Google Cloud MLOps guide](https://cloud.google.com/architecture/mlops-continuous-delivery-and-automation-pipelines-in-machine-learning)

## Connect each lesson to an operational task

| Activity | What to automate | What a person reviews |
|---|---|---|
| [Math practice](pca-math.md) and [starter notebook](../../../../notebooks/sre_pca_starter.ipynb) | Check a small fixed input and its expected scores. Run the existing notebook test in continuous integration. | Confirm the feature units, the scaling, and the point at which a missing input should stop scoring. |
| [Lesson 1: single faults](../lesson-1-single-faults.md) | Save the run manifest, settings, reports, and evaluation results together. Compare the same run when the model code changes. | Check that the baseline covers healthy loaded traffic and that the detector sees each expected change. |
| [Lesson 2: combined faults](../lesson-2-combined.md) | Compare candidates over the same time windows. Record flags in healthy gaps, missed incidents, and delay to the first flag. | Check the lingering memory change and the effect of using a full-run seasonal estimate. Decide whether the comparison represents a live detector. |
| [Offline handoff](../../00-first-on-call/en-US/index.html#guide) | Put the score, its timestamp, request success, and latency on one dashboard. Include a runbook or handoff link. | Confirm user impact and choose a response. Give the next responder one observation, one uncertainty, and one check. |
| [Direction prediction](../../00-first-on-call/en-US/direction.html) | Track raw traffic and capacity alongside reconstruction error. | Decide how to respond to high traffic even when the detector score is low. |
| [Fault in training data](../../00-first-on-call/en-US/training.html) | Screen candidate training windows against fault labels and known incident times. Compare the candidate with the current model on the same later data. | Decide whether the window represents healthy traffic and whether the candidate earns a release. |
| [Repeated readings](../../00-first-on-call/en-US/readings.html) | Check missing values, query row age, source freshness, and repeated readings. Use an independent traffic counter or logs where available. | Distinguish a steady service from a stalled data source. Investigate missing telemetry before trusting a low score. |
| [CPU and traffic benchmark](../../../../src/sre_pca/README.md#reproduce-the-detector-comparison) | Track results for both per-metric limits and PCA on the same fixed input. Keep a copy of the settings and counts. | Decide whether the difference in detection justifies operating a model. |

## Start with the tools the lab already uses

1. **Record the run.** Save the run manifest and report. Record the code revision, source and time bounds, feature names and units, query step, settings such as `--k` and `--quantile`, and the location of the input data. A manifest records the run window. A later query can fail after Prometheus data expires, so keep a fixed data snapshot where retention and access rules allow it. A report gives evidence about a run. To reload the same model, also keep the fitted scales, directions, and threshold.
2. **Test a candidate.** Use the repository's default tests as a first check. A GitHub Actions workflow could run `uv run --locked pytest -q` on changes. Add a comparison on a separate, later healthy window and known incident windows. Compare flags in healthy periods, distinct incidents missed, and time to the first flag. Use only data available by the time of each score when testing real-time behavior. [GitHub Actions guide for Python](https://docs.github.com/en/actions/tutorials/build-and-test-code/python)
3. **Release a version.** Save a versioned copy of the fitted model, the code and environment needed to load it, and its evaluation. With more experiments, MLflow Tracking can store parameters, metrics, and artifacts. Its Model Registry can assign an alias such as `champion` to an approved version. A scoring application must explicitly load that alias or version. The lab's current exporter fits from recent Prometheus data, so using a saved model would require a change to the exporter. [MLflow Tracking](https://mlflow.org/docs/latest/ml/tracking/) · [MLflow Model Registry](https://www.mlflow.org/docs/latest/registry/) · [scikit-learn model persistence](https://scikit-learn.org/stable/model_persistence.html)
4. **Monitor the data and the service.** A Prometheus recording rule can calculate `time() - sre_pca_last_scored_timestamp_seconds` after the first score. Treat zero as a separate state. Monitor scrape health and missing metrics too. A recent score gives the time of a complete query row. The repeated-reading lesson shows why it cannot establish that each sensor has new data. In Grafana, put score age and raw service indicators next to the score. Use user impact and the response policy when deciding whether to page. [Prometheus recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
5. **Review changes and keep a way back.** A new traffic pattern can change model inputs or score distributions. Investigate changes to the service or instrumentation. A scheduled job can train a candidate and collect results. Require a comparison with the current model before approval. Score with both versions for a trial period and keep the previous approved version available. If a new version misses agreed checks, switch the scoring process back and verify its output and data quality.

## Practice a release decision

Suppose a candidate flags fewer healthy samples but misses a fault the current model caught. The request-success alert still detected it. With a partner, one person proposes a release and the other asks for evidence. Working alone, write both sides. Decide whether to keep testing, release, or keep the current model. Name who decides, what result would change the decision, and how you would verify a rollback.

At the end, identify one check a routine job could run and one situation that needs on-call judgment. Then return to [the PCA guide](pca-method.md) to review what the score measures.
