# Module 4: the morning

**Type:** Module overview
**Live prerequisite:** [Live prerequisites](../../start/live-prerequisites.md)
**Previous module:** [Module 3: regimes](../03-regimes/README.md)
**Next:** Choose a lesson below
**Browser lesson site:** [Module 4 HTML index](index.html)

## The learner question

How do user-facing symptoms move across a batch, queue, worker, store, sync, auth, and black-box pipeline?

This module is a third stack. `up-morning` starts the morning pipeline next to the demo app. The demo app receives no morning load. The **SRE PCA Lab - Demo App** board stays idle. Use **SRE PCA Lab - Morning**.

The lesson commands pass `morning-user` or `morning`. `--features app` is the original 11 descriptors on the idle demo app and is the wrong feature set for these runs.

Before starting, complete [live prerequisites](../../start/live-prerequisites.md). Bring Module 1 or Module 2 down before the first `up-morning`.

## Run card

| Setting | Module 4 value |
|---|---|
| Stack | `up-morning` |
| Dashboard | **SRE PCA Lab - Morning** |
| Load script | `load/load-morning.js` |
| Feature sets | `morning-user` and `morning` |
| Report directories | `reports/module4-*` |
| Stop stack | `down-morning` |

## Documents for this module

| Document | Role | When to use it |
|---|---|---|
| [Lesson 1: the job](lesson-1-the-job.md) | Live lesson | Compare healthy morning work with a stuck consumer |
| [Lesson 2: three hops](lesson-2-three-hops.md) | Live lesson | Separate store, black-box, and auth causes |
| [Lesson 3: overlapping morning](lesson-3-overlapping-morning.md) | Live lesson | Interpret overlapping mechanisms and limits |
| [Bonus: sort chaos](lesson-4-sort-chaos.md) | Live bonus | Judge per-bin caller impact and fit naming |
| [PCA method guide](../01-one-service/en-US/pca-method.md) | Learner method guide | Explain reconstruction error and contributors |
| [Technology stack](../../technology-stack/data-path.md) | Infrastructure guide | Understand the morning pipeline data path |

| Lesson | Time | Command | What you practice |
|---|---|---|---|
| [1. The job](lesson-1-the-job.md) | 45 minutes of scenario, 70 minutes of load | `scenario --profile morning` | When the batch is the morning's work, and when a consumer that stops acknowledging turns that work into an incident |
| [2. Three hops](lesson-2-three-hops.md) | 55 minutes of scenario, 80 minutes of load | `scenario --profile morning-hops` | A user-facing failure can be the store, the black box, or the token |
| [3. The overlapping morning](lesson-3-overlapping-morning.md) | 70 minutes of scenario, 100 minutes of load | `scenario --profile morning-open` | What one score names when several of those faults are true in the same window, and what it cannot |
| [Bonus. How do we sort chaos](lesson-4-sort-chaos.md) | 60 minutes of scenario, 90 minutes of load | `scenario --profile morning-chaos` | Which 15-second bins hurt a caller, and whether the fit can name a mechanism that was able to do that |

Do lesson 3 after lesson 2. Lesson 2 is how you learn what each hop looks like alone.

You are done with lesson 1 when:

- You can point to a local timestamp in `quiet` and one in `batch`, each with user request rate, and one in `stuck` with queue depth.
- The quiet fit has `baseline_rule` `manifest`. The job fit has `baseline_rule` `chapters` and names `batch`.
- You compared the flagged fraction of `stuck` on those two fits.

You are done with lesson 2 when:

- You can point to a local timestamp in `deadlock`, `files`, and `auth`, each with one raw measurement and units.
- You can say which of those three moved a hop series the user-facing fit does not contain.
- Both fits use the manifest baseline, and that baseline includes the healthy batch.

You are done with lesson 3 when:

- You can name two mechanisms you can see in `open`, with measurements, and say what the morning fit named.
- You can say what that one score cannot settle.

You are done with the bonus lesson when:

- You started the scenario as soon as the load returned, and you kept the UTC run id.
- Both fits are `morning-user` and `morning`. Neither is `app`. Neither used `--train-chapters` or `--baseline-minutes`.
- You can point to one local bin and say each fit's outcome with the printed string (`hit`, `fail_ambiguous`, `fail_flat`, `fail_wrong`, `miss`, `false_positive`, `true_negative`, `lost_impact`, `lost_quiet`, `lost_gap`).
- You did not need the fault timeline to be painted on for that bin.

A missed flag can be the result the hour was for. One finished run of each lesson is written up behind the second pass, after that run exists. These pages do not predict which series wins.
