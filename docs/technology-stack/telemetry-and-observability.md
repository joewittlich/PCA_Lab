# Telemetry and observability

This lab uses Prometheus metrics, OpenTelemetry, Grafana, and optional traces. The first lesson primarily teaches metric analysis.

## Metric, log, trace

| Telemetry type | What it measures |
|---|---|
| Metric | A numeric value sampled over time |
| Log | A timestamped event or message |
| Trace | Work across one request or distributed call |

The demo app emits metrics now. The collector also receives traces, but the lab currently uses its debug exporter instead of storing them in a separate trace backend.

## Native Prometheus metrics

The demo app exposes `/metrics` using `prometheus_client`.

Prometheus scrapes that endpoint according to [prometheus.yml](../../config/prometheus/prometheus.yml).

Scraping means:

1. Prometheus opens the `/metrics` endpoint.
2. The endpoint returns labeled current values.
3. Prometheus stores samples with a timestamp and labels.

The global scrape interval is 5 seconds.

## OpenTelemetry

OpenTelemetry, or OTel, is a vendor-neutral telemetry API and pipeline.

The demo app can use OTLP over HTTP to send metrics and traces to [config/otel/collector.yaml](../../config/otel/collector.yaml).

The collector configuration defines:

- OTLP receivers on ports 4317 and 4318
- A memory limiter
- A batch processor
- A Prometheus exporter on port 8889
- A debug trace exporter
- A collector health check

Prometheus scrapes collector metrics on 8888 and 8889.

The core data path is mainly native metrics because the demo app also exposes `/metrics`. OTel provides an alternate pipeline and a connection point for another backend.

## Prometheus queries

Prometheus stores time series. A query may return:

- A gauge at one instant
- A counter converted to a rate
- A histogram used to calculate a percentile

[prom.py](../../src/sre_pca/prom.py) uses a one-minute lookback in expressions such as:

```text
rate(http_requests_total[1m])
```

After a fault clears, a rate or histogram calculation can still include old requests. Recovery samples can therefore remain elevated for a short period.

## Node exporter

node-exporter exposes Linux system metrics.

It provides CPU, load, memory, and filesystem values.

On Docker Desktop, node-exporter runs inside the Docker Linux VM. It does not describe the Windows or macOS host process directly.

## Grafana

Grafana is connected to Prometheus through [Prometheus provisioning](../../config/grafana/provisioning/datasources/prometheus.yml).

The dashboard provider reads JSON dashboards from [config/grafana/dashboards](../../config/grafana/dashboards).

Grafana shows:

- Raw or derived metrics
- Fault and chapter timelines
- Comparison windows
- Optional live PCA exporter output

The dashboard clock is the local time on the computer running the lab. Run IDs remain UTC.

## How the analyzer reads Prometheus

Python uses Prometheus HTTP `/api/v1/query_range`.

Each descriptor is one PromQL expression that should return one series.

[prom.py](../../src/sre_pca/prom.py) defines:

- The original 11 application descriptors
- Module 2 dependency descriptors
- Module 4 user-facing and hop descriptors

The result is aligned on UTC timestamps before PCA.

## First-pass evidence

At a timestamp, ask:

- Did request success or latency change for users?
- Did the resource or dependency change?
- Did the fault flag start or clear?
- Did the Prometheus rate still include older requests?
- Did node-exporter or the collector add a host effect?

Use [Report anatomy](../reports/report-anatomy.md) to connect the live view to the replayed score.
