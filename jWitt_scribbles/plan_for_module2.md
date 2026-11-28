# Plan: Module 2, dependencies

Module 2 is a new dependency topology and two new scenario profiles. Module 1 stays the one-service lab: the same default scenario, the same `--profile long` timeline, the same 11 descriptors, and the same dashboard.

The module has two questions, so it has two lessons. Lesson 1 answers where the cause sits: in the app's series, in a database series, or only in the client-side view of a black box. Lesson 2 answers what failing fast changes about the cascade from module 1. The 100% 5xx window, the latency near 1.5 seconds, and the in-flight climb while app CPU stays low are a caller that keeps waiting and retrying. Lesson 2 puts that shape next to a shorter run with the breaker on, and it moves the cause into the database.

`up-dependencies` once covers both lessons. Bring the module 1 stack down before that command. Leave it up between the two lessons.

## What each idea from the prep becomes

| Idea in the prep | Place it here |
|---|---|
| Failure waves, then retries that sometimes succeed | Lesson 2, in the fault path. Offered load stays the module 1 sine. |
| Circuit breaker, bulkhead, jitter, low attempt cap | Lesson 2's breaker chapter. The scenario turns them on at the start of that chapter. Module 1's `--profile long` still produces the long plateau. |
| Database with scan, lock, and pool faults | One small `db` service. `/api/items` calls it only when that service is configured. Lesson 1 has `db-scan` and `db-lock`. Pool saturation is part of `db-lock`. |
| Black-box external system | One small `external` service. `/api/work` calls it only when it is configured. Lesson 1 scrapes client-side latency and errors, not the inside of the box. |
| Cache, a real Postgres, diurnal plus Poisson load | Later. See `jWitt_scribbles/potential_module3_map.md` for the regime lesson. These two lessons stay readable with two extra containers. |
| Enable the PCA exporter | Shared follow-up for either module. The recorded `sre-pca --run latest` report is still the analysis. The exporter trains on the last 30 minutes and can treat a slow ramp as normal. |
| Memory panel | Already on the module 1 dashboard. The leak chapter does not need to be repeated for the panel to make sense. |
| Extend `DEFAULT_QUERIES` in place | A second feature set, selected with `--features`. The default stays the 11 columns the notebook, synthetic data, tests, and module 1 reports already assume. |
| Edit the module 1 lessons or `--profile long` | Leave them. Module 2 gets `docs/modules/02-dependencies/`, `--profile dependencies`, and `--profile dependencies-long`. |

## What stays as it is

`/api/items` keeps today's in-process pause when no database URL is set. `/api/work` keeps today's CPU loop when no external URL is set. The fixed 0.25 second retry backoff used by module 1 stays on that path. Module 2's jittered retries are a separate path that module 1 never turns on.

The module 1 stack, the 11 descriptors, `reports/runs`, the analyzer, and `docs/first-on-call/` stay shared. `docs/first-on-call/` is not folded into either module.

Both lessons use `load/load.js`. The rise and fall of lesson 2 are in the database fault: error probability and latency go up, some retries still succeed, then both ease. A bursty arrival script would move `req_rate` on its own, and module 1 already showed that request rate can win the residual contest. Duration is the only load argument that changes. Do not add a trailing script name in the requests-per-second position.

## Topology

Bring module 2 up with a Compose override, `.\scripts\lab.ps1 up-dependencies`, after the module 1 stack is down. The override adds `db` and `external` and mounts a Prometheus config that scrapes them. Module 1's `status` check stays "every current target is up," because those two jobs are not in the module 1 scrape file.

Switching back to module 1 means bringing this stack down and running the module 1 `up` again. The module 1 Prometheus file on disk stays unchanged. The override mounts a different file into the Prometheus container.

```
k6  ->  demo-app /api/items  ->  db        (query latency, lock wait, pool in use)
        demo-app /api/work   ->  external  (client latency and client error ratio only)
```

`db` is a small instrumented mock, not Postgres. Healthy mode is a short indexed-style query. Fault modes are:

- a full scan whose latency scales with a table-size parameter
- a lock that holds callers and fills the pool

That is enough to show poor query shape without operating a database. `sre-fault` can expose the lock and the pool as one lesson mode. A pool-only kind is optional for hand use. No chapter uses it alone.

