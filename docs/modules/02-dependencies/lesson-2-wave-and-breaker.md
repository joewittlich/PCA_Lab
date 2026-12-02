# Module 2, lesson 2: the wave and the breaker

**Type:** Live lesson
**Previous:** [Lesson 1: where it sits](lesson-1-where-it-sits.md)
**Next:** [Module 3: regimes](../03-regimes/README.md)

This is the second lesson of [Module 2](README.md). Run it after [lesson 1](lesson-1-where-it-sits.md). Module 1's `--profile long` stays as it is. This lesson does not repeat the scan, the lock, or the black box.

## The learner question

What changes when a database error wave uses retries, and when the later breaker returns errors quickly without waiting?

## Run card

| Setting | Value |
|---|---|
| Stack | Rebuild with `up-dependencies` |
| Dashboard | **SRE PCA Lab - Dependencies** |
| Load | `load-bg 2h30m 20` |
| Scenario | `scenario --profile dependencies-long` |
| Comparisons | `--features app` and `--features dependencies` |
| Report directories | `reports/module2-long-app/` and `reports/module2-long/` |
| Stop | `load-stop`, then `down-dependencies` |

Use [live prerequisites](../../start/live-prerequisites.md), [report anatomy](../../reports/report-anatomy.md), and [the glossary](../../concepts/glossary.md) when setup or metric names need clarification.

## What you need

- Complete Lesson 1 and rebuild the dependency stack.
- Keep the same load and feature-set settings used in Lesson 1.
- Two terminals are available.
- The breaker test is not running at the same time as this lesson.

## What you will observe

- Database errors rising and easing while retries and client retries remain active.
- A breaker that returns 503 responses quickly.
- The difference between waiting and failing fast.
- Whether dependency or app series explain each chapter.

## Where help is

- [PCA method guide](../01-one-service/en-US/pca-method.md) for reconstruction error and chapter contributors.
- [Report anatomy](../../reports/report-anatomy.md) for report comparisons.
- [Troubleshooting](../../reference/troubleshooting.md) for live-stack and run-window problems.

The question is what failing fast changes. In module 1, retries plus a downstream timeout held requests until the service was at about 100% HTTP 5xx, latency near 1.5 seconds, and in-flight above 30, with app CPU still low. Here the fault is the database. One chapter lets retries run. A later chapter turns the breaker on and leaves it on until that chapter ends.

In-flight requests are requests the app has started and not finished. The column name in the report is `inflight`.

## 1. Rebuild the dependency stack

Lesson 1's stack is the right one. Run `up-dependencies` again before this lesson so the app and the database mock pick up the error wave and the breaker. If the module 1 stack is what is running, bring it down first.

```powershell
.\scripts\lab.ps1 up-dependencies
```

```bash
./scripts/lab.sh up-dependencies
```

`status` should show `db` and `external` up. Use the **SRE PCA Lab - Dependencies** dashboard. Its clock is the local time on this computer. The run id stays the id the scenario prints.

`test-dependencies` takes under a minute. It checks the lesson 1 wiring, then the lesson 2 path: a database error fails `/api/items`, two extra attempts stay bounded, and the breaker returns 503 without waiting. Run it after this rebuild and before the load. It injects faults, so leave it alone once the lesson is running.

```powershell
.\scripts\lab.ps1 test-dependencies
```

```bash
./scripts/lab.sh test-dependencies
```

## 2. Start load and leave it running

`load-bg` records the load and returns. The load is 2 hours 30 minutes, so traffic is still flowing when the 95-minute scenario finishes. The offered load is the same sine wave as module 1.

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

The 20-minute baseline keeps the wave out of training. That is enough for `baseline_rule` `manifest` when the load is already running. The 10-minute recovery lets a `rate()[1m]` smear from the wave fade before `breaker` is scored.

About 30% of the load calls `/api/work`. That path does not call the database. The database fault shows up on `/api/items`.

| Clock | Length | Chapter | What to record |
|---|---|---|---|
| 0:00 | 20 min | baseline | One healthy reading of error ratio, latency, and in-flight, with units. |
| 0:20 | 30 min | retry-wave | Two local timestamps, one early and one late. What happened to error ratio and to latency between them? |
| 0:50 | 10 min | recovery-wave | |
| 1:00 | 20 min | breaker | One local timestamp. What happened to in-flight, latency, and the error ratio? |
| 1:20 | 15 min | tail | No fault label. What still looks unusual after the breaker chapter? |
| 1:35 | | done | Copy the run ID the scenario prints. |

## 4. First pass: observe and ask

Write the run ID, the timestamps from the table, and one raw measurement with its unit for `retry-wave` and one for `breaker`. Describe what changed, or write one question. "I don't know yet" is a starting point.

Set the `breaker` readings next to the module 1 plateau: about 100% HTTP 5xx, latency near 1.5 seconds, and in-flight above 30, with app CPU low. The comparison is yours to make from this run.

### Choose help for your question

