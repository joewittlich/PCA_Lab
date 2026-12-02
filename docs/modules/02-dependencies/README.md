# Module 2: dependencies

## The learner question

When a dependency fails, where should a learner look: inside the app, in database or external-hop measurements, or at the caller's view?

Both lessons run on the demo service plus a database mock and a black-box external service. The analyzer, run manifests, and original 11 [features](../../concepts/glossary.md) remain the same as Module 1. `--features dependencies` adds five dependency series. The dashboard is **SRE PCA Lab - Dependencies**.

Before starting, complete [live prerequisites](../../start/live-prerequisites.md). Bring the Module 1 stack down before `up-dependencies`. Leave this stack up between the lessons, and rebuild it before lesson 2 so the app and database mock receive the wave and breaker.

## Run card

| Setting | Module 2 value |
|---|---|
| Stack | `up-dependencies` |
| Dashboard | **SRE PCA Lab - Dependencies** |
| Load script | `load/load.js` |
| Feature sets | `app` and `dependencies` |
| Report directories | `reports/module2-short-*` or `reports/module2-long-*` |
| Stop stack | `down-dependencies` |

| Lesson | Time | Command | What you practice |
|---|---|---|---|
| [1. Where it sits](lesson-1-where-it-sits.md) | 36 minutes of scenario, 50 minutes of load | `scenario --profile dependencies` | Whether the cause is in the app series, a database series, or only the client view of a black box |
| [2. The wave and the breaker](lesson-2-wave-and-breaker.md) | 95 minutes of scenario, 2.5 hours of load | `scenario --profile dependencies-long` | What failing fast changes about a database fault that rises and then eases |

You are done with lesson 1 when:

- You can point to a timestamp, a raw measurement with units, and one fact about how the score was calculated.
- `baseline_rule` is `manifest`.
- You can say when the named contributor is a dependency series and when it is the leftover of a pair the baseline learned.

One finished run is written up in the lesson, behind the second pass. Open it after your own first explanation. On that run the lock chapter named `inflight` in both fits.

You are done with lesson 2 when:

- You can point to a timestamp in `retry-wave` and one in `breaker`, each with a raw measurement and units.
- `baseline_rule` is `manifest`.
- You have set in-flight, latency, and the error ratio on `breaker` next to the module 1 long-run plateau, and said what the score adds.

One finished run is written up in the lesson, behind the second pass. Open it after your own first explanation. On that run `breaker` stayed near 69% HTTP 5xx, with mean latency near 2 ms and in-flight near 0. The chapter named `lat_mean` in both fits.
