# Module 2, lesson 2: the wave and the breaker

This is the second lesson of [Module 2](README.md). Run it after [lesson 1](lesson-1-where-it-sits.md). Module 1's `--profile long` stays as it is. This lesson does not repeat the scan, the lock, or the black box.

The question is what failing fast changes. In module 1, retries plus a downstream timeout held requests until the service was at about 100% HTTP 5xx, latency near 1.5 seconds, and in-flight above 30, with app CPU still low. Here the fault is the database. The first chapter lets retries wait. The later chapter opens the breaker before the first request of that chapter and keeps it open until the chapter ends.

## 1. Rebuild the dependency stack

Lesson 1's stack is the right one. Run `up-dependencies` again before this lesson so the app and the database mock pick up the error wave and the breaker. If the module 1 stack is what is running, bring it down first.

```powershell
.\scripts\lab.ps1 up-dependencies
```

```bash
./scripts/lab.sh up-dependencies
```

`status` should show `db` and `external` up. Use the **SRE PCA Lab - Dependencies** dashboard.

`test-dependencies` takes under a minute. It checks the lesson 1 wiring, then the lesson 2 path: a database error fails `/api/items`, two extra attempts stay bounded, and the breaker returns 503 without waiting. Run it after this rebuild and before the load. It injects faults, so leave it alone once the lesson is running.

```powershell
.\scripts\lab.ps1 test-dependencies
```

```bash
./scripts/lab.sh test-dependencies
```

## 2. Start load and leave it running

`load-bg` records the load and returns. The load is 2 hours 30 minutes, so traffic is still flowing when the 95-minute scenario finishes. The offered load is the same sine wave as module 1. The rise and fall in this lesson are the database fault, not a different load script.

```powershell
.\scripts\lab.ps1 load-bg 2h30m 20
```

```bash
./scripts/lab.sh load-bg 2h30m 20
```

## 3. Run the scenario

In a second terminal, within the slack after the load starts:

```powershell
.\scripts\lab.ps1 scenario --profile dependencies-long
```

```bash
./scripts/lab.sh scenario --profile dependencies-long
```

`--baseline-min`, `--fault-min`, and `--gap-min` belong to the default profile. Ctrl+C clears the faults and records `scenario.end` with `"status": "interrupted"`.

The 20-minute baseline keeps the wave out of training. That is enough for `baseline_rule=manifest` when the load is already running. The 10-minute recovery lets a `rate()[1m]` smear from the wave fade before `breaker` is scored.

| Clock | Length | Chapter | What to watch |
|---|---|---|---|
| 0:00 | 20 min | baseline | Both dependencies healthy. This is the training window. |
| 0:20 | 30 min | retry-wave | Breaker off. Database error probability and query latency rise, then ease. Retries are on. |
| 0:50 | 10 min | recovery-wave | Faults off. |
| 1:00 | 20 min | breaker | The same database fault, held at the peak. Breaker and bulkhead are on from the first second. |
| 1:20 | 15 min | tail | No fault label. See what is still flagged. |
| 1:35 | | done | |

About 30% of the load calls `/api/work`. That path stays healthy. The database fault shows up on `/api/items`.

On `retry-wave` the database error probability starts at 0.05, peaks at 0.80, and returns to 0.05. Every query adds latency in proportion to that probability, 40 ms at probability 1. The app retries a failed database call up to two extra times, with a random wait between 50 ms and 200 ms. A later attempt can still succeed, because the probability stays below 1. k6 retries a failed request once during this chapter only. With no database URL, a failed attempt still waits a fixed 0.25 seconds. In this lesson the database call is what gets retried, and its wait is the random gap above.

On `breaker` the database probability stays at 0.80, and server retries and client retries stay off. The app returns HTTP 503 for `/api/items` without waiting on the database. About every 2 seconds it lets one trial call through. A bulkhead of two slots caps those trials; a trial that cannot take a slot fails fast too. The chapter does not wait for a threshold to trip, and it does not turn the breaker off early. The half-open trial does not move the chapter clock.

Error ratio and latency on `retry-wave` should rise and then fall, and a `db_*` series should move with them. On `breaker`, read in-flight, latency, and the error ratio, and set them next to the module 1 plateau above. Fail-fast is still an error: the handler returns 503 without sleeping on the database. A high error ratio and a short wait can show up together. Write those readings into this page after the live run.

## 4. Analyze the same window twice

```powershell
.\scripts\lab.ps1 analyze --source prometheus --run latest --features app --reports-dir reports/module2-long-app
.\scripts\lab.ps1 analyze --source prometheus --run latest --features dependencies --reports-dir reports/module2-long
```

```bash
./scripts/lab.sh analyze --source prometheus --run latest --features app --reports-dir reports/module2-long-app
./scripts/lab.sh analyze --source prometheus --run latest --features dependencies --reports-dir reports/module2-long
```

`--features app` is the original 11 descriptors. `--features dependencies` keeps those 11 and adds the five database and client-side external series.

Read the chapter table in each `summary.json`.

- `baseline_rule` should be `manifest`.
- On `retry-wave`, compare the app fit with the dependency fit. The contributors come from whatever residual the baseline left over. A database series can stay inside the kept components when it moves in step with an app series. Say so when that happens.
- On `breaker`, compare in-flight, latency, and the error ratio with the module 1 long run. Quote the numbers from this run.
- `tail` has no fault label. See which series are still flagged after the breaker turns off.

`analyze` writes the saved report. To recompute the window in the starter notebook, use the steps in lesson 1, section 3a: set `RUN_ID` to the id this scenario prints and `FEATURES` to `"both"`. Leave `RUN_ID` empty when you want the original 11-descriptor lookback.

## 5. Stop

`load-stop` ends k6 if the 2.5 hours are still going. `down-dependencies` stops this stack, including `db` and `external`. A plain `down` does not know about those two containers.

```powershell
.\scripts\lab.ps1 load-stop
.\scripts\lab.ps1 down-dependencies
```

```bash
./scripts/lab.sh load-stop
./scripts/lab.sh down-dependencies
```

To return to module 1, start it again with `up`.