Use the [method guide](../01-one-service/en-US/pca-method.md#find-the-explanation-you-need) when you want to check an idea about the score. Open the chapter notes when you are ready to compare your readings with how the fault is built.

<details>
<summary>How the wave and the breaker are built</summary>

**retry-wave.** The breaker is off. The database error probability starts at 0.05, peaks at 0.80, and returns to 0.05. Every query adds latency in proportion to that probability, 40 ms at probability 1. The app retries a failed database call up to two extra times, with a random wait between 50 ms and 200 ms. A later attempt can still succeed, because the probability stays below 1. k6 retries a failed request once during this chapter only. With no database URL, a failed attempt still waits a fixed 0.25 seconds. In this lesson the database call is what gets retried, and its wait is the random gap above.

**breaker.** The database probability stays at 0.80. Server retries and client retries stay off. The app returns HTTP 503 for `/api/items` without waiting on the database. About every 2 seconds it lets one trial call through. A bulkhead of two slots caps those trials. A trial that cannot take a slot fails fast too. The chapter does not wait for a threshold to trip, and it does not turn the breaker off early. The half-open trial does not move the chapter clock.

Fail-fast is still an error. A high error ratio and a short wait can show up together. Read in-flight and latency before deciding whether the module 1 pile-up returned.

</details>

## 5. Fit the same window with two feature sets

This is two fits of one run. The second pass is the next section. Come back to the timestamps you wrote.

```powershell
.\scripts\lab.ps1 analyze --source prometheus --run latest --features app --reports-dir reports/module2-long-app
.\scripts\lab.ps1 analyze --source prometheus --run latest --features dependencies --reports-dir reports/module2-long
```

```bash
./scripts/lab.sh analyze --source prometheus --run latest --features app --reports-dir reports/module2-long-app
./scripts/lab.sh analyze --source prometheus --run latest --features dependencies --reports-dir reports/module2-long
```

`--features app` is the original 11 descriptors. `--features dependencies` keeps those 11 and adds the five database and client-side external series.

Read the chapter table in each `summary.json`. Check `baseline_rule`. For `retry-wave` and `breaker`, write the named contributor from each fit and how many samples it covered.

## 6. Second pass: revisit and explain

Return to the same run ID, timestamps, and raw measurements.

Revise the sentence from the first pass. Which reading supports the revision? On `retry-wave`, did error ratio and latency rise and then ease, and did a `db_*` series move with them? On `breaker`, set in-flight, latency, and the error ratio next to the module 1 plateau from the first pass. What does the PCA score add to those readings? A database series can stay inside the kept components when it moves in step with an app series. Say so when that happens.

`tail` has no fault label. Say which series are still flagged after the breaker turns off, and what you would check next.

Write this run's `breaker` numbers into your notes before you open the recorded run.

<details>
<summary>Recorded run 20261129T020723Z</summary>

Open this after your own first pass. It is one completed run. The next run can name different series.

`baseline_rule` was `manifest` in both reports. Each fit kept 5 components, 92.8% of baseline variance, and a threshold of 4.91. The app fit kept the original 11 descriptors. The dependency fit kept those 11 and all five added series. The reports are `reports/module2-long-app/` and `reports/module2-long/`.

On `retry-wave` the error ratio and the latency rose and then eased. Around 2026-11-28 20:40–20:44 local time the error ratio was about 32%, app p95 about 480 ms, and in-flight about 4.5 requests. By the last five minutes the error ratio was about 0.3% and app p95 about 210 ms. `db_query_p95` stepped from about 24 ms to about 49 ms and back. Pool use peaked near 45%. `db_lock_wait` stayed near 1 ms. The external client stayed near 5 ms, and its error ratio stayed at 0.

On `breaker` the error ratio was about 69%, mean latency about 2.4 ms, app p95 about 5 ms, and in-flight about 0. App CPU was about 0.04 cores. The module 1 timeout chapter, in `reports/long-run`, was 100% HTTP 5xx, with p95 latency 1.48 s. Its in-flight gauge reached 35, and the one-minute average was about 19. App CPU there was about 0.04 cores. About 30% of this lesson's load calls `/api/work` and stays successful, so the database path tops out near 70% errors.

`db_query_p95` stayed near 49 ms through `breaker` because the probes still called the database. The pool was empty in that chapter. Those database series stayed inside the kept components. The counts below are flagged samples.

| Chapter | App fit | Dependency fit |
|---|---|---|
| retry-wave | `lat_p95` 117, `lat_mean` 1 | `lat_p95` 115, `db_pool_used_frac` 2, `lat_mean` 1 |
| breaker | `lat_mean` 80 | `lat_mean` 80 |
| tail | `app_rss_mb` 43, `lat_mean` 3 | `app_rss_mb` 43, `lat_mean` 3 |

`tail` has no fault label. Errors, latency, and in-flight were back near the baseline. `app_rss_mb` settled near 77 MB after a baseline near 74 MB. The App RSS panel shows that step.

</details>

`analyze` writes the saved report. To recompute the window in the starter notebook, use [Open the window in the notebook](lesson-1-where-it-sits.md#6-open-the-window-in-the-notebook) in lesson 1. Set `RUN_ID` to the id this scenario prints and `FEATURES` to `"both"`. To inspect the recorded run above, use `20261129T020723Z`. Leave `RUN_ID` empty when you want the original 11-descriptor lookback.

## 7. Stop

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

## When you are done

You are complete when you can:

- Compare a retry-wave timestamp and a breaker timestamp with raw units.
- Explain why the breaker can have a low wait and a high error ratio.
- Say what the PCA score adds to in-flight, latency, and error evidence.
- Name one uncertainty and one next check.

**Next:** [Module 3: regimes](../03-regimes/README.md)
