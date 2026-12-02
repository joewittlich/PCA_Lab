# Module 4, lesson 1: the job

**Type:** Live lesson
**Previous:** [Module 4 overview](README.md)
**Next:** [Lesson 2: three hops](lesson-2-three-hops.md)

This is the first lesson of [Module 4](README.md). The question is when the batch is the morning's work, and when a consumer that stops acknowledging turns that work into an incident.

## The learner question

When is the morning batch ordinary, and when does a consumer that stops acknowledging turn it into an incident?

## Run card

| Setting | Value |
|---|---|
| Stack | `up-morning` |
| Dashboard | **SRE PCA Lab - Morning** |
| Load | `LOAD_SCRIPT=/scripts/load-morning.js ./scripts/lab.sh load-bg 70m 20` |
| Scenario | `scenario --profile morning` |
| Comparisons | `morning-user` with manifest baseline and `morning` with `--train-chapters batch` |
| Report directories | `reports/module4-morning-user/` and `reports/module4-morning-job/` |
| Stop | `load-stop`, then `down-morning` if finished |

Use [live prerequisites](../../start/live-prerequisites.md), [report anatomy](../../reports/report-anatomy.md), and [the glossary](../../concepts/glossary.md) when setup or metric names need clarification.

## What you need

- Module 1 and Module 2 stacks are down.
- `up-morning` is active and the morning dashboard is reachable.
- `load/load-morning.js` is set only for the load command.
- You will use `morning-user` and `morning` feature sets, not `app`.

## What you will observe

- A quiet user baseline.
- A healthy morning pipeline.
- A stuck consumer that leaves queue depth and catalog state changed.
- How user and hop feature sets disagree or agree.

## Where help is

- [PCA method guide](../01-one-service/en-US/pca-method.md) for score and contributor interpretation.
- [Report anatomy](../../reports/report-anatomy.md) for morning reports.
- [Troubleshooting](../../reference/troubleshooting.md) for stack, feature-set, or report failures.

User request rate is `user_req_rate`, in requests per second, summed across catalog and checkout. Queue depth is `queue_depth`, in messages waiting to be delivered. The dashboard **SRE PCA Lab - Morning** plots both. Its clock is the local time on this computer. The run id stays the id the scenario prints. In-flight on that dashboard is the raw gauge. The report column `user_inflight` is the one-minute average.

The **SRE PCA Lab - Demo App** board receives none of this load. Leave it. `--features app` scores that idle service. This lesson does not use it.

## 1. Start the morning stack

If the module 1 or module 2 stack is what is running, bring it down first. `up-morning` builds the pipeline and points Prometheus at `prometheus.morning.yml`.

```powershell
.\scripts\lab.ps1 down
.\scripts\lab.ps1 down-dependencies
.\scripts\lab.ps1 up-morning
```

```bash
./scripts/lab.sh down
./scripts/lab.sh down-dependencies
./scripts/lab.sh up-morning
```

`down` and `down-dependencies` are no-ops when those containers are already gone. `status` should show the morning jobs up: `auth`, `queue`, `batch`, `store`, `worker`, `files`, `sync`, `catalog`, and `checkout`, plus the usual collector, Prometheus, and the idle demo app.

## 2. Load, then the scenario

`load-bg` records the load and returns. Set `LOAD_SCRIPT` for that command only. The load is 70 minutes, and the scenario is 45 minutes. Clear the variable after `load-bg` returns so the next plain `load` uses `load.js`.

```powershell
$env:LOAD_SCRIPT = "/scripts/load-morning.js"
.\scripts\lab.ps1 load-bg 70m 20
Remove-Item Env:LOAD_SCRIPT
.\scripts\lab.ps1 scenario --profile morning
```

```bash
LOAD_SCRIPT=/scripts/load-morning.js ./scripts/lab.sh load-bg 70m 20
./scripts/lab.sh scenario --profile morning
```

`load-bg` returns as soon as k6 is up. Start the scenario in this terminal once that load is running. k6 calls catalog and checkout only.

| Clock | Length | Chapter | What to record |
|---|---|---|---|
| 0:00 | 15 min | quiet | One local timestamp and the user request rate, in requests per second. The pipeline is off. |
| 0:15 | 15 min | batch | One local timestamp and the user request rate. The pipeline is on. Did the error ratio move? |
| 0:30 | 10 min | stuck | One local timestamp and the queue depth, in messages. |
| 0:40 | 5 min | tail | |
| 0:45 | | done | Copy the run ID the scenario prints. |