`sre-fault` also grows kinds for external latency, external errors, and `breaker`. Existing fault kinds stay available and behave as they do in module 1.

The breaker and bulkhead exist so lesson 2 can fail fast:

- The breaker chapter starts with the breaker already open and the bulkhead in force. The lesson does not wait for a threshold to trip.
- While open, the app returns 503 without sleeping for the downstream call.
- The bulkhead is a semaphore on outbound calls. When it is full, the app fails fast instead of filling the thread pool.
- A half-open trial is internal behavior. The chapter clock does not depend on it.
- Both stay off unless the scenario sets `breaker`. Module 1 never sets that flag. Lesson 1 never sets it either. In lesson 2 it is off through `retry-wave` and on for the whole `breaker` chapter.

The wave and the breaker both fault the database, so the wider fit has `db_*` series that move. The black box stays in lesson 1.

## Descriptors

New descriptors, used only with `--features dependencies`:

- `db_query_p95`
- `db_lock_wait`
- `db_pool_used_frac`
- `external_lat_p95`
- `external_error_ratio`

The app's existing 11 stay in that set too, so one fit can see both the symptom and the dependency. A second fit with `--features app` is the module 1 view of the same window. `app` remains the default of `DEFAULT_QUERIES`.

Synthetic data, the notebook, the tests, and the recorded lesson evidence keep the 11 columns. A second synthetic fixture can grow later for the dependency set. It does not replace the current one.

## Dashboard

Grafana gets a second provisioned dashboard for this module. Both lessons use it. The module 1 dashboard stays as it is, including the request split, the injected error rate, the CPU and in-flight axes, the memory panel, and the fault state timeline.

Client retries still come from `GET /fault`. The lesson 2 scenario turns them on for `retry-wave` only.

## Lesson 1: where the cause sits

About 40 minutes. Profile: `dependencies`. Docs: `docs/modules/02-dependencies/lesson-1-where-it-sits.md`. A 10-minute baseline is enough for `baseline_rule=manifest`. The same rule as module 1 applies: about seven minutes of loaded samples before the first fault.

| Clock | Length | Chapter | What you compare |
|---|---|---|---|
| 0:00 | 10 min | baseline | Both dependencies healthy. Training window. |
| 0:10 | 5 min | db-scan | App fit stays inside the original 11. Dependency fit leads with a `db_*` series. |
| 0:15 | 3 min | recovery-scan | |
| 0:18 | 5 min | db-lock | Callers queue, app CPU stays low. Lock wait and pool in use move together. |
| 0:23 | 3 min | recovery-lock | |
| 0:26 | 5 min | external | App fit stays inside the original 11. Dependency fit leads with `external_lat_p95` or `external_error_ratio`. |
| 0:31 | 5 min | recovery-external | |
| 0:36 | | done | |

Chapter lengths sum to 36 minutes. Recovery names are unique so the report can tell them apart. Load for 50 minutes, so there is slack after the scenario. Start the scenario within that slack.

The app fit should flag `db-scan`, `db-lock`, and `external`. Its contributors come from the original 11. Do not require it to name `lat_p95`. On the module 1 long run, the error chapter named node memory and the CPU chapter named request rate. The largest residual is what is left over, which is often the other half of a pair the baseline learned.

The dependency fit should lead with a `db_*` series on `db-scan` and `db-lock`, and with an `external_*` series on `external`. Those two external series are the client view. The box publishes nothing else. If a database chapter still leads with an app series, the database series was collinear and stayed inside the kept components. Say so. Do not add metrics to force the name.

```bash
./scripts/lab.sh up-dependencies
./scripts/lab.sh load 50m 20
./scripts/lab.sh scenario --profile dependencies
./scripts/lab.sh analyze --source prometheus --run latest --features app --reports-dir reports/module2-short-app
./scripts/lab.sh analyze --source prometheus --run latest --features dependencies --reports-dir reports/module2-short
```

```powershell
.\scripts\lab.ps1 up-dependencies
.\scripts\lab.ps1 load 50m 20
.\scripts\lab.ps1 scenario --profile dependencies
.\scripts\lab.ps1 analyze --source prometheus --run latest --features app --reports-dir reports/module2-short-app
.\scripts\lab.ps1 analyze --source prometheus --run latest --features dependencies --reports-dir reports/module2-short
```

