# Module 3, lesson 1: the busy day

**Type:** Live lesson
**Previous:** [Module 3 overview](README.md)
**Next:** [Lesson 2: the job](lesson-2-the-job.md)

This is the first lesson of [Module 3](README.md). Module 1 and module 2 stay as they are. This lesson stays on one service.

## The learner question

When does a busier healthy stretch look incident-like, and what changes after removing the repeating envelope?

## Run card

| Setting | Value |
|---|---|
| Stack | Module 1 core stack |
| Dashboard | **SRE PCA Lab - Demo App** |
| Load | `LOAD_SCRIPT=/scripts/load-day.js ./scripts/lab.sh load-bg 1h40m 20` |
| Scenario | `scenario --profile day` |
| Comparisons | Manifest baseline and `deseason stl --period 120` |
| Report directories | `reports/module3-day/` and `reports/module3-day-deseason/` |
| Stop | `load-stop`, then `down` if finished |

Use [live prerequisites](../../start/live-prerequisites.md), [report anatomy](../../reports/report-anatomy.md), and [the glossary](../../concepts/glossary.md) when setup or metric names need clarification.

## What you need

- The dependency stack is down.
- The Module 1 app is rebuilt for arrival and batch controls.
- `load/load-day.js` is set only for the load command.
- Two terminals are available.

## What you will observe

- A healthy quiet level and a healthy four-times-busy level.
- Whether reconstruction error flags high traffic.
- Whether seasonality removal changes the busy chapter.

## Where help is

- [PCA method guide](../01-one-service/en-US/pca-method.md) for reconstruction error and relationship changes.
- [Report anatomy](../../reports/report-anatomy.md) for baseline, score, and chapter tables.
- [Troubleshooting](../../reference/troubleshooting.md) for stack or time-window failures.

The question is when a busier healthy stretch looks like an incident. The 5-minute sine from module 1 stays. Under it, arrivals sit at the usual level, then at four times that level, then back. Nothing in this lesson returns HTTP 500s on purpose.

Request rate is `req_rate`, in requests per second. The dashboard **SRE PCA Lab** plots that rate. Its clock is the local time on this computer. The run id stays the id the scenario prints. In-flight on that dashboard is the raw gauge. The report column `inflight` is the one-minute average.

## 1. Start the module 1 stack

If the dependency stack is running, bring it down first. `up` rebuilds the app so `GET /fault` includes `arrival_scale`.

```powershell
.\scripts\lab.ps1 down-dependencies
.\scripts\lab.ps1 up
```

```bash
./scripts/lab.sh down-dependencies
./scripts/lab.sh up
```

`down-dependencies` is a no-op when those containers are already gone. `status` should show the module 1 targets up, and no `db` or `external`.

## 2. Load, then the scenario

`load-bg` records the load and returns. Set `LOAD_SCRIPT` for that command only. The load is 1 hour 40 minutes, and the scenario is 70 minutes. Clear the variable after `load-bg` returns so the next plain `load` uses `load.js`.

```powershell
$env:LOAD_SCRIPT = "/scripts/load-day.js"
.\scripts\lab.ps1 load-bg 1h40m 20
Remove-Item Env:LOAD_SCRIPT
.\scripts\lab.ps1 scenario --profile day
```

```bash
LOAD_SCRIPT=/scripts/load-day.js ./scripts/lab.sh load-bg 1h40m 20
./scripts/lab.sh scenario --profile day
```

`load-bg` returns as soon as k6 is up. Start the scenario in this terminal once that load is running. Quiet is scale 1, about half to one and a half times the base 20 requests per second. Busy is scale 4, about two to six times that base. The bands do not meet. The sine still moves inside each level.

| Clock | Length | Chapter | What to record |
|---|---|---|---|
| 0:00 | 15 min | quiet | One local timestamp and the request rate, in requests per second. |
| 0:15 | 15 min | busy | One local timestamp and the request rate. Did the error ratio move? |
| 0:30 | 15 min | quiet-2 | |
| 0:45 | 15 min | busy-2 | |
| 1:00 | 10 min | close | |
| 1:10 | | done | Copy the run ID the scenario prints. |

## 3. First pass: observe and ask

Write the run ID, one local timestamp from `quiet`, one from `busy`, and the request rate at each, with units. Describe what changed in one sentence, or write one question. "I don't know yet" is a starting point.

The fault timeline on the dashboard does not show arrival. Arrival is not a fault. The request-rate panel is the reading for this lesson.

### Choose help for your question

