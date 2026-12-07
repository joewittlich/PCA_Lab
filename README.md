# SRE PCA Lab

PCA Lab is a local, vendor-agnostic learning platform for investigating service behavior with principal component analysis (PCA) and reconstruction error.

PCA finds directions in which service measurements vary together. Keeping a few directions summarizes many measurements. The error left after reconstruction can flag an unusual combination of values. The lab adds operational context so learners can decide what a score adds to request success, latency, capacity, dependencies, and pipeline evidence.

The repository is for learning and controlled experiments, not for assuming that an anomaly score is a root-cause answer.

## Start here

Choose the shortest path that matches your goal:

- **Practice a handoff without Docker:** [Module 0: first on-call exercise](docs/modules/00-first-on-call/en-US/index.html)
- **Run the first live lesson:** [Live quick start](docs/start/quickstart.md)
- **Analyze without Docker:** `./scripts/lab.sh synthetic`
- **Choose from all learning options:** [Documentation home](docs/README.md)
- **Open a browser lesson site:** [Module 1](docs/modules/01-one-service/index.html), [Module 2](docs/modules/02-dependencies/index.html), [Module 3](docs/modules/03-regimes/index.html), [Module 4](docs/modules/04-morning/index.html), [Module 5](docs/modules/05-boundaries/index.html)
- **Open the browser documentation root:** [docs/index.html](docs/index.html)
- **Understand PCA and reconstruction error:** [PCA for a new SRE](docs/modules/01-one-service/en-US/pca-method.md)
- **Read a result:** [Report anatomy](docs/reports/report-anatomy.md)
- **Understand the infrastructure:** [Technology stack](docs/technology-stack/README.md)

## Two passes through a result

Every lesson follows the same learning pattern:

1. **Observe and ask.** Record a run ID, local timestamp, raw measurement, units, and an initial explanation or question.
2. **Choose help.** Open a hint or method page only when it answers a question raised by the observation.
3. **Revisit and explain.** Return to the same run and measurement. Revise the explanation, identify supporting evidence, name uncertainty, and state the next check.

Use [Choose an experience](docs/start/choose-an-experience.md) if you need help selecting a lesson.

## Live quick start

Complete [live prerequisites](docs/start/live-prerequisites.md), then start Module 1:

```bash
./scripts/lab.sh up
./scripts/lab.sh status
./scripts/lab.sh load 40m 20
```

In a second terminal:

```bash
./scripts/lab.sh scenario
```

When the scenario prints `scenario done`, analyze the recorded run:

```bash
./scripts/lab.sh analyze --source prometheus --run latest
```

PowerShell equivalents use `.\scripts\lab.ps1` in place of `./scripts/lab.sh`.

The complete two-pass lesson is [Module 1, lesson 1: single faults](docs/modules/01-one-service/lesson-1-single-faults.md).

Useful URLs:

| Service | Address |
|---|---|
| Grafana | http://localhost:3000 |
| Prometheus | http://localhost:9090 |
| Demo app API | http://localhost:8000/docs |
| Demo app metrics | http://localhost:8000/metrics |
| OTel Prometheus export | http://localhost:8889/metrics |

Default login for Grafana is `admin` / `admin`.

## Modules

| Module | Learning question | Lessons |
|---|---|---|
| [Module 1: one service](docs/modules/01-one-service/README.md) | How do known faults appear in one service? | [Single faults](docs/modules/01-one-service/lesson-1-single-faults.md), [Combined faults](docs/modules/01-one-service/lesson-2-combined.md) |
| [Module 2: dependencies](docs/modules/02-dependencies/README.md) | Where does a dependency failure appear? | [Where it sits](docs/modules/02-dependencies/lesson-1-where-it-sits.md), [Wave and breaker](docs/modules/02-dependencies/lesson-2-wave-and-breaker.md) |
| [Module 3: regimes](docs/modules/03-regimes/README.md) | Is a healthy operating level or repeated job incident-like? | [Busy day](docs/modules/03-regimes/lesson-1-busy-day.md), [The job](docs/modules/03-regimes/lesson-2-the-job.md) |
| [Module 4: the morning](docs/modules/04-morning/README.md) | Which pipeline hop explains a user-facing symptom? | [The job](docs/modules/04-morning/lesson-1-the-job.md), [Three hops](docs/modules/04-morning/lesson-2-three-hops.md), [Overlapping morning](docs/modules/04-morning/lesson-3-overlapping-morning.md), [Sort chaos](docs/modules/04-morning/lesson-4-sort-chaos.md) |
| [Module 5: frozen boundaries](docs/modules/05-boundaries/README.md) | How can two models assign different statuses to the same service reading? | [Saved comparison](docs/modules/05-boundaries/en-US/saved-comparison.html), [Frozen versus refit](docs/modules/05-boundaries/lesson-1-frozen-boundary.md), [Archetypes and diversity](docs/modules/05-boundaries/lesson-2-archetypes-diversity.md), [Traffic profiles](docs/modules/05-boundaries/lesson-3-traffic-profiles.md) |

