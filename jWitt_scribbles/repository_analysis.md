# Repository Analysis: PCA Lab

## What It Does

PCA Lab is an educational, local SRE sandbox for demonstrating PCA-based reconstruction-error anomaly detection.

It provides:

- A FastAPI demonstration application that emits request, latency, error, CPU, memory, dependency, and queue metrics.
- Injected fault scenarios for latency, CPU burn, errors, retries, timeouts, memory leaks, dependency failures, and morning-pipeline behavior.
- Prometheus, Grafana, OpenTelemetry, node-exporter, and k6 load generation.
- Python analysis that:
  - queries Prometheus or generates synthetic data;
  - standardizes and fits PCA;
  - computes reconstruction/SPE error;
  - exports plots, CSV, and JSON;
  - records named scenario chapters and replayable run manifests.
- Jupyter notebooks and browser-only recorded exercises.
- Offline, synthetic, live-stack, and live-scenario tests.

The intended learning pattern is to observe a live or recorded result, choose a hint or explanation, and then return to the same timestamp and measurements to revise the explanation.

## Main Components

### Lab infrastructure

- [docker-compose.yml](/repos/PCA_Lab/docker-compose.yml): core demo-app stack with Prometheus, Grafana, OpenTelemetry Collector, node-exporter, and k6.
- [docker-compose.dependencies.yml](/repos/PCA_Lab/docker-compose.dependencies.yml): database and black-box dependency exercises.
- [docker-compose.morning.yml](/repos/PCA_Lab/docker-compose.morning.yml): larger morning pipeline with batch, queue, worker, store, sync, auth, catalog, checkout, and files services.
- [Prometheus configuration](/repos/PCA_Lab/config/prometheus): scrape and feature definitions.
- [Grafana dashboards](/repos/PCA_Lab/config/grafana/dashboards): operator-facing views for individual, dependency, and morning scenarios.
- [OTel configuration](/repos/PCA_Lab/config/otel/collector.yaml): vendor-neutral telemetry collection.

### Demo application

- [app/main.py](/repos/PCA_Lab/app/main.py): FastAPI service, Prometheus metrics, OpenTelemetry setup, runtime fault endpoints, and synthetic dependency behavior.
- [services](/repos/PCA_Lab/services): independent implementations for the database, external service, and morning pipeline.

The application is deliberately rich enough to expose several distinct failure signatures while remaining runnable on a normal laptop.

### Analysis package

- [core.py](/repos/PCA_Lab/src/sre_pca/core.py): preprocessing, baseline selection, PCA fitting, reconstruction error, inverse projection, and chapter reporting.
- [prom.py](/repos/PCA_Lab/src/sre_pca/prom.py): PromQL definitions and Prometheus range queries.
- [cli.py](/repos/PCA_Lab/src/sre_pca/cli.py): end-to-end command-line analysis and report generation.
- [runs.py](/repos/PCA_Lab/src/sre_pca/runs.py): UTC run IDs, local-time display, load/scenario manifests, and replayable analysis windows.
- [scenario.py](/repos/PCA_Lab/src/sre_pca/scenario.py): timed fault profiles and named chapters.
- [synthetic.py](/repos/PCA_Lab/src/sre_pca/synthetic.py): deterministic offline metrics.
- [benchmark.py](/repos/PCA_Lab/src/sre_pca/benchmark.py): demonstrates why PCA can detect relationship faults missed by per-metric bounds.
- [exporter.py](/repos/PCA_Lab/src/sre_pca/exporter.py): experimental Prometheus exporter for live PCA scores.
- [entropy.py](/repos/PCA_Lab/src/sre_pca/entropy.py) and [chaos_judge.py](/repos/PCA_Lab/src/sre_pca/chaos_judge.py): deterministic chaos mechanism selection and outcome judging.

### Learner interfaces

