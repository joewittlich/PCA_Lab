# Module 2, lesson 1: where it sits

**Type:** Live lesson
**Previous:** [Module 2 overview](README.md)
**Next:** [Lesson 2: wave and breaker](lesson-2-wave-and-breaker.md)

This is the first lesson of [Module 2](README.md). Module 1 stays as it is. This lesson adds a database and a black box, then asks where the cause shows up.

## The learner question

How do database and external dependency faults appear in app, database, and caller-side measurements?

## Run card

| Setting | Value |
|---|---|
| Stack | `up-dependencies` |
| Dashboard | **SRE PCA Lab - Dependencies** |
| Load | `load 50m 20` |
| Scenario | `scenario --profile dependencies` |
| Comparisons | `--features app` and `--features dependencies` |
| Report directories | `reports/module2-short-app/` and `reports/module2-short/` |
| Stop | `down-dependencies` |

Use [live prerequisites](../../start/live-prerequisites.md), [report anatomy](../../reports/report-anatomy.md), and [the glossary](../../concepts/glossary.md) when setup or metric names need clarification.

## What you need

- Module 1 has been stopped.
- Docker is running and the dependency stack is the active stack.
- Two terminals are available.
- You can read database query time, lock wait, pool use, in-flight, and client-side external series.

## What you will observe

- A database scan, a database lock, and a caller-side external delay/failure.
- When dependency series identify the chapter and when app residuals identify it instead.
- How feature choice changes the named contributor.

## Where help is

- [PCA method guide](../01-one-service/en-US/pca-method.md) for reconstruction error and the top contributor.
- [Report anatomy](../../reports/report-anatomy.md) for saved analysis files.
- [Troubleshooting](../../reference/troubleshooting.md) for stack, Prometheus, or report failures.

The database is a small mock. A scan is a slow query whose time follows a table size. A lock holds pool slots so later callers wait. The external service is a black box. The external series in the fit are measured on the demo app, from the caller's side.

In-flight requests are requests the app has started and not finished. The column name in the report is `inflight`.

## 1. Start the dependency stack

Bring the module 1 stack down first, so Prometheus is not still scraping the module 1 file.

```powershell
.\scripts\lab.ps1 down
.\scripts\lab.ps1 up-dependencies
```

```bash
./scripts/lab.sh down
./scripts/lab.sh up-dependencies
```

`status` should show `db` and `external` up, along with the module 1 targets. Grafana gains a second dashboard, **SRE PCA Lab - Dependencies**. The module 1 dashboard is unchanged.

`test-dependencies` injects faults. Leave it until a load or scenario is finished. It does not replace the lesson below.

## 2. Load, then the scenario

`load` holds the terminal. Start the scenario from a second terminal within the slack after the load starts. The load is 50 minutes, and the scenario is 36 minutes.

```powershell
.\scripts\lab.ps1 load 50m 20
.\scripts\lab.ps1 scenario --profile dependencies
```

```bash
./scripts/lab.sh load 50m 20
./scripts/lab.sh scenario --profile dependencies
```

The offered load is the same sine wave as module 1. The breaker stays off. The 10-minute baseline is the training window. It is long enough for `baseline_rule` `manifest` when the load is already running.

| Clock | Length | Chapter | What to record |
|---|---|---|---|
| 0:00 | 10 min | baseline | One healthy reading of in-flight and of database query time, with units. |
| 0:10 | 5 min | db-scan | A local timestamp. What changed for `/api/items`, and what changed in the database query time? |
| 0:15 | 3 min | recovery-scan | |
| 0:18 | 5 min | db-lock | A local timestamp. What happened to in-flight and to app CPU while callers waited? |
| 0:23 | 3 min | recovery-lock | |
| 0:26 | 5 min | external | A local timestamp during `/api/work`. Which readings moved? |
| 0:31 | 5 min | recovery-external | |
| 0:36 | | done | Copy the run ID the scenario prints. |

## 3. First pass: observe and ask

Use the dashboard **SRE PCA Lab - Dependencies**. Write the run ID, one local timestamp, and one raw measurement with its unit. Describe what changed in one sentence, or write one question. "I don't know yet" is a starting point.

Series worth reading on that dashboard: database query time, lock wait, pool in use, in-flight, app CPU, and the client-side latency and error ratio for the external call.

### Choose help for your question

