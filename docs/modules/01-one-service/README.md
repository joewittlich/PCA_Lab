# Module 1: one service

Module 1 asks how PCA reconstruction error changes a first investigation of one demo service.

**Type:** Module overview
**Previous:** [Module 0: first on-call](../00-first-on-call/README.md)
**Live prerequisite:** [Live prerequisites](../../start/live-prerequisites.md)
**Recorded alternative:** [First on-call handoff](../00-first-on-call/en-US/index.html)
**Browser lesson site:** [Module 1 HTML index](index.html)

Both lessons use the same demo service, the original 11 [features](../../concepts/glossary.md), the **SRE PCA Lab - Demo App** Grafana dashboard, and `analyze --run latest`.

Before choosing a lesson, use [Choose an experience](../../start/choose-an-experience.md). Use [the Module 1 learner walkthrough](../../start/learner-walkthrough.md) if you are facilitating or want one evidence checklist.

## Lessons

| Lesson | Time | Learner question | Command |
|---|---|---|---|
| [1. Single faults](lesson-1-single-faults.md) | About 40 minutes | When does one fault create an unusual combination of readings? | `scenario` |
| [2. Combined faults](lesson-2-combined.md) | 3 hours of scenario, 3.5 hours of load | How do retries, timeout, recovery, and memory state change the explanation? | `scenario --profile long` |

Lesson 1 is the prerequisite for Lesson 2. Run both lessons on the same app and report conventions.

## Documents for this module

| Document | Role | When to use it |
|---|---|---|
| [Lesson 1: single faults](lesson-1-single-faults.md) | Live lesson | Run one fault at a time and make a first report comparison |
| [Lesson 2: combined faults](lesson-2-combined.md) | Live lesson | Compare retries, timeout, recovery, and a memory state |
| [PCA for a new SRE](en-US/pca-method.md) | Learner method guide | Understand directions, loadings, reconstruction error, and report artifacts |
| [Math practice for PCA](en-US/pca-math.md) | Optional worked example | Calculate a two-feature projection and reconstruction error |
| [PCA experiment to an on-call tool](en-US/pca-mlops.md) | Operational follow-up | Plan repeatable tests, model review, and human decisions |
| [First on-call handoff](../00-first-on-call/en-US/index.html) | Recorded learner exercise | Practice evidence and handoff without Docker |
| [Facilitator and review notes](../00-first-on-call/en-US/README.md) | Facilitator guide | Lead or review the recorded exercise |

The Markdown pages provide navigation and facilitation. The browser exercise provides the interactive learner experience. The guides explain PCA and operational use; they are optional help, not prerequisites for the first run.

## Run card

| Setting | Module 1 value |
|---|---|
| Stack | Module 1 core stack |
| Start | `./scripts/lab.sh up` or `.\scripts\lab.ps1 up` |
| Load script | `load/load.js` |
| Dashboard | **SRE PCA Lab - Demo App** |
| Feature set | `app` |
| Report directory | `reports/` for lesson 1; `reports/long-run/` for lesson 2 |
| Run context | `reports/runs/<run_id>.json` |
| Result data | `scores.csv` and `summary.json` |
| Stop load | `load-stop` |
| Stop stack | `down` |

Grafana and the learner-facing lesson use local computer time. Run IDs and saved JSON retain UTC timestamps.

## Follow one result from Grafana to the report and back

1. **First pass: observe and ask.** Run the single faults lab. Record the run ID, local time window, and a raw measurement with units. Find the same window in the score plot and write an initial explanation or question. You can start with “I don’t know yet.”
2. **Choose help when you need it.** Follow your question into [PCA for a new SRE](en-US/pca-method.md#find-the-explanation-you-need). Use [Math practice for PCA](en-US/pca-math.md) if you want to calculate a two-measurement score.
3. **Second pass: revisit and explain.** Return to the original run, time window, and measurement. Revise your explanation. Say which evidence supports it, what the score adds, and what you would still check.

Use the combined faults lab to repeat this with a quiet gap and a fault chapter. Check the baseline rule and the chapter times. Explain why a change in the flag count might change your view of the detector or the service.

## When you are done

- You can point to a timestamp and one raw measurement with units.
- You can explain the training baseline and the 90% variance / 99th-percentile threshold at a basic level.
- You can say what the reconstruction score adds beyond the raw metric.
- You can identify one uncertainty and one next check.
- You can distinguish a missed flag or surprising score from an unsupported root-cause claim.

Use [Report anatomy](../../reports/report-anatomy.md) to map each artifact to the evidence it supports. Use [Troubleshooting](../../reference/troubleshooting.md) if a stack, run window, or report is missing.

If you are working without Docker, follow the [recorded on-call exercise](../00-first-on-call/en-US/index.html). After you can explain a result, use [From a PCA experiment to an on-call tool](en-US/pca-mlops.md) to decide which checks a team could automate.
