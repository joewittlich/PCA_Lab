# Module 4, lesson 3: the overlapping morning

**Type:** Live lesson
**Previous:** [Lesson 2: three hops](lesson-2-three-hops.md)
**Next:** [Bonus: how do we sort chaos](lesson-4-sort-chaos.md)

This is the third lesson of [Module 4](README.md). Do it after lesson 2. The question is what one score names when several transient faults are true in the same window, and what it cannot.

## The learner question

What can one reconstruction score name when several low-rate mechanisms overlap, and what can it not settle?

## Run card

| Setting | Value |
|---|---|
| Stack | `up-morning` |
| Dashboard | **SRE PCA Lab - Morning** |
| Load | `LOAD_SCRIPT=/scripts/load-morning.js ./scripts/lab.sh load-bg 100m 20` |
| Scenario | `scenario --profile morning-open` |
| Comparisons | `morning-user` and `morning` |
| Report directories | `reports/module4-open-user/` and `reports/module4-open/` |
| Stop | `load-stop`, then `down-morning` if finished |

Use [live prerequisites](../../start/live-prerequisites.md), [report anatomy](../../reports/report-anatomy.md), and [the glossary](../../concepts/glossary.md) when setup or metric names need clarification.

## What you need

- Complete Lesson 2 before this open-mechanism lesson.
- The morning stack is active.
- The load uses `load/load-morning.js`.
- You will compare `morning-user` and `morning` fits.

## What you will observe

- One open chapter containing several low-rate mechanisms.
- What a wider feature set names.
- Which mechanism combinations remain ambiguous.

## Where help is

- [PCA method guide](../01-one-service/en-US/pca-method.md) for score limits.
- [Report anatomy](../../reports/report-anatomy.md) for report comparison.
- [Troubleshooting](../../reference/troubleshooting.md) for morning-stack or feature-set failures.

`open` is one labeled chapter. It is not seven hidden faults. The pipeline stays on. An auth failure in the middle of the chapter recovers before the chapter ends.

Use the same morning stack. The dashboard is **SRE PCA Lab - Morning**.

## 1. Load, then the scenario

The load is 100 minutes, and the scenario is 70 minutes.

```powershell
$env:LOAD_SCRIPT = "/scripts/load-morning.js"
.\scripts\lab.ps1 load-bg 100m 20
Remove-Item Env:LOAD_SCRIPT
.\scripts\lab.ps1 scenario --profile morning-open
```

```bash
LOAD_SCRIPT=/scripts/load-morning.js ./scripts/lab.sh load-bg 100m 20
./scripts/lab.sh scenario --profile morning-open
```

| Clock | Length | Chapter | What to record |
|---|---|---|---|
| 0:00 | 15 min | morning | The pipeline is on. Token refresh is succeeding. |
| 0:15 | 40 min | open | Two mechanisms you can see, each with a local timestamp and a raw measurement. |
| 0:55 | 15 min | tail | Injections are off. The pipeline stays on. |
| 1:10 | | done | Copy the run ID the scenario prints. |

## 2. First pass: observe and ask

Write the run ID. Pick two mechanisms you can actually see on the dashboard during `open`. For each, write a local timestamp, the series, and the units. Say whether they overlap. "I don't know yet" is a starting point if a panel does not move.

### Choose help for your question

Use the [method guide](../01-one-service/en-US/pca-method.md#find-the-explanation-you-need) when you want to check an idea about the score.

<details>
<summary>What is on during open</summary>

All of these are true together, at low rates, for the whole chapter except the token:

- The queue throttles a fraction of publishes. The producer retries twice more.
- A few messages are poison. The worker nacks them, and the queue dead-letters them after the retry budget. Depth and the dead-letter rate can move differently.
- A short fraction of store transactions deadlock.
- Simulated disk fill adds latency inside the store. The gauge is the fill. Nothing writes the host disk full.
- Catalog can return 404 for a key the producer has published and the worker has not written yet.
- For two minutes in the middle of the chapter, refresh returns 401, then it succeeds again before `open` ends.

The fault timeline shows the injected faults. The healthy pipeline is the other panel.

</details>

## 3. Fit the same window twice

This is two fits of one run, not the second pass.

```powershell
.\scripts\lab.ps1 analyze --source prometheus --run latest --features morning-user --reports-dir reports/module4-open-user
.\scripts\lab.ps1 analyze --source prometheus --run latest --features morning --reports-dir reports/module4-open
```

```bash
./scripts/lab.sh analyze --source prometheus --run latest --features morning-user --reports-dir reports/module4-open-user
./scripts/lab.sh analyze --source prometheus --run latest --features morning --reports-dir reports/module4-open
```

Both fits use the manifest baseline, the healthy pipeline. For `open`, write the flagged fraction on each fit and the series named on the morning fit.

## 4. Second pass: revisit and explain

Use the same run and the two measurements you wrote.

Does the series the morning fit named belong to either of the mechanisms you saw? Name one thing that was true in the window and that this one score does not settle. The page does not have a single root cause the score was supposed to find.

Stop the load when you are done. Bring the stack down when you are done with the module.

## When you are done

You are complete when you can:

- Name at least two mechanisms visible in raw measurements.
- Explain what the morning fit named.
- Say what the one score cannot settle.
- Name one user-impact check and one uncertainty.

**Next:** [Bonus: how do we sort chaos](lesson-4-sort-chaos.md)

```powershell
.\scripts\lab.ps1 load-stop
.\scripts\lab.ps1 down-morning
```

```bash
./scripts/lab.sh load-stop
./scripts/lab.sh down-morning
```
