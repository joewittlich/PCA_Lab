# Module 3: regimes

**Type:** Module overview
**Live prerequisite:** [Live prerequisites](../../start/live-prerequisites.md)
**Previous module:** [Module 2: dependencies](../02-dependencies/README.md)
**Next module:** [Module 4: the morning](../04-morning/README.md)
**Browser lesson site:** [Module 3 HTML index](index.html)

## The learner question

When is a healthy change in arrival rate or repeated job ordinary, and when does it look incident-like?

Both lessons run on the Module 1 stack: one service, the original 11 [features](../../concepts/glossary.md), and the **SRE PCA Lab** dashboard. The load script is `load/load-day.js`; a plain `load` still uses `load/load.js`.

Before starting, complete [live prerequisites](../../start/live-prerequisites.md). Bring the dependency stack down before `up`. Leave the Module 1 stack up between lessons and rebuild it before each lesson when the app behavior changed.

## Run card

| Setting | Module 3 value |
|---|---|
| Stack | Module 1 core stack |
| Dashboard | **SRE PCA Lab - Demo App** |
| Load script | `load/load-day.js` |
| Feature set | `app` |
| Report directories | `reports/module3-day-*` or `reports/module3-batch*` |
| Stop | `load-stop`, then `down` |

## Documents for this module

| Document | Role | When to use it |
|---|---|---|
| [Lesson 1: the busy day](lesson-1-busy-day.md) | Live lesson | Compare quiet and busy healthy traffic |
| [Lesson 2: the job](lesson-2-the-job.md) | Live lesson | Compare quiet traffic with healthy and ill scheduled work |
| [PCA method guide](../01-one-service/en-US/pca-method.md) | Learner method guide | Explain reconstruction error across operating regimes |
| [Report anatomy](../../reports/report-anatomy.md) | Reference | Read manifest baselines and chapter results |
| [Technology stack](../../technology-stack/run-and-report-lifecycle.md) | Infrastructure guide | Understand run windows and saved evidence |

| Lesson | Time | Command | What you practice |
|---|---|---|---|
| [1. The busy day](lesson-1-busy-day.md) | 70 minutes of scenario, 1 hour 40 minutes of load | `scenario --profile day` | When a busier healthy stretch looks like an incident, and what removing that cycle changes |
| [2. The job](lesson-2-the-job.md) | 100 minutes of scenario, 2.5 hours of load | `scenario --profile day-batch` | When a repeated burst is the job, and when that job is ill |

You are done with lesson 1 when:

- You can point to a local timestamp in `quiet` and one in `busy`, each with request rate in requests per second.
- `baseline_rule` is `manifest`, and the training window ends before `busy`.
- You compared the flagged fraction of `busy` on the manifest fit and on the fit that used `--period 120`.
- You can say period 20 would remove the 5-minute sine, and that 5760 is a real day at a 15-second step.

You are done with lesson 2 when:

- You can point to a local timestamp in `batch-1` and one in `batch-bad`, each with a raw measurement and units.
- You can say `batch-1` is not a fault row and `batch-bad` is.
- The quiet-only fit has `baseline_rule` `manifest`. The fit on `batch-1,batch-2` has `baseline_rule` `chapters`.
- You compared those two chapter tables on the healthy job and the ill job.

A missed flag can still be a finished explanation. One finished run of each lesson is written up behind the second pass. Open it after your own first note. On the lesson 1 run, `busy` was about four times the quiet request rate with the error ratio still near 0.2%, and the manifest fit flagged that chapter while naming resident memory. On the lesson 2 run, the healthy jobs held the quiet request rate while app CPU rose, and the fit trained on those jobs left them under the threshold.
