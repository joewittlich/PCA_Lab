# Docker and Docker Compose

Docker and Docker Compose package the lab so it behaves consistently on Windows, macOS, Linux, and WSL 2.

Before reading this page, complete [live prerequisites](../start/live-prerequisites.md).

## Docker basics

A **container** is an isolated process that uses an image as its starting filesystem.

An **image** is a reproducible set of files and process settings. This repository builds local demo images and uses published images for Prometheus, Grafana, OTel, node-exporter, and k6.

Docker Desktop or Docker Engine provides the container runtime. Docker Compose starts groups of containers together.

## Docker Compose

The base file is [docker-compose.yml](../../docker-compose.yml).

It declares core services:

- `demo-app`
- `otel-collector`
- `prometheus`
- `node-exporter`
- `grafana`
- `k6`

Compose also creates:

- A private container network
- The Prometheus and Grafana volumes
- Host port publishing

Containers use service names rather than fixed IP addresses. For example, the demo app sends metrics to `otel-collector:4318`, and Prometheus scrapes `demo-app:8000`.

## Core stack

| Service | Role |
|---|---|
| `demo-app` | FastAPI service and fault control |
| `otel-collector` | Receives OTLP and re-exports metrics |
| `prometheus` | Scrapes, stores, and queries time series |
| `node-exporter` | Exposes Linux host or container-VM metrics |
| `grafana` | Displays provisioned dashboards |
| `k6` | Optional load generator |

The `k6` service uses a Compose profile. It does not start unless a load command requests it.

## Module 2 override

[docker-compose.dependencies.yml](../../docker-compose.dependencies.yml) adds `db` and `external`.

It changes the demo app environment so `/api/items` calls the database and `/api/work` calls the external service.

Use `up-dependencies` to read this file together with the core file.

## Module 4 override

[docker-compose.morning.yml](../../docker-compose.morning.yml) adds the morning pipeline:

- `auth`
- `queue`
- `batch`
- `store`
- `worker`
- `files`
- `sync`
- `catalog`
- `checkout`

It also changes the Prometheus configuration and k6 environment so the morning metrics and catalog/checkout load are available.

## Ports

Compose publishes selected container ports on the computer running Docker.

| Host port | Container |
|---:|---|
| 3000 | Grafana |
| 9090 | Prometheus |
| 8000 | Demo app |
| 9100 | node-exporter |
| 4317 | OTel gRPC |
| 4318 | OTel HTTP |
| 8889 | Collector Prometheus export |

Copy `.env.example` to `.env` to change host ports. Update `APP_URL` and `PROM_URL` in the host shell when needed.

## Volumes

Compose creates Docker volumes for Prometheus and Grafana data.

- `down` stops the stack and keeps Prometheus and Grafana volumes.
- `nuke` deletes those volumes.

Preserve generated reports and run manifests before deleting Prometheus history.

## Docker Desktop and Linux hosts

On native Linux, node-exporter and containers observe the Linux machine directly.

On Docker Desktop, containers run inside the Docker Linux VM. node-exporter reports VM metrics, not Windows or macOS process resources directly.

## Common lifecycle

```bash
./scripts/lab.sh up
./scripts/lab.sh status
./scripts/lab.sh down
```

PowerShell uses `.\scripts\lab.ps1`.

Use [troubleshooting](../reference/troubleshooting.md) for engine, port, target, and stack-state problems.