- [scripts/lab.sh](/repos/PCA_Lab/scripts/lab.sh) and [scripts/lab.ps1](/repos/PCA_Lab/scripts/lab.ps1): cross-platform setup and experiment commands.
- [Makefile](/repos/PCA_Lab/Makefile): Unix shortcuts.
- [notebooks](/repos/PCA_Lab/notebooks): guided and recorded-data notebooks.
- [docs](/repos/PCA_Lab/docs): lesson sequences, PCA explanation, worked examples, and MLOps discussion.
- [docs/first-on-call/en-US](/repos/PCA_Lab/docs/first-on-call/en-US): browser-only incident exercise.
- [reports](/repos/PCA_Lab/reports): generated analysis artifacts and run manifests.

## Strengths

1. **Strong teaching structure**

   The repository emphasizes timestamps, raw measurements, units, uncertainties, and revisiting the same evidence. It avoids presenting anomaly scores as automatically meaningful answers.

2. **Reproducible experiment windows**

   Run manifests connect load and scenario events to exact UTC run IDs, while preserving local timestamps for learner-facing views.

3. **Good separation of concerns**

   PCA logic, Prometheus querying, scenario execution, report generation, and infrastructure are mostly separate and reusable.

4. **Multiple layers of use**

   Learners can use Docker plus Grafana, the CLI, synthetic data, notebooks, or a browser-only recorded report.

5. **Broad offline test coverage**

   The offline suite covers PCA behavior, baselines, manifests, chapter selection, dependencies, regimes, mornings, entropy, and report generation.

6. **Cross-platform setup**

   Both PowerShell and shell workflows install dependencies, start stacks, run load, inject faults, analyze results, and stop experiments.

7. **Traceable results**

   Analysis writes the threshold, selected PCs, baseline, fault intervals, chapter results, raw metrics, scores, and plots. The baseline and feature set are explicitly reported.

8. **Realistic caveats**

   The code and documentation distinguish normal regimes from injected faults and warn learners that missed flags, surprising scores, and ambiguous mechanisms can still support useful learning.

## Weaknesses

1. **PCA is only one anomaly heuristic**

   A 99th-percentile baseline threshold is useful for teaching but not robust production logic. It has no drift detection, calibrated operating-point management, or uncertainty estimate.

2. **Baseline quality is crucial and manually selected**

   The system supports first-fraction, manifest, chapter, and fault-aware baselines, but poor baseline choices can dominate every result. It deliberately has no universally correct answer.

3. **Stationarity assumptions are strong**

   Linear reconstruction is sensitive to daily cycles, regimes, load waves, and changing service behavior. STL or profile deseasonalization helps, but is optional and not validated automatically.

4. **Limited model diagnostics**

   It reports top residual contributors and loadings, but there is no clear confidence interval, residual-sign breakdown, drift status, or model-age indicator.

5. **Live tests are not part of the default suite**

   The normal test command excludes live-stack markers. This can allow packaging or offline logic to pass even if Docker wiring or Prometheus queries are broken.

6. **No CI workflow is visible**

   There is no `.github/workflows` directory. Automated validation appears local-only unless maintainers add an external pipeline.

7. **Operational runtime complexity**

   The repository now spans four Compose configurations and a large set of services. Resource use, port collisions, overlapping stacks, and inter-module setup require careful sequencing.

8. **Large or tightly coupled application code**

   [app/main.py](/repos/PCA_Lab/app/main.py) contains fault state, metrics, HTTP behavior, dependency calls, breakers, and CPU/memory simulation in one file. This is effective for a lab but difficult to reuse independently.

9. **Experimental live exporter is not a complete MLOps system**

   [exporter.py](/repos/PCA_Lab/src/sre_pca/exporter.py) can publish live scores, but refitting is simplistic and it does not persist models, validate data quality, version fits, or provide alert lifecycle management.

10. **The worktree is heavily modified**

    The current branch is `module4`, with numerous uncommitted modifications and new morning-pipeline and chaos files. This branch appears to be active feature work rather than a clean released baseline.

## Validation Performed

- Offline tests: **84 passed, 3 live tests deselected**.
- Ruff: **all source and test checks passed**.
- No Docker stack was started for this analysis, so the live Grafana and scenario paths were not exercised.
