# Module 4, lesson 2: three hops

**Type:** Live lesson
**Previous:** [Lesson 1: the job](lesson-1-the-job.md)
**Next:** [Lesson 3: the overlapping morning](lesson-3-overlapping-morning.md)

This is the second lesson of [Module 4](README.md). The question is how a user-facing failure can be the store, the black box, or the token. The user series show the symptom. The hop series are what separate them.

## The learner question

How can one user-facing symptom come from the store, a black-box file service, or the auth token?

## Run card

| Setting | Value |
|---|---|
| Stack | `up-morning` |
| Dashboard | **SRE PCA Lab - Morning** |
| Load | `LOAD_SCRIPT=/scripts/load-morning.js ./scripts/lab.sh load-bg 80m 20` |
| Scenario | `scenario --profile morning-hops` |
| Comparisons | `morning-user` and `morning` |
| Report directories | `reports/module4-hops-user/` and `reports/module4-hops/` |
| Stop | `load-stop` |

Use [live prerequisites](../../start/live-prerequisites.md), [report anatomy](../../reports/report-anatomy.md), and [the glossary](../../concepts/glossary.md) when setup or metric names need clarification.

## What you need

- The morning stack is active.
- The load uses `load/load-morning.js`.
- You will compare `morning-user` and `morning` fits.
- One run includes the deadlock, files, and auth chapters.

## What you will observe

- A store lock and pool wait.
- A files or black-box failure.
- An auth refresh failure.
- Which hop series are visible only in the wider fit.

## Where help is

- [PCA method guide](../01-one-service/en-US/pca-method.md) for reconstruction evidence.
- [Report anatomy](../../reports/report-anatomy.md) for both report directories.
- [Troubleshooting](../../reference/troubleshooting.md) for morning-stack or feature-set failures.

Use the same morning stack as lesson 1. If you brought it down, start it again with `up-morning` before the load. The dashboard is **SRE PCA Lab - Morning**.

The pipeline is already on during the opening. That stretch is the baseline. The first regime or fault `ON` is `deadlock`, so `baseline_rule` `manifest` includes the healthy job.

## 1. Load, then the scenario

The load is 80 minutes, and the scenario is 55 minutes.

```powershell
$env:LOAD_SCRIPT = "/scripts/load-morning.js"
.\scripts\lab.ps1 load-bg 80m 20
Remove-Item Env:LOAD_SCRIPT
.\scripts\lab.ps1 scenario --profile morning-hops
```

```bash
LOAD_SCRIPT=/scripts/load-morning.js ./scripts/lab.sh load-bg 80m 20
./scripts/lab.sh scenario --profile morning-hops
```

| Clock | Length | Chapter | What to record |
|---|---|---|---|
| 0:00 | 15 min | morning | The pipeline is on. Token refresh is succeeding. |
| 0:15 | 8 min | deadlock | One local timestamp and one raw measurement, with units. |
| 0:23 | 5 min | after-deadlock | |
| 0:28 | 8 min | files | One local timestamp and one raw measurement, with units. |
| 0:36 | 5 min | after-files | |
| 0:41 | 8 min | auth | One local timestamp and one raw measurement, with units. |
| 0:49 | 6 min | tail | The pipeline is still on. |
| 0:55 | | done | Copy the run ID the scenario prints. |

## 2. First pass: observe and ask

Write the run ID and the three timestamps. For each, name the series you read and the units. A user 5xx ratio is a fraction of requests. Lock wait is seconds. An auth refresh failure rate is failures per second. Describe the three stretches in one sentence, or write one question. "I don't know yet" is a starting point.

### Choose help for your question

Use the [method guide](../01-one-service/en-US/pca-method.md#find-the-explanation-you-need) when you want to check an idea about the score.

<details>
<summary>What each chapter changes</summary>

**morning.** The producer, the worker, the store, and sync are doing the job. Catalog reads the store. Checkout reads the store and the black box. Tokens last a few seconds and refresh. No fault gauge is on.

**deadlock.** A fraction of store transactions abort and hold a pool slot. Lock-wait time is that hold. Pool-wait time is the time other callers spend getting a slot. Catalog reads the store, so a user 5xx can come from here. Sync reads the change log, which does not take that abort.

**files.** The black box returns 500 on read and upsert. Sync's upsert error ratio is the caller's view of that box. Catalog does not call the box. Checkout does, and it retries twice more before it returns 502.

**auth.** Refresh returns 401, and a new token does too, until the chapter ends. Callers keep the token they have until it expires, then their user requests return 401. A successful refresh is not this chapter.

The fault timeline shows these three. It does not show the healthy pipeline.

</details>

## 3. Fit the same window twice

This is two fits of one run, not the second pass.

```powershell
.\scripts\lab.ps1 analyze --source prometheus --run latest --features morning-user --reports-dir reports/module4-hops-user
.\scripts\lab.ps1 analyze --source prometheus --run latest --features morning --reports-dir reports/module4-hops
```

```bash
./scripts/lab.sh analyze --source prometheus --run latest --features morning-user --reports-dir reports/module4-hops-user
./scripts/lab.sh analyze --source prometheus --run latest --features morning --reports-dir reports/module4-hops
```

Both fits use the manifest baseline. The first has the user series only. The second adds queue depth, dead letters, batch CPU, store lock wait, store pool wait, simulated disk fill, sync error ratio, sync latency, and auth refresh failures.

Check that `baseline_rule` is `manifest` on both, and that the training window is the opening where the pipeline was already on. For each of `deadlock`, `files`, and `auth`, write the flagged fraction on each fit and the series named beside it. If a hop series did not move, say that. If the user fit names a leftover, say that.

## 4. Second pass: revisit and explain

Use the same run, the same three timestamps, and the same measurements.

Which of the three moved a hop series that the user-facing fit does not contain? Which user series moved in more than one chapter? One sentence on what the wider fit can separate, and what it still cannot.

Stop the load when you are done with this run.

```powershell
.\scripts\lab.ps1 load-stop
```

```bash
./scripts/lab.sh load-stop
```

Leave the morning stack up if you are going on to lesson 3.

## When you are done

You are complete when you can:

- Point to one raw measurement for deadlock, files, and auth chapters.
- Say which hop moved outside the user-facing fit.
- Compare both fits against the same timestamp.
- Name one mechanism the score cannot settle.

**Next:** [Lesson 3: the overlapping morning](lesson-3-overlapping-morning.md)