`load` holds the terminal, as in module 1 lesson 1. Run the scenario from a second terminal.

## Lesson 2: the wave, then the breaker

About 1 hour 35 minutes of scenario. Profile: `dependencies-long`. Docs: `docs/modules/02-dependencies/lesson-2-wave-and-breaker.md`. This lesson does not repeat `db-scan`, `db-lock`, or `external`.

| Clock | Length | Chapter | What you compare |
|---|---|---|---|
| 0:00 | 20 min | baseline | Healthy dependencies. The wave stays out of training. |
| 0:20 | 30 min | retry-wave | Breaker off. The fault is the database. Errors and latency rise, some retries succeed, then both ease. |
| 0:50 | 10 min | recovery-wave | |
| 1:00 | 20 min | breaker | Same database fault. Breaker and bulkhead are on from the first second. In-flight and the error stretch stay below the module 1 long-run plateau. |
| 1:20 | 15 min | tail | Unlabeled. See what is still flagged. |
| 1:35 | | done | |

Chapter lengths sum to 95 minutes. The 10-minute recovery lets a `rate()[1m]` smear from the wave fade before `breaker` is scored. The 20-minute baseline keeps the wave out of training and satisfies `baseline_rule=manifest`. Load for 2 hours 30 minutes, so there is slack after the scenario. Start the scenario within that slack.

On `retry-wave`, error ratio and latency should rise and then fall, and a `db_*` series should move with them. On `breaker`, in-flight and the error stretch should stay below the module 1 long-run plateau.

```bash
./scripts/lab.sh load-bg 2h30m 20
./scripts/lab.sh scenario --profile dependencies-long
./scripts/lab.sh analyze --source prometheus --run latest --features app --reports-dir reports/module2-long-app
./scripts/lab.sh analyze --source prometheus --run latest --features dependencies --reports-dir reports/module2-long
```

```powershell
.\scripts\lab.ps1 load-bg 2h30m 20
.\scripts\lab.ps1 scenario --profile dependencies-long
.\scripts\lab.ps1 analyze --source prometheus --run latest --features app --reports-dir reports/module2-long-app
.\scripts\lab.ps1 analyze --source prometheus --run latest --features dependencies --reports-dir reports/module2-long
```

The stack from lesson 1 is already the right one. `load-bg` returns, as in module 1 lesson 2.

The module page is `docs/modules/02-dependencies/README.md`. The root README gets a module 2 command table beside module 1.

## Code layout and tests

Two new profiles are the point where `scenario.py` can split into one file per profile. Default and long behavior stay as they are. An offline test, in the style of the long-run tests, should check:

- the 36-minute `dependencies` plan and the 95-minute `dependencies-long` plan, including order and fault calls
- unique chapter names, including `recovery-scan`, `recovery-lock`, `recovery-external`, and `recovery-wave`
- that the breaker is off for the whole short profile and for `retry-wave`, and on from the start of `breaker`
- that the default and long profiles never call the new fault kinds
- that `--features` defaults to the existing 11 columns

Leave predicted contributor names out of those tests until one live run has confirmed them. Ordinary `pytest` stays offline. No new default test needs Docker. Lesson 1 is the live short session. It is a lesson, not a compressed copy of lesson 2.

## Done when

- A module 1 run still matches today's lesson pages: the default scenario and `--profile long` are unchanged.
- Lesson 1's `baseline_rule` is `manifest`. The app fit flags `db-scan`, `db-lock`, and `external` from the original 11. The dependency fit leads with a `db_*` series on the database chapters and an `external_*` series on the black-box chapter.
- Lesson 2's `baseline_rule` is `manifest`. `retry-wave` rises and then eases. `breaker` keeps in-flight and the error stretch below the module 1 long-run plateau.
- The reports say when a contributor is the injected dependency and when it is the leftover of a pair the baseline learned.

## Later, not this iteration

- A cache service.
- A real Postgres, if the mock's numbers are too scripted for a follow-on lesson.
- Diurnal envelope, a second baseline, and a scheduled batch. Those are the module 3 map.
- Enabling the exporter as a Compose service and uncommenting the `sre-pca-anomaly` scrape job.
- Replacing `DEFAULT_QUERIES`.
- Another detector. Isolation Forest, a per-metric z-score, and Hotelling's T² can be an offline comparison on scores the lab has already saved.
