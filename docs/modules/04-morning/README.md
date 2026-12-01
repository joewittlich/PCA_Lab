# Module 4: the morning

This module is a third stack. `up-morning` starts the morning pipeline next to the demo app. The demo app receives no morning load. The **SRE PCA Lab - Demo App** board stays idle. Use **SRE PCA Lab - Morning**. Its clock is the local time on this computer. The run id stays UTC.

`--features app` is the original 11 descriptors on the demo app. That is the wrong set for these runs. The lesson commands pass `morning-user` or `morning`.

Bring the module 1 or module 2 stack down before the first `up-morning`. Leave this stack up between the lessons. The load script is `load/load-morning.js`. Set `LOAD_SCRIPT` only for that load command. A plain `load` still runs `load/load.js`.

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
