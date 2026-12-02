# The data path

The best way to learn the stack is to follow one request from load generation to a report row.

## The complete path

```mermaid
flowchart TD
    L[k6 request plan] --> F[FastAPI demo service]
    F --> M[Prometheus metrics]
    F --> T[OTLP trace and metric push]
    T --> C[OpenTelemetry Collector]
    C --> P[Prometheus]
    M --> P
    N[node-exporter] --> P
    P --> G[Grafana]
    P -->|query_range| Q[Python CLI or notebook]
    Q --> S[PCA model]
    S --> R[Plots and summary, scores, run manifest]
```

## 1. k6 creates work

[k6](../../load/load.js) sends HTTP requests to the demo app. In the default profile:

- `constant-arrival-rate` controls the intended request pattern.
- A sine-shaped thinning pattern gives request rate a slow 5-minute wave.
- Most requests call `/api/items`; the rest call `/api/work`.
- k6 checks whether a response was successful.

k6 does not calculate PCA. It makes user or synthetic service work so containers expose changing measurements.

## 2. FastAPI performs the request

The core demo application is [app/main.py](../../app/main.py).

For a request, it:

1. Measures request start and finish time.
2. Tracks requests in flight.
3. Applies configured latency, CPU, error, retry, or dependency faults.
4. Returns a response.
5. Updates Prometheus counters and histograms.

See [Demo services and load](demo-services-and-load.md) for the application and fault model.

## 3. Metrics enter Prometheus

The demo app exposes `/metrics` in Prometheus format. The demo app also pushes OpenTelemetry metrics to the collector.

Prometheus:

- Pulls the native `/metrics` endpoint.
- Pulls node-exporter host metrics.
- Pulls collector-re-exported metrics.
- Stores labeled time series.
- Answers range queries from its HTTP API.

Native Prometheus and OTel paths can expose different metric names, but each PromQL query should produce one analysis column.

## 4. Grafana shows live evidence

Grafana is connected to Prometheus through a provisioned datasource:

- [prometheus.yml](../../config/grafana/provisioning/datasources/prometheus.yml)
- [dashboards.yml](../../config/grafana/provisioning/dashboards/dashboards.yml)

Grafana uses PromQL panels to show request rate, latency, CPU, memory, dependency, queue, and fault state. The learner should distinguish the live chart from the later reconstruction score.

## 5. Python asks for a time window

The Python CLI or notebook calls Prometheus `/api/v1/query_range` for a start time, end time, and query step.

One PromQL expression in [prom.py](../../src/sre_pca/prom.py) becomes one descriptor column:

- `req_rate`
- `error_ratio`
- `lat_p95`
- `app_cpu`
- `inflight`

The [run lifecycle](run-and-report-lifecycle.md) explains how a run manifest chooses the start and end window.

## 6. The analysis aligns and scores rows

The [analysis package](python-and-analysis.md):

1. Aligns query results by UTC timestamp.
2. Drops sparse columns and fills only short gaps.
3. Standardizes values using a baseline.
4. Fits PCA directions on that baseline.
5. Reconstructs each row.
6. Adds the squared residuals.
7. Compares reconstruction error with a training threshold.

The result is a row of evidence, not a root-cause conclusion.

## 7. Reports preserve the evidence

The CLI writes:

- `pca_scree_scatter.png`
- `recon_error.png`
- `raw_metrics.png`
- `scores.csv`
- `summary.json`
- A run manifest under `reports/runs/`

Use [Report anatomy](../reports/report-anatomy.md) to trace one score back to the original run and raw measurement.