Use the [method guide](../01-one-service/en-US/pca-method.md#find-the-explanation-you-need) when you want to check an idea about the score.

<details>
<summary>What each chapter changes</summary>

**quiet.** The day-load script is running and `arrival_scale` is 1. No fault is on. This stretch is the training window when `baseline_rule` is `manifest`.

**busy.** The scenario sets `arrival_scale` to 4. The first `regime arrival=4 ON` event ends that training window. The service is still healthy: the change is how many requests arrive.

**quiet-2 and busy-2.** The same two levels again, so the cycle is visible twice.

**close.** Scale returns to 1. This stretch is unlabeled. It is there so the recording is long enough for the season length in the next section.

The k6 poll reads the scale about every 5 seconds. Chapters are many minutes long, so that lag is not the thing to explain.

</details>

## 4. Fit the same window twice

This is two fits of one run, not the second pass. The second pass is the next section. Come back to the timestamps you wrote.

```powershell
.\scripts\lab.ps1 analyze --source prometheus --run latest --reports-dir reports/module3-day
.\scripts\lab.ps1 analyze --source prometheus --run latest --deseason stl --period 120 --reports-dir reports/module3-day-deseason
```

```bash
./scripts/lab.sh analyze --source prometheus --run latest --reports-dir reports/module3-day
./scripts/lab.sh analyze --source prometheus --run latest --deseason stl --period 120 --reports-dir reports/module3-day-deseason
```

Both fits use the original 11 descriptors. The first uses the manifest baseline, which ends at the start of `busy`. The second removes a repeating cycle before that fit. `--period 120` is the quiet-plus-busy envelope: 30 minutes at a 15-second step. Period 20 would remove the 5-minute sine and leave the envelope. A full day at this step is period 5760. This run is not that day.

Leave `--period` at 120. This recording is two quiet-plus-busy cycles plus the 10-minute close, so it is not a whole number of periods. A flag on the second cycle is a reading of that length.

STL uses the whole recording, including samples from later chapters. It is a reading of a finished run.

Check `baseline_rule` on the first report. For `busy` and `busy-2`, write the flagged fraction from each report. On a chapter line, contributors are ordered by how many flagged samples named them, and that count is printed beside the name. A busier stretch can sit on the component the sine already taught. Reconstruction error rises when the joint behavior leaves the kept components, so `busy` may stay under the threshold. Write the fraction you got.

## 5. Second pass: revisit and explain

Return to the same run ID, the same two timestamps, and the same two request rates.

Revise the sentence from the first pass. Which reading supports the revision? What does the score add to the request-rate panel? If `busy` was flagged, say what the chapter named and whether the deseasoned fit still flagged it. If `busy` was not flagged, say that the rate changed and the score did not call the level an incident.

One fact about the score is enough to add: the fit keeps enough components to explain about 90% of baseline variance, and a sample is flagged when its reconstruction error crosses the baseline threshold.

Write your own note before you open the recorded run.

<details>
<summary>Recorded run 20261130T025102Z</summary>

Open this after your own first pass. It is one completed run.

`baseline_rule` was `manifest` in both reports. Training was about 20:51–21:04 local time, before `busy`. The fit kept 5 components, 93.7% of baseline variance, threshold 2.14. The deseasoned fit kept 2 components, 96.5%, threshold 2.38. Reports: `reports/module3-day/` and `reports/module3-day-deseason/`.

Around 20:51–21:06 local time, `quiet` request rate was about 20 requests per second, app CPU about 0.05 cores, and the error ratio about 0.2%. Around 21:06–21:21, `busy` was about 79 requests per second and about 0.15 cores, and the error ratio stayed about 0.2%. Latency p95 stayed about 24 ms. Resident memory stayed about 70 MB. `busy-2` matched `busy`.

The manifest fit flagged 53 of 60 `busy` samples and 59 of 60 `busy-2` samples. It named `app_rss_mb` on 44 of the `busy` samples. Request rate and CPU moved together, so they stayed inside the kept components. Memory barely moved and was the leftover the chapter named.

The deseasoned fit, `--period 120`, flagged 8 of 60 `busy` samples, with the first flag 780 seconds into the chapter. It flagged 59 of 60 `quiet-2` samples, all 60 `busy-2` samples, and all 40 `close` samples. Removing the envelope calmed the first busy stretch. It did not calm the second cycle. The recording is two cycles plus the 10-minute close, so the seasonal estimate is not an even number of periods.

</details>

## 6. Stop the load

The scenario finishes before the load does. Stop k6 when you are done reading.

```powershell
.\scripts\lab.ps1 load-stop
```

```bash
./scripts/lab.sh load-stop
```

Leave the stack up if you are going on to lesson 2.

## When you are done

You are complete when you can:

- Point to quiet and busy timestamps with request rate units.
- Explain why `baseline_rule` is `manifest`.
- Compare busy chapters with and without seasonality removal.
- Name what a missed flag or surprising score would contribute to the explanation.

**Next:** [Lesson 2: the job](lesson-2-the-job.md)
