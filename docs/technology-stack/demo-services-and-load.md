# Demo services and load

The lab uses small applications that are easier to observe than a real distributed service.

They demonstrate useful failure mechanics:

- A request can become slow.
- CPU work can compete with request handling.
- A dependency can reject, delay, lock, or fail.
- Work queues can grow.
- A scheduled job can be healthy or ill.

## The core demo application

[app/main.py](../../app/main.py) is a FastAPI application.

It provides:

- `/api/items` for a request path that can call the database
- `/api/work` for a request path that can call the external service or perform local work
- `/healthz` for container health
- `/metrics` for Prometheus output
- `/fault` for reading runtime fault state
- `/fault/<kind>` for toggling a fault

FastAPI receives an HTTP request and runs an application function that may use a thread pool or wait for a dependency.

## Prometheus metrics

The application exports counters, gauges, and histograms with `prometheus_client`.

| Metric family | Meaning |
|---|---|
| `http_requests_total` | Completed requests grouped by endpoint, method, and status |
| `http_request_duration_seconds` | Histogram of request duration |
| `http_requests_in_flight` | Requests currently inside the application |
| `process_cpu_seconds_total` | Process CPU time counter |
| `process_resident_memory_bytes` | Process resident memory |
| `demo_fault_active` | Whether a fault type is active |

Prometheus transforms counters into rates and histograms into percentiles.

## k6 load

[load/load.js](../../load/load.js) is the default load profile.

k6 uses a constant-arrival-rate scenario. It generates roughly 70/30 proportions:

- `/api/items`
- `/api/work`

A sine-shaped thinning pattern creates a slow 5-minute wave. The offered request rate is not perfectly constant.

The main variables are:

- `LOAD_DURATION`
- `LOAD_RPS`
- `LOAD_WAVE_PERIOD_S`

Other load scripts cover daily regimes and the morning pipeline.

## Runtime faults

Runtime faults are separate from normal application logic.

Examples include:

- Latency
- CPU burn
- HTTP error rate
- Retries
- Downstream timeout
- Memory leak
- Database scan or lock
- External latency or errors
- Breaker state

The fault endpoints update shared in-process state and publish active gauges.

The scenario script records which fault or regime was turned on and the time it started or ended.

## One request example

A `/api/items` request can:

1. Apply latency or an injected HTTP error.
2. Call the database in the dependency stack.
3. Wait for a pool slot or return a database failure.
4. Return JSON or an HTTP error.
5. Update the request duration and counter metrics.

The learner can see:

- The HTTP response in k6 or Grafana
- Latency and in-flight state in Grafana
- Fault state in the scenario timeline
- Reconstruction error in the Python report

## Supporting stacks

### Module 2

The database and external services model:

- A slow or locked query
- A black-box dependency
- Retry and breaker behavior

The demo app's external metrics come from the caller, not from the external service itself.

### Module 4

The morning stack represents a start-of-day pipeline:

```mermaid
flowchart LR
    B[Batch producer] --> Q[Queue]
    Q --> W[Worker]
    W --> S[Internal store]
    S --> X[Sync]
    X --> F[Black-box files]
    C[Catalog] --> S
    O[Checkout] --> S
    O --> F
    A[Auth] --> C
    A --> O
```

The pipeline adds queue depth, locks, pool waits, disk state, sync errors, authentication, and user-facing status codes.

## What the learner should inspect

Begin with a service question:

- Did requests finish successfully?
- Did request time increase?
- Did capacity or queue state change?
- Did one dependency move differently from the caller?
- Was the same pattern ordinary in a named regime?

Use raw evidence before the PCA result. Use PCA to choose where to look next.