## 3. First pass: observe and ask

Write the run ID, one local timestamp from `quiet`, one from `batch`, and the user request rate at each, with units. Write one timestamp from `stuck` and the queue depth there, with units. Describe what changed in one sentence, or write one question. "I don't know yet" is a starting point.

The fault timeline does not show the healthy pipeline. The pipeline panel is the reading for `batch`. The fault timeline is the reading for `stuck`.

### Choose help for your question

Use the [method guide](../01-one-service/en-US/pca-method.md#find-the-explanation-you-need) when you want to check an idea about the score.

<details>
<summary>What each chapter changes, and what the status codes mean</summary>

**quiet.** Catalog and checkout are under load. The batch thread is off. Seeded keys are already in the store, so a read of `hot-1` is 200. This stretch is the training window when `baseline_rule` is `manifest`.

**batch.** The scenario turns the morning pipeline on. The chapter is named `batch`. The regime kind is `pipeline`, not the demo-app `batch` burn from module 3. The producer is one thread. It publishes one message at a time. The worker writes the store. Sync upserts each committed row to the black box. No fault gauge is on. The first `regime pipeline=on ON` ends the manifest baseline.

**stuck.** The worker stops pulling. The producer keeps publishing. Queue depth rises. The dead-letter rate stays near zero, because a message that is never delivered is not dead-lettered. Catalog's latest key is the producer's cursor. That key is not in the store, so those reads return 404. Reads of the seeded key stay 200.

**tail.** The worker pulls again and the producer is off. This stretch is unlabeled.

**429** is the queue refusing a publish, or the black box refusing an upsert. The caller retries twice more, then stops.

**404** on catalog means the key is not in the store yet. **404** on the black box means the upsert has not landed. Checkout reads the black box. Catalog does not.

**500** is a failed transform, a store abort, or a black-box upsert. Checkout turns a black-box 500 into a user 502.

**401** is a token the auth service will not refresh. A successful refresh is ordinary and is part of the baseline.

**Deadlock** aborts one store transaction and holds its pool slot. That is lock-wait time. Time spent waiting to acquire a slot is pool-wait time. The process does not restart.

**Dead letter** is the queue counter after the worker's retry budget. Depth can fall while that counter rises. `stuck` is the other way around.

</details>

## 4. Fit the same window twice

This is two fits of one run, not the second pass. The second pass is the next section. Come back to the timestamps you wrote.

```powershell
.\scripts\lab.ps1 analyze --source prometheus --run latest --features morning-user --reports-dir reports/module4-morning-user
.\scripts\lab.ps1 analyze --source prometheus --run latest --features morning --train-chapters batch --reports-dir reports/module4-morning-job
```

```bash
./scripts/lab.sh analyze --source prometheus --run latest --features morning-user --reports-dir reports/module4-morning-user
./scripts/lab.sh analyze --source prometheus --run latest --features morning --train-chapters batch --reports-dir reports/module4-morning-job
```

The first fit uses the manifest baseline, which ends at the start of `batch`, and the user-facing series only. The second fit trains on the `batch` chapter and adds the hop series. Check `baseline_rule` on each report. The second one is `chapters` and names `batch`.

For `stuck`, write the flagged fraction from each report. On a chapter line, contributors are ordered by how many flagged samples named them, and that count is printed beside the name. The stuck chapter can sit under a threshold. Write the fraction you got.

## 5. Second pass: revisit and explain

Use the same run, the same timestamps, and the same measurements.

What did the user-facing fit call unusual in `batch`, and what did the job fit call unusual in `stuck`? If a fraction is zero, say what the score treated as ordinary. One sentence is enough: the healthy job was the morning's work, or the consumer that stopped acknowledging was the incident, or you cannot tell yet.

Stop the load when you are done with this run.

```powershell
.\scripts\lab.ps1 load-stop
```

```bash
./scripts/lab.sh load-stop
```

Leave the morning stack up if you are going on to lesson 2.

## When you are done

You are complete when you can:

- Point to quiet, batch, and stuck timestamps with units.
- Explain why the job fit uses `batch-1` as training data.
- Compare the user and hop fits on `stuck`.
- Name one uncertainty and one next check.

**Next:** [Lesson 2: three hops](lesson-2-three-hops.md)
