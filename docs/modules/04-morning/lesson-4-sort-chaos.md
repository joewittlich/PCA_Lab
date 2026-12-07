# Module 4, bonus: how do we sort chaos

**Type:** Live bonus
**Previous:** [Lesson 3: the overlapping morning](lesson-3-overlapping-morning.md)
**Next:** [Module 4 overview](README.md)

This is the bonus lesson of [Module 4](README.md). Do it after lesson 3. The question is not which rectangle was on. There is no rectangle. The question is which 15-second bins hurt a catalog or checkout caller, and whether the fit you already have can name a mechanism that was able to do that.

## The learner question

Which 15-second bins hurt a caller, and whether a user fit or morning fit can name a mechanism that could cause that hurt.

## Run card

| Setting | Value |
|---|---|
| Stack | `up-morning` |
| Dashboard | **SRE PCA Lab - Morning** |
| Load | `LOAD_SCRIPT=/scripts/load-morning.js ./scripts/lab.sh load-bg 90m 20` |
| Scenario | `scenario --profile morning-chaos` |
| Comparisons | `morning-user` and `morning` |
| Judge | `sre-chaos-judge --run latest` |
| Report directories | `reports/module4-chaos-*` |
| Stop | `load-stop` |

Use [live prerequisites](../../start/live-prerequisites.md), [report anatomy](../../reports/report-anatomy.md), and [the glossary](../../concepts/glossary.md) when setup or metric names need clarification.

## What you need

- Complete Lesson 3 before the chaos bonus.
- The load returns before the scenario starts.
- Both fits use `morning-user` and `morning`.
- The run ID and entropy seed are recorded.

## What you will observe

- One local bin that may hurt a catalog or checkout caller.
- How the user and morning fits classify that bin.
- Whether either fit can name an able mechanism.

## Where help is

- [PCA method guide](../01-one-service/en-US/pca-method.md) for score behavior.
- [Report anatomy](../../reports/report-anatomy.md) for report files.
- [Chaos judge](../../../src/sre_pca/chaos_judge.py) for result classification.
- [Troubleshooting](../../reference/troubleshooting.md) for stack or judge failures.

The pipeline stays on for the whole hour. Each armed publish attempt, worker loop, store slot, files attempt, and auth cycle draws on its own. A request whose token is still fresh does not draw. The batch interval is the job clock, not a draw. The draw is not a rate you can read off a chapter. The fault timeline on **SRE PCA Lab - Morning** stays empty. An empty timeline is not a healthy hour.

This page does not ask you to guess the root cause. You run one sample. The judge compares the two fits to a record the score is not given.

## 1. Load, then the scenario

The load is 90 minutes, and the scenario is 60 minutes. Start the scenario as soon as the load command returns. A long quiet gap at the front changes which rows get trained on, and the lesson does not want that gap.

```powershell
$env:LOAD_SCRIPT = "/scripts/load-morning.js"
.\scripts\lab.ps1 load-bg 90m 20
Remove-Item Env:LOAD_SCRIPT
.\scripts\lab.ps1 scenario --profile morning-chaos
```

```bash
LOAD_SCRIPT=/scripts/load-morning.js ./scripts/lab.sh load-bg 90m 20
./scripts/lab.sh scenario --profile morning-chaos
```

The scenario prints a run ID and a seed. Ordinary runs use UTC IDs; isolated batch runs use descriptive central labels. Copy both. Grafana's clock is the local time on this computer.

| Clock | Length | What to record |
|---|---|---|
| 0:00 | 60 min | One local timestamp, one series, one measurement, with units. |
| 1:00 | | done |

## 2. First pass: observe and ask

Write the run id. From the Morning board, write one local timestamp and one raw measurement. User status ratios are fractions of requests. User latency is seconds. Queue depth is messages. Dead letters are a rate per second. Lock wait and pool wait are seconds. Disk fill is a fraction from 0 to 1. Auth refresh failures are failures per second.

You do not have to name a mechanism. "I don't know yet" is a finished first pass.

### Choose help for your question

Use the [method guide](../01-one-service/en-US/pca-method.md#find-the-explanation-you-need) when you want to check an idea about the score.

<details>
<summary>What the draws are, and what the judge will count</summary>

A user is hurt only on catalog or checkout: a 5xx, a 401, a 404, a 429, or latency at the 0.25 second scale. A throttled publish that a retry then accepts is not that. A poison on a key the latest read never asks for is not that. A disk pause of a few milliseconds is not that. A lock on the sync change log does not exist; sync does not take the deadlock path.

The judge reads a sidecar under `reports/runs/`, which is not one of the fit's series. For each 15-second bin it says whether the user was hurt, whether each fit flagged the bin, and whether the named series was able to cause that hurt. Two mechanisms on one symptom series is `fail_ambiguous`. A series that did not clear its floor on an impact bin is `fail_flat`. A flagged quiet bin is `false_positive`. A bin the fit dropped is `lost_impact` or `lost_quiet`. A collector gap is `lost_gap`. None of those is a pass.

</details>

## 3. Fit the same window twice

This is two fits of one run, not the second pass. Do not pass `--features app`. Do not pass `--train-chapters` or `--baseline-minutes`.

```powershell
.\scripts\lab.ps1 analyze --source prometheus --run latest --features morning-user --reports-dir reports/module4-chaos-user
.\scripts\lab.ps1 analyze --source prometheus --run latest --features morning --reports-dir reports/module4-chaos
uv run sre-chaos-judge --run latest --user-dir reports/module4-chaos-user --morning-dir reports/module4-chaos --reports-dir reports/module4-chaos-judge
```

```bash
./scripts/lab.sh analyze --source prometheus --run latest --features morning-user --reports-dir reports/module4-chaos-user
./scripts/lab.sh analyze --source prometheus --run latest --features morning --reports-dir reports/module4-chaos
uv run sre-chaos-judge --run latest --user-dir reports/module4-chaos-user --morning-dir reports/module4-chaos --reports-dir reports/module4-chaos-judge
```

`baseline_rule` on both summaries should be `first_fraction`. The training rows are the front of the Prometheus window, which includes healthy traffic from before the draws were armed. The judge scores a bin when `t + 15 s > armed_at` and `t < scenario.end`. The first bucket can be labeled up to 15 s before arm and is still scored. A bucket that ends at or before arm is not. The fit may have trained on the prefix. That is the test, not a mis-configuration.

## 4. Second pass: read the judge

Use the same run and the same timestamp.

Find that time in the judge's table. Say which outcome the user fit gave it, and which outcome the morning fit gave it. Use the strings the judge prints: `hit`, `fail_ambiguous`, `fail_flat`, `fail_wrong`, `miss`, `false_positive`, `true_negative`, `lost_impact`, `lost_quiet`, and `lost_gap`. One sentence on what the wider fit could separate at that minute, and what it could not. Then stop.

Stop the load when you are done with this run.

```powershell
.\scripts\lab.ps1 load-stop
```

```bash
./scripts/lab.sh load-stop
```

Leave the morning stack up only if you still want the other lessons. The scenario's reset turns the draws off.

## When you are done

You are complete when you can:

- State the run ID and the printed seed.
- Read one local bin in both fit outcomes.
- Explain at least one lost or ambiguous result.
- Say what fault-timeline information was not used for the bin.

**Next:** [Module 4 overview](README.md)