The live scripts require Docker only for live and scenario exercises. Synthetic and offline tests do not.

## Reports and evidence

A live analysis writes:

- `reports/recon_error.png`
- `reports/raw_metrics.png`
- `reports/pca_scree_scatter.png`
- `reports/scores.csv`
- `reports/summary.json`
- `reports/runs/<run_id>.json`

Use [Report anatomy](docs/reports/report-anatomy.md) to map these artifacts to a learner question.

Grafana and lesson pages display the local time on the computer running the lab. Ordinary runs use UTC
IDs. Isolated batch runs use descriptive central run labels. Saved JSON keeps the exact instant and
run label needed to reopen central data.

## Recorded and browser-only learning

[The first-on-call Module 0 exercise](docs/modules/00-first-on-call/en-US/index.html) uses a browser and recorded evidence. It also includes facilitator and review material.

The browser report reader accepts `scores.csv` or `summary.json` selected by the learner. Use [recorded exercise review notes](docs/modules/00-first-on-call/en-US/README.md) for facilitation and translation review.

## Reference

- [Glossary](docs/concepts/glossary.md)
- [Command reference](docs/reference/commands.md)
- [Troubleshooting](docs/reference/troubleshooting.md)
- [Live prerequisites](docs/start/live-prerequisites.md)
- [Analysis package guide](src/sre_pca/README.md)
- [MLOps guide](docs/modules/01-one-service/en-US/pca-mlops.md)

## Offline and live checks

```bash
uv run sre-pca --source synthetic
uv run pytest -q
```

The default tests are offline. Live tests are opt-in and require their matching stack:

```bash
./scripts/lab.sh test-short
./scripts/lab.sh test-dependencies
```

PowerShell users can substitute `.\scripts\lab.ps1 test`, `test-short`, or `test-dependencies`.

## Build saved datasets

You do **not** need to run a live scenario for every learner or every lesson. Build a set of run manifests
and reports once, retain the Prometheus time series, and reuse those run IDs in notebooks, browser
exercises, and facilitation sessions.

Preview a repeatable couple-hours dataset set:

```bash
uv run sre-build-datasets --preset couple-hours --dry-run
uv run sre-build-datasets --preset couple-hours
```

Use `--preset all` for every live scenario, `--profile` for an explicit job list, or
`--resume latest` to continue an interrupted ledger.

Choose one execution model:

| Mode | Command | Tradeoff |
|---|---|---|
| Sequential | `--preset couple-hours` | Lowest resource use; one stack at a time |
| Isolated parallel | `--preset module-5 --isolated --parallel 2` | Multiple isolated stacks; more CPU, RAM, and ports |
| Parallel plus central storage | add `--collector-mode remote-write` or `federation` | One run-labeled central dataset while source stacks remain isolated |

Parallel execution reduces total wall-clock time; it does not shorten an individual scenario.
See the [live quick start](docs/start/quickstart.md) for full, compressed, and parallel examples.

## Repository layout

```text
app/                     FastAPI demo service
config/                  Prometheus, Grafana, and OTel configuration
docs/                    Learner, module, concept, report, and reference documentation
load/                    k6 load profiles
notebooks/               Starter and module notebooks
scripts/                 Bootstrap and lab wrappers
services/                Module 2 and Module 4 supporting services
src/sre_pca/             Analysis, run, scenario, and exporter implementation
tests/                   Offline and live pytest coverage
reports/                 Generated reports and run manifests
```

## Optional live score

The live exporter fits PCA on recent data and publishes a Prometheus score. It is an experiment in MLOps and alert evidence, not a complete production service.

```bash
uv run sre-pca-exporter
```

Enable the optional `sre-pca-anomaly` scrape job in [Prometheus configuration](config/prometheus/prometheus.yml), reload Prometheus, and open the PCA anomaly score panel in Grafana. Review [the exporter guide](src/sre_pca/README.md) before interpreting a live score.
