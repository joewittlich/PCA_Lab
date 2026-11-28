# Module 2, lesson 1: where it sits

This is the first lesson of [Module 2](README.md). Module 1 stays as it is. This lesson adds a database and a black box, then asks where the cause shows up in the report.

The database is a small mock. A scan sleeps in proportion to a table size. A lock holds pool slots so callers wait. The external service can delay and fail. The scored external series are measured on the demo app, from the client's side. The box does not publish the series the fit uses.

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

`test-dependencies` checks that wiring in under a minute. It injects a scan, a lock, and an external delay, so leave it until a load or scenario is finished. It does not replace the lesson below.

```powershell
.\scripts\lab.ps1 test-dependencies
```

```bash
./scripts/lab.sh test-dependencies
```

## 2. Load, then the scenario

`load` holds the terminal. Start the scenario from a second terminal within the slack after the 36-minute scenario. The load is 50 minutes.

```powershell
.\scripts\lab.ps1 load 50m 20
.\scripts\lab.ps1 scenario --profile dependencies
```

```bash
./scripts/lab.sh load 50m 20
./scripts/lab.sh scenario --profile dependencies
```

| Clock | Length | Chapter | What to watch |
|---|---|---|---|
| 0:00 | 10 min | baseline | Both dependencies healthy. This is the training window. |
| 0:10 | 5 min | db-scan | `/api/items` slows. Database query p95 rises. The pool stays below full. |
| 0:15 | 3 min | recovery-scan | |
| 0:18 | 5 min | db-lock | Callers queue. In-flight rises and app CPU stays low. Lock wait and pool in use rise together. |
| 0:23 | 3 min | recovery-lock | |
| 0:26 | 5 min | external | `/api/work` calls the black box. Client latency and client error ratio move. |
| 0:31 | 5 min | recovery-external | |
| 0:36 | | done | |

The offered load is the same sine wave as module 1. The breaker stays off.

## 3. Analyze the same window twice

```powershell
.\scripts\lab.ps1 analyze --source prometheus --run latest --features app --reports-dir reports/module2-short-app
.\scripts\lab.ps1 analyze --source prometheus --run latest --features dependencies --reports-dir reports/module2-short
```

```bash
./scripts/lab.sh analyze --source prometheus --run latest --features app --reports-dir reports/module2-short-app
./scripts/lab.sh analyze --source prometheus --run latest --features dependencies --reports-dir reports/module2-short
```

`--features app` is the module 1 view: the original 11 descriptors. `--features dependencies` keeps those 11 and adds `db_query_p95`, `db_lock_wait`, `db_pool_used_frac`, `external_lat_p95`, and `external_error_ratio`.

Read the chapter table in each `summary.json`.

- `baseline_rule` should be `manifest`.
- On `db-scan` and `db-lock`, the app fit should flag the chapter and name a series from the original 11. The dependency fit should lead with a `db_*` series.
- On `external`, the app fit again stays inside the original 11. The dependency fit should lead with `external_lat_p95` or `external_error_ratio`. Those two series are the client view. There is no series from inside the box.

Do not require the app fit to name `lat_p95`. The largest residual is what the kept components left over. On the module 1 long run, the error chapter named node memory and the CPU chapter named request rate. If a database chapter still leads with an app series, that database series moved in step with an app series and stayed inside the kept components. Say so. Leave the descriptor list as it is.

Run `20261128T210537Z` did that. `baseline_rule` was `manifest` in both reports. The counts below are flagged samples. A name can appear first in the command output and still cover only one sample.

`db_lock_wait` and `db_pool_used_frac` moved with `inflight`, so they stayed inside the kept components and the lock chapter named `inflight` on 18 of 20 samples. On `external`, the dependency fit named `external_lat_p95` on 19 of 20 samples. `external_error_ratio` was not the largest residual. The reports are `reports/module2-short-app/` and `reports/module2-short/`.

| Chapter | App fit | Dependency fit |
|---|---|---|
| db-scan | `inflight` 9, `node_load1` 5, `app_rss_mb` 2 | `db_query_p95` 19 |
| db-lock | `inflight` 18 | `inflight` 18 |
| external | `error_ratio` 19 | `external_lat_p95` 19 |

## 3a. Open that window in the notebook

`analyze` writes the saved report. The starter notebook recomputes the same manifest window so you can see the loadings behind those counts.

```powershell
.\scripts\lab.ps1 notebook
```

```bash
./scripts/lab.sh notebook
```

In the settings cell, set `RUN_ID` to the id the scenario printed and `FEATURES` to `"both"`. For this recorded run that id is `20261128T210537Z`. Run all cells. The dependency-loadings cell prints both chapter tables with `flagged_samples`, then the loadings of `inflight`, `db_query_p95`, `db_lock_wait`, `db_pool_used_frac`, `external_lat_p95`, and `external_error_ratio`.

`db_query_p95` carries little of the kept components, so the scan chapter names it. `db_lock_wait` and `db_pool_used_frac` point the same way as `inflight`, so the lock chapter names `inflight`. Sections 6 to 8 stay on the app fit. Leave `RUN_ID` empty to keep the original 11-descriptor lookback.

## 4. Stop

`down-dependencies` stops this stack, including `db` and `external`. A plain `down` does not know about those two containers.

```powershell
.\scripts\lab.ps1 down-dependencies
```

```bash
./scripts/lab.sh down-dependencies
```

To return to module 1, start it again with `up`.
