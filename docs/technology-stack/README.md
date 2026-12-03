# Infrastructure and technology stack

Use this section to understand how the lab turns traffic into observable measurements, reports, and PCA scores.

The [live prerequisites](../start/live-prerequisites.md) already provide an adequate setup path. The bootstrap scripts install missing tools, Docker Compose runs the application stack, and uv creates the Python environment. This page explains what those tools do and why they are used.

## Choose a topic

| Question | Read |
|---|---|
| How do all the pieces fit together? | [The data path](data-path.md) |
| What are Docker and Docker Compose? | [Docker and Compose](docker-compose.md) |
| How do requests, faults, k6, and services work? | [Demo services and load](demo-services-and-load.md) |
| How do metrics and traces reach Prometheus and Grafana? | [Telemetry and observability](telemetry-and-observability.md) |
| How does Python pull data and calculate PCA? | [Python and analysis](python-and-analysis.md) |
| How does one run remain traceable? | [Run and report lifecycle](run-and-report-lifecycle.md) |
| How can many runs be collected without repeated setup? | [Run and report lifecycle: parallel datasets](run-and-report-lifecycle.md#parallel-dataset-collection) |

## Start with the shortest picture

```mermaid
flowchart LR
    K[k6 load] --> A[Demo services]
    A -->|/metrics| P[Prometheus]
    A -->|OTLP| O[OpenTelemetry Collector]
    O -->|Prometheus metrics| P
    N[node-exporter] -->|host metrics| P
    P --> G[Grafana]
    P -->|HTTP query_range| Y[Python analysis]
    Y --> R[Plots, CSV, JSON, notebook]
```

The path has three kinds of components:

- **Work generators:** k6 sends requests.
- **Observation systems:** the demo services, node-exporter, OpenTelemetry Collector, Prometheus, and Grafana collect and show evidence.
- **Analysis systems:** Python and Jupyter retrieve measurements and calculate the PCA result.

## Setup is already separated

Setup belongs in [live prerequisites](../start/live-prerequisites.md), not in the infrastructure explanation:

- Git supplies source history and the repository files.
- Docker Desktop or Docker Engine runs containers.
- Docker Compose starts named services from YAML files.
- uv installs Python 3.12 and project dependencies.
- A `.venv` is available as a pip fallback.
- The lab scripts wrap repeated Docker, load, scenario, analysis, and test commands.

For a first run, follow the setup page first. Return here after seeing one container, one dashboard, or one `summary.json` and wanting to know what produced it.

## Repository structure

| Area | Role |
|---|---|
| [app/](../../app/) | Core FastAPI demo service |
| [services/](../../services/) | Module 2 and Module 4 supporting services |
| [docker-compose.yml](../../docker-compose.yml) | Core container stack |
| [docker-compose.dependencies.yml](../../docker-compose.dependencies.yml) | Database and external-service override |
| [docker-compose.morning.yml](../../docker-compose.morning.yml) | Morning-pipeline override |
| [load/](../../load/) | k6 traffic profiles |
| [config/](../../config/) | Prometheus, OTel, and Grafana configuration |
| [src/sre_pca/](../../src/sre_pca/) | Data retrieval, PCA, reports, manifests, and scenarios |
| [notebooks/](../../notebooks/) | Interactive analysis |
| [reports/](../../reports/) | Generated evidence and run manifests |

## Boundary of the lesson

The lab intentionally uses local containers and synthetic or recorded experiments. It is not a production deployment model.

It does not include:

- A production Kubernetes cluster
- A central log or trace warehouse
- A production model registry
- Multiple scenarios sharing one mutable service stack
- An automated paging decision
- Automatic replacement of SRE judgment
