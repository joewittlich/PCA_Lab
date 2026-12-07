# Glossary

This glossary defines the canonical learner-facing term and notes implementation names where they differ.

## Learning and evidence

### Measurement

A raw or derived numeric value with units at a specific time.

Examples include requests per second, seconds of latency, fractions of CPU, and memory in megabytes.

### Metric

A Prometheus time series. A metric can be an application counter, histogram, gauge, or node value.

### Feature

A measurement or derived series supplied to the PCA model. The implementation also calls these **descriptors**.

### Descriptor

The implementation name for a feature. A Prometheus expression in `prom.py` creates a descriptor column in the analysis data.

Examples include `req_rate`, `lat_p95`, `app_cpu`, and `db_query_p95`.

### Sample

One aligned row of measurements at one UTC timestamp.

### Chapter

A named interval in a run, such as `baseline`, `latency`, or `recovery-latency`. A chapter can represent a baseline, fault, regime, recovery, or unlabeled tail.

The manifest stores chapter start and end times. It also records the fault or regime plan.

### Run

One load and scenario window identified by a run ID.

Ordinary local runs use a UTC ID such as `20261128T210537Z`. An isolated batch run uses the
same descriptive central label for its manifest and Prometheus `run_id`, for example
`all-running-20261202-module5-tide-20261203T020713Z-0`.

Grafana and lesson text display local computer time. Saved JSON keeps the exact UTC instant.

## Baselines and evaluation

### Baseline

Known-normal rows used to fit PCA scaling and directions.

The analysis can choose a manifest baseline, named chapters, an explicit baseline length, the period before the first fault, or the first fraction of the window.

### Held-out normal

Unlabeled samples outside the training baseline and outside the fault evaluation window. These samples estimate false flags in ordinary held-out data.

### Recovery row

A sample after a fault label clears. Recovery samples can retain the effect of a one-minute Prometheus rate window or a lingering service change.

### After-run sample

A sample later than the scenario end. The analysis reports these separately in `after_run`.

## PCA

### Principal component

A direction of variation learned from standardized baseline measurements. The first component points in the direction with the most baseline spread. Later components are at right angles to earlier components and explain remaining variation.

### Loading

A measurement's weight on a principal component. A loading does not by itself prove that the measurement caused an incident.

### Component score

A sample's coordinate along a learned principal component. The lab can use component scores to view samples in PC1/PC2 space or to reconstruct a sample.

### Reconstruction

The sample estimated from the standardized principal components the model kept.

### Residual

The difference between a standardized measurement and its reconstructed value.

### Reconstruction error

The sum of squared residuals across features. The implementation calls this **SPE** or squared prediction error.

The unit is standardized squared distance, not seconds, requests per second, or megabytes.

### Anomaly threshold

The reconstruction-error value that separates the flagged and unflagged samples.

The default lab threshold is the 99th percentile of reconstruction error on the training baseline. It is not a universal production limit.

### Score

The reconstruction-error value and anomaly flag for one sample.

The score is evidence for investigation. It does not establish the cause or the service impact.

### Top contributor

The feature with the largest squared residual for a flagged sample.

Verify the raw measurement and ask what other evidence explains it.

## Service and observability terms

### In-flight

Requests that an application has started but has not finished.

The dashboard gauge is `http_requests_in_flight`. Analysis columns derived by the Prometheus one-minute average include `inflight` or `user_inflight`.

### Latency

The time needed to complete a request or dependency call.

The lab uses seconds. Histogram percentiles are labeled `p50`, `p95`, or `p95 latency`.

### Error ratio

The fraction of HTTP responses with a selected error status.

It is not a count. For example, a 0.20 error ratio means 20% of the counted responses were errors.

### Request rate

The number of requests completed per second.

The implementation uses a Prometheus `[1m]` rate in many expressions, so a point can continue to reflect traffic from the previous minute after a fault is cleared.

### Fault

An injected state or action that changes service behavior, such as latency, CPU, or HTTP error rate.

Faults are recorded by the `demo_fault_active` metric and run-manifest events.

### Regime

A healthy or scheduled operating state that is not necessarily a fault. Examples include busy traffic, a quiet level, or a morning batch.

### Baseline rule

A summary field that explains how training rows were selected. Current values include `manifest`, `chapters`, `baseline_minutes`, `first_fault`, and `first_fraction`.
