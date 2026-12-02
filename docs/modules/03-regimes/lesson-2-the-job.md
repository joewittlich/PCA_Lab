# Module 3, lesson 2: the job

**Type:** Live lesson
**Previous:** [Lesson 1: the busy day](lesson-1-busy-day.md)
**Next:** [Module 4: the morning](../04-morning/README.md)

This is the second lesson of [Module 3](README.md). Run it after [lesson 1](lesson-1-busy-day.md). The stack is still the module 1 stack.

## The learner question

When is a repeated scheduled job ordinary, and when does the same job with error responses become incident-like?

## Run card

| Setting | Value |
|---|---|
| Stack | Module 1 core stack |
| Dashboard | **SRE PCA Lab - Demo App** |
| Load | `LOAD_SCRIPT=/scripts/load-day.js ./scripts/lab.sh load-bg 2h30m 20` |
| Scenario | `scenario --profile day-batch` |
| Comparisons | Manifest baseline and `--train-chapters batch-1,batch-2` |
| Report directories | `reports/module3-batch/` and `reports/module3-batch-model/` |
| Stop | `load-stop`, then `down` if finished |

Use [live prerequisites](../../start/live-prerequisites.md), [report anatomy](../../reports/report-anatomy.md), and [the glossary](../../concepts/glossary.md) when setup or metric names need clarification.

## What you need

- Lesson 1 load is stopped.
- The Module 1 app is rebuilt for the scheduled-burn controls.
- `load/load-day.js` is set only for the load command.
- The lesson can compare quiet and healthy-job baselines.

## What you will observe

- A repeated scheduled job that is not a fault.
- The same job with injected error responses.
- How the baseline changes when the job itself becomes normal training data.

## Where help is

- [PCA method guide](../01-one-service/en-US/pca-method.md) for baseline and reconstruction changes.
- [Report anatomy](../../reports/report-anatomy.md) for chapters and contributor results.
- [Troubleshooting](../../reference/troubleshooting.md) for run, report, or feature-set failures.

The question is when a repeated burst is the job, and when that job is ill. The day envelope runs once: quiet, then busy, then quiet. On the quiet level, the same burn runs twice with no injected errors. A later chapter runs that burn and returns HTTP 500s for about 20% of requests. The opening quiet is the manifest baseline. A second fit trains on the two healthy jobs.

The burn is one background thread. It is not the CPU fault, and it does not publish `demo_fault_active`. App CPU is `app_cpu`, in cores. Error ratio is the fraction of responses that are HTTP 5xx.

Use the **SRE PCA Lab** dashboard. Its clock is local time. The run id stays the id the scenario prints. The fault timeline shows `errors` during the ill job and stays off for the healthy jobs. In-flight on the dashboard is the raw gauge. The report column is the one-minute average.

## 1. Rebuild, then load

`up` again so the app image has the batch burn. If lesson 1's load is still running, stop it first.

```powershell
.\scripts\lab.ps1 load-stop
.\scripts\lab.ps1 up
$env:LOAD_SCRIPT = "/scripts/load-day.js"
.\scripts\lab.ps1 load-bg 2h30m 20
Remove-Item Env:LOAD_SCRIPT
```

```bash
./scripts/lab.sh load-stop
./scripts/lab.sh up
LOAD_SCRIPT=/scripts/load-day.js ./scripts/lab.sh load-bg 2h30m 20
```

The load is 2 hours 30 minutes. The scenario is 100 minutes. `load-bg` returns as soon as k6 is up. Start the scenario in this terminal once that load is running.

```powershell
.\scripts\lab.ps1 scenario --profile day-batch
```

```bash
./scripts/lab.sh scenario --profile day-batch
```

| Clock | Length | Chapter | What to record |
|---|---|---|---|
| 0:00 | 15 min | quiet | One local timestamp and the request rate, in requests per second. |
| 0:15 | 15 min | busy | Request rate again. This is the same scale-4 stretch as lesson 1. |
| 0:30 | 10 min | after-busy | |
| 0:40 | 10 min | batch-1 | One local timestamp. App CPU, and the error ratio. |
| 0:50 | 10 min | between-1 | |
| 1:00 | 10 min | batch-2 | |
| 1:10 | 10 min | between-2 | |
| 1:20 | 10 min | batch-bad | One local timestamp. Error ratio, and app CPU. |
| 1:30 | 10 min | tail | Did CPU and the error ratio return to the quiet reading? |
| 1:40 | | done | Copy the run ID the scenario prints. |

## 2. First pass: observe and ask

Write the run ID, one local timestamp from `batch-1`, one from `batch-bad`, and one raw measurement with units for each. Describe what changed in one sentence, or write one question. "I don't know yet" is a starting point.

### Choose help for your question

