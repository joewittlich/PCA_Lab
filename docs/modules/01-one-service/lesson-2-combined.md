# Module 1, lesson 2: combined faults

**Type:** Live lesson
**Previous:** [Lesson 1: single faults](lesson-1-single-faults.md)
**Next:** [Module 2: dependencies](../02-dependencies/README.md)

Run this after [lesson 1](lesson-1-single-faults.md). This session adds retries, a downstream timeout, and a memory leak. You will use Grafana and the report to see what each change adds to the investigation. The module page is [Module 1](README.md).

The scenario is three hours. The load command below is three and a half hours, so traffic is still flowing when the scenario finishes. You can leave. Prometheus keeps the series for 15 days, and `analyze --run latest` reopens the recorded window.

This is one service. The chapters reproduce the shape of those incidents in the same 11 descriptors. They are not a second application and not a second notebook.

Rebuild the demo app before the first long session, so the new fault endpoints are in the image. `up` does that. k6 reads `load/load.js` from the repository, so that file does not need an image rebuild.

## The learner question

How do retries, downstream timeout, and a lingering memory state change the service evidence and reconstruction-error explanation?

## Run card

| Setting | Value |
|---|---|
| Stack | Module 1 core stack |
| Dashboard | **SRE PCA Lab - Demo App** |
| Load | `load-bg 3h30m 20` |
| Scenario | `scenario --profile long` |
| Feature set | `app`, the original 11 descriptors |
| Analysis | `analyze --source prometheus --run RUN_ID --reports-dir reports/long-run` |
| Optional comparison | `deseason stl --period 20` |
| Stop | `load-stop`, then `down` |

Before the lesson, complete [live prerequisites](../../start/live-prerequisites.md). Use [the report anatomy](../../reports/report-anatomy.md) for artifact names and [the glossary](../../concepts/glossary.md) for metric terms.

## What you need

- Complete Lesson 1 first.
- The Module 1 stack can be rebuilt with `up`.
- Two terminals are available.
- The load remains running for the full scenario.

## What you will observe

- Long retry, timeout, memory, and recovery chapters.
- How a fault can persist after its active gauge clears.
- How seasonality removal changes a finished run.
- How chapter flags differ from held-out normal samples.

## Where help is

- [PCA method guide](en-US/pca-method.md) for reconstruction error and report evidence.
- [Report anatomy](../../reports/report-anatomy.md) for each output file.
- [Troubleshooting](../../reference/troubleshooting.md) for stack or analysis failures.

## 1. Start the stack

Use the same `up` and `status` steps as the first session. Every Prometheus target should be `up`.

## 2. Start load and leave it running

In terminal 1:

```bash
./scripts/lab.sh load-bg 3h30m 20
```

```powershell
.\scripts\lab.ps1 load-bg 3h30m 20
```

`load-bg` records the load and returns. k6 keeps running until the duration ends, or until you run `load-stop`. The same 5-minute traffic wave is still there. Three hours contains enough of those waves for a seasonal pass to matter.

## 3. Run the long scenario

In terminal 2, within a few minutes of starting the load:

```bash
./scripts/lab.sh scenario --profile long
```

```powershell
.\scripts\lab.ps1 scenario --profile long
```

`--baseline-min`, `--fault-min`, and `--gap-min` belong to the default profile. The long profile uses the timeline below. Ctrl+C clears the faults, releases the held memory, and records `scenario.end` with `"status": "interrupted"`.

The manifest at `reports/runs/<run_id>.json` stores the plan at the start and fills each chapter's start and end as it happens. The first `fault ... ON` is still the latency chapter, so the training interval is the 30 minutes of loaded baseline.

| Clock | Length | Chapter | What changes |
|---|---|---|---|
| 0:00 | 30 min | baseline | Faults off. This is the training window. |
| 0:30 | 5 min | latency | +300 ms on each request. Same fault as the first session. |
| 0:35 | 10 min | recovery | Faults off. |
| 0:45 | 5 min | cpu | Background CPU burner. |
| 0:50 | 10 min | recovery | Faults off. |
| 1:00 | 5 min | errors | About 20% of requests return HTTP 500. No retries yet. |
| 1:05 | 10 min | recovery | Faults off. |
| 1:15 | 30 min | retry-ramp | Failed attempts can be retried. |
| 1:45 | 30 min | downstream-timeout | A downstream call exceeds the app's time limit. |
| 2:15 | 15 min | leak | The app holds 64 MB more. |
| 2:30 | 10 min | leak-held | Allocation stops and the leak gauge turns off. |
| 2:40 | 20 min | healthy-after-leak | No labeled fault. |
| 3:00 | | done | The scenario end is recorded. |

The opening three faults are the same knobs as the first session, held a little longer so each one is readable on a three-hour plot. The recovery gaps are 10 minutes so `rate()[1m]` from one chapter has faded before the next chapter is scored.

## 4. First pass: observe and ask

Choose one question and a local time window in Grafana. RSS is resident memory, or memory the process currently occupies. In-flight requests are requests the app is still handling.

| Chapter | Question to investigate |
|---|---|
| Retries | Can requests take longer while they still succeed? |
| Downstream timeout | Can the app finish requests at about the same rate while more of those responses are errors? |
| Memory leak and recovery | Can memory use stay high after the fault label clears? |

Record the run ID, window, and a raw measurement with units. Describe what changed and write an initial explanation or question. “I don’t know yet” is a valid answer. When the scenario ends, replace `RUN_ID` with the ID it printed and run the analysis below.