Use the [method guide](../01-one-service/en-US/pca-method.md#find-the-explanation-you-need) when you want to check an idea about the score. Open the chapter notes when you are ready to compare your first reading with what each knob does.

<details>
<summary>What each chapter changes</summary>

**db-scan.** The database sleeps in proportion to a table size, then returns. The pool is not filled on purpose. Query time is the reading to set next to `/api/items` latency.

**db-lock.** The database holds pool slots after the query. Callers wait for a slot. In-flight can rise while app CPU stays low, because the request is waiting rather than computing. Lock wait and pool in use are the database readings for that wait.

**external.** `/api/work` calls the black box. The box can delay and fail. The fit's external series are the demo app's view of that call. The box does not publish those series.

The breaker stays off for the whole lesson.

</details>

## 4. Fit the same window with two feature sets

This is two fits of one run, not the second pass. The second pass is the next section. Come back to the timestamp you wrote.

```powershell
.\scripts\lab.ps1 analyze --source prometheus --run latest --features app --reports-dir reports/module2-short-app
.\scripts\lab.ps1 analyze --source prometheus --run latest --features dependencies --reports-dir reports/module2-short
```

```bash
./scripts/lab.sh analyze --source prometheus --run latest --features app --reports-dir reports/module2-short-app
./scripts/lab.sh analyze --source prometheus --run latest --features dependencies --reports-dir reports/module2-short
```

`--features app` is the module 1 view: the original 11 descriptors. `--features dependencies` keeps those 11 and adds `db_query_p95`, `db_lock_wait`, `db_pool_used_frac`, `external_lat_p95`, and `external_error_ratio`.

Read the chapter table in each `summary.json`. Check `baseline_rule`. For each chapter you watched, write the named contributor and how many samples it covered. A name can appear first in the command output and still cover only one sample.

## 5. Second pass: revisit and explain

Return to the same run ID, local timestamp, and raw measurement.

Revise the sentence from the first pass. Which reading supports the revision? What does the PCA score add to the Grafana chart? Where the named contributor is a database or external series, say so. Where it is an app series, say which other series moved with it. The largest residual is what the kept components left over. A database series that moves in step with an app series can stay inside those components, and the chapter then names the app series. The descriptor list stays as it is.

One fact about the score is enough to add: the fit keeps enough components to explain about 90% of baseline variance, and a sample is flagged when its reconstruction error crosses the baseline threshold. Name what you would check next.

<details>
<summary>Recorded run 20261128T210537Z</summary>

Open this after your own first pass. It is one completed run. The next run can name different series.

`baseline_rule` was `manifest` in both reports. The counts are flagged samples.

`db_lock_wait` and `db_pool_used_frac` moved with `inflight`, so they stayed inside the kept components. The lock chapter named `inflight` on 18 of 20 samples in both fits. On `external`, the dependency fit named `external_lat_p95` on 19 of 20 samples. `external_error_ratio` was not the largest residual. The reports are `reports/module2-short-app/` and `reports/module2-short/`.

| Chapter | App fit | Dependency fit |
|---|---|---|
| db-scan | `inflight` 9, `node_load1` 5, `app_rss_mb` 2 | `db_query_p95` 19 |
| db-lock | `inflight` 18 | `inflight` 18 |
| external | `error_ratio` 19 | `external_lat_p95` 19 |

</details>

## 6. Open the window in the notebook

`analyze` writes the saved report. The starter notebook recomputes that manifest window so you can see the loadings behind the names you wrote down.

```powershell
.\scripts\lab.ps1 notebook
```

```bash
./scripts/lab.sh notebook
```

In the settings cell, set `RUN_ID` to the id the scenario printed and `FEATURES` to `"both"`. To inspect the recorded run above, use `20261128T210537Z`. Run all cells. The dependency-loadings cell prints both chapter tables with `flagged_samples`, then the loadings of `inflight`, `db_query_p95`, `db_lock_wait`, `db_pool_used_frac`, `external_lat_p95`, and `external_error_ratio`.

On that recorded run, `db_query_p95` carries little of the kept components, so the scan chapter names it. `db_lock_wait` and `db_pool_used_frac` point the same way as `inflight`, so the lock chapter names `inflight`. Sections 6 to 8 of the notebook stay on the app fit. Leave `RUN_ID` empty to keep the original 11-descriptor lookback.

## 7. Stop

`down-dependencies` stops this stack, including `db` and `external`. A plain `down` does not know about those two containers.

```powershell
.\scripts\lab.ps1 down-dependencies
```

```bash
./scripts/lab.sh down-dependencies
```

To return to module 1, start it again with `up`.

## When you are done

You are complete when you can:

- Point to a dependency or app timestamp with a raw measurement and unit.
- Explain why `baseline_rule` is `manifest`.
- Explain why an app contributor can remain named after dependency series are added.
- Name one uncertainty and one next check.

**Next:** [Lesson 2: the wave and the breaker](lesson-2-wave-and-breaker.md)