Use the [method guide](../01-one-service/en-US/pca-method.md#find-the-explanation-you-need) when you want to check an idea about the score.

<details>
<summary>What each chapter changes</summary>

**quiet.** Scale is 1 and the burn is off. This is the manifest training window. The first `regime arrival=4 ON` at `busy` ends it.

**busy.** Arrival scale 4, as in lesson 1. No burn, no injected errors.

**batch-1 and batch-2.** The burn is on. Scale stays 1, so the job sits on the quiet envelope. These chapters log `regime batch=on ON`. They do not set a fault gauge, so their rows can be used for training.

**batch-bad.** The same burn, plus `errors` at 0.2. That is a fault. Those rows are left out of every fit.

**tail.** The burn is off and the error rate is off. The chapter is unlabeled. It is there so you can see whether the job left anything behind. This lesson does not allocate a leak to force that.

</details>

## 3. Fit the quiet day, then fit the healthy job

This is two fits of one run, not the second pass. The second pass is the next section. Come back to the timestamps you wrote.

```powershell
.\scripts\lab.ps1 analyze --source prometheus --run latest --reports-dir reports/module3-batch
.\scripts\lab.ps1 analyze --source prometheus --run latest --train-chapters batch-1,batch-2 --reports-dir reports/module3-batch-model
```

```bash
./scripts/lab.sh analyze --source prometheus --run latest --reports-dir reports/module3-batch
./scripts/lab.sh analyze --source prometheus --run latest --train-chapters batch-1,batch-2 --reports-dir reports/module3-batch-model
```

Both fits use the original 11 descriptors. The first should report `baseline_rule` `manifest`. The second should report `baseline_rule` `chapters` and name `batch-1,batch-2`. It then prints one clock for `batch-1` and one for `batch-2`. `between-1` is the gap between those clocks and is not a training chapter. `baseline_rows` counts the rows inside the named chapters. Fault rows inside a training chapter are still dropped. `batch-bad` is not one of the training chapters.

Write the flagged fraction of `batch-1`, `batch-2`, and `batch-bad` from each report. On a chapter line, contributors are ordered by how many flagged samples named them, and that count is printed beside the name. The live run decides those fractions. A healthy job can look like an incident to a model that only saw the quiet day, and ordinary to a model that trained on the job. The ill job adds errors on top of the burn.

The live exporter fits the most recent 30 minutes once, unless `--refit-every` is set, and it drops fault rows. A window that sits inside a healthy batch adopts the job. A window that sits inside `quiet` adopts the quiet day. Either one then scores the other regime as new. Starting the exporter is optional. It is not part of being done with this lesson. The alert expression in the repository README is unchanged: page on user impact, not on the score alone.

## 4. Second pass: revisit and explain

Return to the same run ID, the same two timestamps, and the same two measurements.

Revise the sentence from the first pass. Which reading supports the revision? What does the score add once you have a model of the job? Say whether `batch-1` was a fault row. Say whether `tail` stayed at the quiet readings or held something the job opened.

One fact about the score is enough to add: the fit keeps enough components to explain about 90% of the training variance, and a sample is flagged when its reconstruction error crosses that training threshold.

Write your own note before you open the recorded run.

<details>
<summary>Recorded run 20261130T040329Z</summary>

Open this after your own first pass. It is one completed run.

The quiet-day fit used `baseline_rule` `manifest`. Training was about 22:03–22:16 local time, before `busy`. It kept 4 components, 94.5% of baseline variance, threshold 1.99. The job fit used `baseline_rule` `chapters` and `batch-1,batch-2`, and printed those two clocks: `batch-1` about 22:43–22:53 local time and `batch-2` about 23:03–23:13. `between-1` is the gap between them and is not a training chapter. The fit used 80 rows, kept 5 components, 94.6% of that variance, threshold 1.61. Reports: `reports/module3-batch/` and `reports/module3-batch-model/`.

Around 22:03–22:18 local time, `quiet` request rate was about 21 requests per second, app CPU about 0.05 cores, and the error ratio about 0.2%. Around 22:18–22:33, `busy` was about 75 requests per second and about 0.14 cores, and the error ratio stayed about 0.2%. Latency p95 stayed about 24 ms. Resident memory stayed about 70 MB.

`batch-1` (about 22:43–22:53) and `batch-2` (about 23:03–23:13) stayed near 20 requests per second, with the error ratio about 0.1%. App CPU rose to about 0.14 cores. `batch-bad` (about 23:23–23:33) kept that CPU and that request rate, and the error ratio rose to about 20%. Latency p50 fell from about 11 ms on the healthy jobs to about 7 ms. `tail` (about 23:33–23:43) returned to about 20 requests per second, about 0.05 cores, and an error ratio about 0.2%. Resident memory stayed about 70 MB.

The quiet-day fit flagged all 40 `batch-1` samples and all 40 `batch-2` samples. It named `req_rate` on 37 of the `batch-1` samples and on 36 of the `batch-2` samples. It flagged all 40 `batch-bad` samples and named `req_rate` on every one. It flagged 39 of 40 `tail` samples and named `node_mem_used_frac` on 36 of them. `between-2`, still on the quiet envelope and before the ill job, was already 40 of 40 flagged, with `node_mem_used_frac` on 38.

The job fit flagged 0 of 40 `batch-1` samples and 1 of 40 `batch-2` samples. It flagged all 40 `batch-bad` samples and named `lat_p50` on every one. It flagged 35 of 40 `tail` samples and named `node_mem_used_frac` on 27 of them. `batch-1` logged `regime batch=on ON` and left `demo_fault_active` off. The node memory fraction moved from about 0.051 in `quiet` to about 0.053 by `tail`. A leftover that stays after the cause is gone is the module 1 leak. On this run, `tail` returned to the quiet request rate, app CPU, and error ratio.

</details>

## 5. Stop the load

```powershell
.\scripts\lab.ps1 load-stop
```

```bash
./scripts/lab.sh load-stop
```

`down` stops the module 1 stack when you are finished with the module.

## When you are done

You are complete when you can:

- Point to healthy-job and ill-job timestamps with raw units.
- Explain why `batch-1` is normal and `batch-bad` is a fault.
- Compare manifest and chapter baselines.
- Say what remains uncertain and name one next check.

**Next:** [Module 4: the morning](../04-morning/README.md)