```bash
./scripts/lab.sh analyze --source prometheus --run RUN_ID --reports-dir reports/long-run
```

```powershell
.\scripts\lab.ps1 analyze --source prometheus --run RUN_ID --reports-dir reports/long-run
```

Open `reports/long-run/recon_error.png`. Find the same local window and record what the score did.

### Choose help for your question

Use the [method guide](en-US/pca-method.md#find-the-explanation-you-need) when you need help interpreting the score. Open the chapter notes when you are ready to check your first idea.

<details>
<summary>Check how the faults affect the readings</summary>

**Retries.** A failed attempt is tried again inside the same request, with a short pause between tries. Early in the ramp most failures are hidden by a later success, and the request simply takes longer. Later in the ramp the retries run out, so the error ratio and the latency are high together. k6's extra attempt multiplies that load for this chapter only. The request rate can rise here because each client retry is its own HTTP request.

**Downstream timeout.** The server sleeps until the 1 s budget and then returns 504. It does not sleep the remaining second. In the lab's descriptors, request rate counts every completed response, including 504, so the rate stays near the offered load while `error_ratio` and latency carry the timeout. A caller that gave up would see those 504s as timeouts. k6 waits 500 ms past the server budget so the response is what gets recorded.

**Memory leak and recovery.** Stopping the leak turns `demo_fault_active{type="leak"}` off and leaves the process resident set where it is. The last 20 minutes are unlabeled on purpose. A higher memory level can contribute to a flag in that window. Check the raw RSS series and the top contributor before deciding what caused the score. The memory is released after `scenario done`.

Docker Desktop's `node_mem_used_frac` and `node_cpu_busy` can change with activity outside the demo app. If those series dominate the score, see the [Lesson 1 comparison](lesson-1-single-faults.md#choose-help-for-your-question) for how to preserve the original report while testing a different set of measurements.

</details>

## 5. Second pass: revisit and explain

Return to the same run ID, local window, and raw measurement. Use the original chart and score to revise your first explanation. Say which reading supports the revision, what the score adds, and what remains uncertain.

### Compare analyses with and without seasonality removal

For this optional comparison, replace `RUN_ID` with the ID in your notes. Use the original report in `reports/long-run` for the analysis without seasonality removal. The command below saves the analysis with seasonality removal to its own directory.

```bash
./scripts/lab.sh analyze --source prometheus --run RUN_ID --deseason stl --period 20 --reports-dir reports/long-run-deseason
```

```powershell
.\scripts\lab.ps1 analyze --source prometheus --run RUN_ID --deseason stl --period 20 --reports-dir reports/long-run-deseason
```

The analysis uses the manifest baseline, which covers loaded traffic up to two minutes before the latency chapter. Thirty minutes leaves enough samples for `baseline_rule` `manifest`.

The analysis with `--deseason stl` estimates and removes a seasonal component from the full run before fitting. The period is 20 samples because the traffic wave is 300 s and the default step is 15 s. This is a retrospective comparison. The seasonal estimate can use observations after the time under review. Compare the chapter tables to see how the change affects quiet gaps and incidents.

`summary.json` includes a `chapters` list when the manifest has chapters. Each entry has the flagged fraction, the seconds from the chapter start to the first flagged sample, and the top contributors in the order they first appear among flagged rows. For the timeout chapter, that order is the handoff to look for: latency, then in-flight requests, then errors. A chapter with no flagged sample has `seconds_to_first_flag` null.

The held-out normal row still mixes every unlabeled, non-baseline sample, including the post-leak tail. Use the chapter rows named `recovery-*`, `leak-held`, and `healthy-after-leak` when you want those stretches separate. Samples after `scenario.end` stay in `after_run`.

Plots and `scores.csv` are written in the reports directory you named. Both directories are gitignored with the rest of `reports/`.

The live exporter is a third comparison, not part of the script. During the last hour its default training window is the most recent 30 minutes, so a slow ramp can fall inside what it treats as normal. The one-shot analysis above keeps the original baseline and still flags that ramp. See [src/sre_pca/README.md](../../../src/sre_pca/README.md) for the exporter's own checks.

### Compare the evidence before changing an alert

Read the same two chapters in both output directories. Choose one recovery gap and one fault chapter.
For each, compare the number of samples, the flagged fraction, and the time to the first flag.
Check the raw measurements at the first crossing. During the leak tail, compare resident memory
with request success and request time. A memory level shift can matter for capacity even when users
can still complete requests.

Tell a partner which change in the results matters for a responder and which evidence you would
need before testing the change on live traffic. On your own, write both sides of that exchange.
Use the [method guide](en-US/pca-method.md#use-the-artifacts-from-this-lab) to check the assumptions in your comparison.

For a model release exercise, use the two reports to propose a decision and a rollback check. [Practice a release decision](en-US/pca-mlops.md#practice-a-release-decision).

## 6. Stop

```bash
./scripts/lab.sh load-stop
```

```powershell
.\scripts\lab.ps1 load-stop
```

Stop the stack with `down` when you are finished. That keeps the Prometheus history, so you can analyze this run later with `--run <run_id>`.

## When you are done

You are complete when you can:

- Choose and revisit one retry, timeout, recovery, or memory-tail timestamp.
- Support an observation with a raw measurement and unit.
- Explain whether the manifest baseline and chapter table reflect a healthy loaded period.
- Compare at least one fault or recovery chapter with and without seasonality removal.
- Describe what the PCA score adds and what it cannot settle.
- Name one next check for a responder.

**Next:** [Module 2: dependencies](../02-dependencies/README.md)
